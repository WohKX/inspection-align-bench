"""Two repairs for accepted wrong poses, run on the poses already in the result files (FOLLOWUP.md).

    A  refinement: the contour method's coarse-to-fine tracking and sub-pixel fit, started from a method's own pose, with a
       reach of about 2 x tau. A only moves the pose; the method's accept / reject decision stays.
    B  independent check: the edge-direction agreement of the final pose (0..1), with one threshold per part fitted on the
       calibration poses of the four matchers (the rule of PROTOCOL.md, section 9). Accepted = the method accepts AND B passes.

Three steps (FOLLOWUP.md, sections 3-7):

  1. score: per part and run, refine every pose (A) and score the original and the refined pose (B). Needs the images.
         python -m inspalign.repair score --config configs/parts/pcb.yaml --data data/pcb_calib --run results/pcb_calib \\
                --out repair/pcb_calib --set calib
         python -m inspalign.repair score --config configs/parts/pcb.yaml --data data/pcb --run results/pcb \\
                --out repair/pcb --set test
     --set test is refused while FOLLOWUP.md is a draft or not committed: the test images come only after the plan.
  2. pilot: calibration images only. B's threshold is fitted on half of each part's calibration images and judged on the other
     half, then the halves swap. Prints estimates next to the predictions.
         python -m inspalign.repair pilot repair/pcb_calib repair/metal_nut_calib repair/screw_calib \\
                repair/chewing_gum_calib repair/fryum_calib --out repair/pilot
  3. report: test images. Thresholds fitted on all calibration images; the four arms; every prediction held or failed.
         python -m inspalign.repair report --test repair/pcb ... --calib repair/pcb_calib ... --out repair/report
"""
import argparse
import json
import os
import platform
import re
import subprocess
import sys
import time

import cv2
import numpy as np
import pandas as pd

from . import __version__
from . import annotations as A
from . import gteval as E
from . import gtsummary as GS
from .methods.contour import ContourShapeMatch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLLOWUP = os.path.join(ROOT, "FOLLOWUP.md")
MATCHERS = ["phase_correlation", "sift_ransac", "lightglue_disk", "lightglue_sift"]       # B's threshold is fitted on these
BASE = MATCHERS + ["contour_shape_match"]
NAME = {"phase_correlation": "Phase correlation", "sift_ransac": "SIFT + RANSAC", "lightglue_disk": "LightGlue on DISK",
        "lightglue_sift": "LightGlue on SIFT", "contour_shape_match": "Contour matching"}
ARMS = [("published", "as published"), ("A", "A: refine"), ("B", "B: check"), ("AB", "A then B")]
OUTCOMES = ["correct", "silent_wrong", "lost", "declined"]
RISK = 0.05
DEFAULT_BOUNDS = dict(P1=dict(min_repaired=80), P2=dict(max_repaired=2), P6=dict(min_rejected_B=4, max_rejected_AB=2),
                      P8=dict(min_spoiled=3))                  # used only when a plan leaves a prediction out (FOLLOWUP.md has all)


def _r(v, nd=0):
    return GS.half_up(v, nd)


# ---------------------------------------------------------------------------------------------------------------------------
# the plan must be committed before the test images are touched

def read_plan(path=FOLLOWUP):
    """(status line, predictions dict) from FOLLOWUP.md; the predictions are the ```yaml block of section 7."""
    import yaml
    text = open(path, encoding="utf-8").read()
    m = re.search(r"^Status:(.*)$", text, re.M)
    status = m.group(1).strip() if m else ""
    b = re.search(r"```yaml\s*\n(.*?)```", text, re.S)
    preds = yaml.safe_load(b.group(1)) if b else {}
    return status, preds or {}


def require_committed_plan(path=FOLLOWUP):
    status, preds = read_plan(path)
    problems = []
    if "DRAFT" in status.upper():
        problems.append("its status still says DRAFT")
    drafts = [k for k, v in preds.items() if isinstance(v, dict) and v.get("draft")]
    if drafts:
        problems.append(f"predictions {', '.join(drafts)} are still marked draft")
    if not preds:
        problems.append("there is no predictions block")
    try:
        here = os.path.dirname(os.path.abspath(path))
        tracked = subprocess.run(["git", "ls-files", "--error-unmatch", os.path.basename(path)], cwd=here, capture_output=True).returncode == 0
        dirty = subprocess.run(["git", "status", "--porcelain", "--", os.path.basename(path)], cwd=here, capture_output=True,
                               text=True).stdout.strip()
        if not tracked:
            problems.append("the file is not committed")
        elif dirty:
            problems.append("the file has changes that are not committed")
    except OSError:
        print("warning: git not found; cannot confirm that FOLLOWUP.md is committed", file=sys.stderr)
    if problems:
        raise SystemExit("refusing to use the test images: in FOLLOWUP.md, " + "; ".join(problems) +
                         ". Finish the pilot, set the predictions, set the status, commit, then run this again.")


# ---------------------------------------------------------------------------------------------------------------------------
# 1. score

def _matrix(r):
    M = np.array([[r.m00, r.m01, r.m02], [r.m10, r.m11, r.m12], [r.m20, r.m21, r.m22]], float)
    return M if np.all(np.isfinite(M)) else None


def score(config, data, run, out, which, part=None, limit=None, quiet=False):
    if which == "test":
        require_committed_plan()
    cfg = E.load_config(config, {"data": {"root": data}})
    E._CFG = cfg
    part = part or (os.path.splitext(os.path.basename(config))[0] if config else os.path.basename(os.path.normpath(data)))
    tau = float(cfg["tau_px"])
    pairs, _ = A.discover_pairs(data, cfg["data"].get("templates") or {}, cfg["data"].get("template_image"))
    res = GS.prepare(pd.read_csv(os.path.join(run, "results.csv")))
    prs = pd.read_csv(os.path.join(run, "pairs.csv"), encoding="utf-8-sig").set_index("pair_id")
    entry = next((e for e in cfg["methods"] if e["name"] == "contour_shape_match"), {})
    cm = ContourShapeMatch(**(entry.get("params") or {}))
    by_pair = {pid: g for pid, g in res.groupby("pair_id")}
    pairs = [p for p in pairs if p.pair_id in by_pair][: limit or None]
    os.makedirs(out, exist_ok=True)
    rows, t_start = [], time.time()
    for i, pair in enumerate(pairs, 1):
        g = by_pair[pair.pair_id]
        tpl, live = E._read(pair.template_path), E._read(pair.live_path)
        long_side = cfg.get("work_long_side")
        s = min(1.0, float(long_side) / max(tpl.shape[:2] + live.shape[:2])) if long_side else 1.0
        rs = (lambda im: cv2.resize(im, (int(round(im.shape[1] * s)), int(round(im.shape[0] * s))), interpolation=cv2.INTER_AREA)) if s < 1 else (lambda im: im)
        tpl_w, live_w = rs(tpl), rs(live)
        mask, _, _ = E._template_mask(pair, tpl, cfg["data"].get("mask", "auto"))
        mask_w = None if mask is None else (mask if s == 1.0 else cv2.resize(mask, (tpl_w.shape[1], tpl_w.shape[0]), interpolation=cv2.INTER_NEAREST))
        S = E._scale_matrix(s)
        Sinv = np.linalg.inv(S)
        gt = A.load_ground_truth(pair, cfg["data"].get("coord_origin", "center"))
        equiv = [gt.tpl_pts]
        sym = E.symmetry_for(cfg, pair.group)
        if sym:
            equiv, _, _ = E.equivalents(gt, sym, mask)
        t0 = time.perf_counter()
        sm = cm.shape_model(live_w, tpl_w, mask_w)
        t_model = (time.perf_counter() - t0) * 1000
        sim_rms = float(prs.loc[pair.pair_id, "gt_sim_rms_px"]) if pair.pair_id in prs.index else float("nan")
        for r in g.itertuples():
            if r.method == "identity":
                continue
            row = dict(part=part, set=which, pair_id=r.pair_id, method=r.method, test=r.test, golden=r.golden, tau_px=tau,
                       success=bool(r.success_b), checks_ok=bool(r.checks_ok_b), score=r.score, err_pub=r.err_mean_px,
                       err_centroid_px=r.err_centroid_px, err_rms_px=r.err_rms_px, gt_sim_rms_px=sim_rms, t_model_ms=t_model)
            M = _matrix(r)
            if M is None or not sm.ok:
                row.update(err_ref=r.err_mean_px, check_pub=np.nan, check_ref=np.nan, refine_status="no pose" if M is None else sm.reason)
                rows.append(row)
                continue
            Mw = S @ M @ Sinv
            t1 = time.perf_counter()
            check_pub = sm.score(Mw)
            t_check = (time.perf_counter() - t1) * 1000
            t2 = time.perf_counter()
            Mr_w, check_ref, n_used, status = sm.refine(Mw, 2.0 * tau * s)
            t_ref = (time.perf_counter() - t2) * 1000
            if Mr_w is None or not check_ref >= check_pub:                 # keep the pose unless the refinement improved the fit
                Mr_w, check_ref, status = Mw, check_pub, ("kept: refinement scored lower" if Mr_w is not None else f"kept: {status}")
            Mr = Sinv @ Mr_w @ S
            err_ref = E.symmetric_errors(Mr, gt, equiv)[0]["err_mean_px"]
            row.update(err_ref=err_ref, check_pub=check_pub, check_ref=check_ref, refine_status=status, n_edge=n_used,
                       t_refine_ms=t_ref, t_check_ms=t_check, **{f"r{a}{b}": float(Mr[a, b]) for a in range(3) for b in range(3)})
            rows.append(row)
        if not quiet:
            print(f"[{i}/{len(pairs)}] {pair.pair_id}", flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(out, "repair.csv"), index=False)
    man = dict(inspalign=__version__, part=part, set=which, config=os.path.basename(config) if config else None,
               run=os.path.basename(os.path.normpath(run)),
               pairs=len(pairs), poses=len(df), tau_px=tau, reach_px=2 * tau, contour_params=entry.get("params") or {},
               started=time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t_start)), seconds=round(time.time() - t_start, 1),
               opencv=cv2.__version__, python=platform.python_version(), platform=platform.platform())
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(man, f, indent=2, default=str)
    return df


# ---------------------------------------------------------------------------------------------------------------------------
# shared by pilot and report

def load(folders):
    out = []
    for f in folders:
        d = pd.read_csv(os.path.join(f, "repair.csv"))
        out.append(d)
    d = pd.concat(out, ignore_index=True)
    d["has_pose"] = d.err_pub.notna()
    d = d.assign(err_mean_px=d.err_pub)
    d = GS.anatomy(d, d.gt_sim_rms_px)                                          # kinds of the PUBLISHED poses
    d = d.rename(columns={"k": "k_pub", "kind": "kind_pub"})
    d["k_ref"] = d.err_ref / d.tau_px
    return d


def fit_thresholds(cal, check_col, k_col):
    """One threshold per part on B's score: the four matchers' calibration poses that the method accepted, pooled."""
    out = {}
    for part, g in cal[cal.method.isin(MATCHERS) & cal.success & cal.has_pose].groupby("part"):
        ok = g[check_col].notna()
        right = (g[k_col] <= 1).to_numpy()[ok.to_numpy()]
        out[part] = dict(threshold=GS.max_risk_threshold(g.loc[ok, check_col], right, RISK), poses=int(ok.sum()),
                         right=int(right.sum()), wrong=int((~right).sum()))
    return out


def arms(d, thr_b, thr_ab):
    """Accepted and error (in tau) of every pose under the four arms."""
    d = d.copy()
    tb = d.part.map(lambda p: (thr_b.get(p) or {}).get("threshold"))
    tab = d.part.map(lambda p: (thr_ab.get(p) or {}).get("threshold"))
    pass_b = np.array([c >= t if (t is not None and np.isfinite(c)) else False for c, t in zip(d.check_pub, tb)])
    pass_ab = np.array([c >= t if (t is not None and np.isfinite(c)) else False for c, t in zip(d.check_ref, tab)])
    acc = d.success.astype(bool) & d.has_pose
    for arm, a, k in (("published", acc, d.k_pub), ("A", acc, d.k_ref), ("B", acc & pass_b, d.k_pub), ("AB", acc & pass_ab, d.k_ref)):
        d[f"acc_{arm}"] = a
        d[f"k_{arm}"] = k
        d[f"out_{arm}"] = np.select([~d.has_pose, a & (k <= 1), a & (k > 1), ~a & (k <= 1)],
                                    ["declined", "correct", "silent_wrong", "lost"], "declined")
    return d


def prediction_values(d):
    """The quantities of P1-P7 (FOLLOWUP.md, section 7) on an evaluated table."""
    disk = d[d.method == "lightglue_disk"]
    acc = disk.success.astype(bool) & disk.has_pose
    near = disk[acc & (disk.k_pub > 1) & (disk.k_pub <= 2)]
    far10 = disk[acc & (disk.k_pub > 10)]
    far4 = disk[acc & (disk.k_pub > 4)]
    cor = d[d.method.isin(MATCHERS) & d.success.astype(bool) & (d.k_pub <= 1)]
    cor4, screw = cor[cor.part != "screw"], cor[cor.part == "screw"]          # P3 without the screw; the screw is P8
    cor2 = cor[cor.method.isin(["sift_ransac", "lightglue_sift"])]
    pcb = disk[acc & (disk.part == "pcb") & (disk.kind_pub == "shifted")]
    share = lambda e: float(e.mean()) if len(e) else np.nan
    return dict(
        P1=dict(n=len(near), value=int((near.k_ref <= 1).sum())),
        P2=dict(n=len(far10), value=int((far10.k_ref <= 1).sum())),
        P3=dict(n=len(cor4), value=int((cor4.k_ref > 1).sum()), share=share(cor4.k_ref > 1)),
        P4=dict(n=len(far4), value=int((~far4.acc_AB).sum()), share=share(~far4.acc_AB)),
        P5=dict(n=len(cor2), value=int(cor2.out_AB.eq("correct").sum()), share=share(cor2.out_AB.eq("correct"))),
        P6=dict(n=len(pcb), value_B=int((~pcb.acc_B).sum()), value_AB=int((~pcb.acc_AB).sum())),
        P7=dict(n=len(disk), silent=share(disk.out_AB.eq("silent_wrong")), correct=share(disk.out_AB.eq("correct"))),
        P8=dict(n=len(screw), value=int((screw.k_ref > 1).sum())))


def judge(v, preds, pilot=False):
    """Each prediction: what was predicted, what came out, held or failed.

    A prediction stated as a count names the size of its pool on the test images (`of` in FOLLOWUP.md). On the test images it
    is judged as the count, and a pool of another size is pointed out. In the pilot (calibration images, smaller pools) it is
    judged as the same share: P1's 80 of 101 is 79%, so 29 of 36 calibration near misses would hold."""
    rows = []
    p = lambda k, f, dflt=None: (preds.get(k) or {}).get(f, DEFAULT_BOUNDS.get(k, {}).get(f, dflt))

    def add(key, predicted, measured, held):
        n = v[key].get("n", 0)
        draft = " (draft)" if p(key, "draft") else ""
        rows.append(dict(prediction=key, predicted=predicted + draft, measured=measured if n else "no poses of this kind",
                         result=("held" if held else "FAILED") if n else "-"))

    def count(key, field, at_least, value=None, what=""):
        """(predicted text, measured text, held) of one count bound."""
        bound, of, n = p(key, field), p(key, "of"), v[key]["n"]
        value = v[key]["value"] if value is None else value
        if pilot and of and n:
            held = value / n >= bound / of if at_least else value / n <= bound / of
        else:
            held = value >= bound if at_least else value <= bound
        pred = f"{'>=' if at_least else '<='} {bound}" + (f" of {of}" if of else "") + what
        meas = f"{value} of {n}"
        if pilot and of:
            pred += f" ({_r(100 * bound / of)}%)"
            meas += f" ({_r(100 * value / n)}%)" if n else ""
        elif of and n != of:
            meas += f"; the plan expected {of}"
        return pred, meas, held

    add("P1", *count("P1", "min_repaired", True, what=" near misses repaired"))
    pred, meas, held = count("P2", "max_repaired", False, what=" poses beyond 10 tau repaired")
    add("P2", pred + " (sanity check)", meas, held)
    add("P3", f"<= {_r(100 * p('P3', 'max_spoiled_share', 0.02))}% of correct poses spoiled (without the screw)",
        f"{v['P3']['value']} of {v['P3']['n']} ({_r(100 * v['P3']['share'], 1)}%)", v["P3"]["share"] <= p("P3", "max_spoiled_share", 0.02))
    add("P4", f">= {_r(100 * p('P4', 'min_rejected_share', 0.8))}% of DISK's poses beyond 4 tau rejected",
        f"{v['P4']['value']} of {v['P4']['n']} ({_r(100 * v['P4']['share'])}%)", v["P4"]["share"] >= p("P4", "min_rejected_share", 0.8))
    add("P5", f">= {_r(100 * p('P5', 'min_kept_share', 0.9))}% of SIFT and LightGlue-SIFT correct poses kept",
        f"{v['P5']['value']} of {v['P5']['n']} ({_r(100 * v['P5']['share'])}%)", v["P5"]["share"] >= p("P5", "min_kept_share", 0.9))
    pb, mb, hb = count("P6", "min_rejected_B", True, v["P6"]["value_B"])
    pab, mab, hab = count("P6", "max_rejected_AB", False, v["P6"]["value_AB"])
    add("P6", f"PCB's shifted DISK poses: B alone rejects {pb}, A then B rejects {pab}", f"B alone {mb}, A then B {mab}", hb and hab)
    add("P7", f"DISK silent wrong < {_r(100 * p('P7', 'max_silent_share', 0.15))}% and correct >= "
              f"{_r(100 * p('P7', 'min_correct_share', 0.24))}%",
        f"silent wrong {_r(100 * v['P7']['silent'])}%, correct {_r(100 * v['P7']['correct'])}%",
        v["P7"]["silent"] < p("P7", "max_silent_share", 0.15) and v["P7"]["correct"] >= p("P7", "min_correct_share", 0.24))
    add("P8", *count("P8", "min_spoiled", True, what=" screw correct poses spoiled by A"))
    return pd.DataFrame(rows)


def outcome_table(d, by=("method",), methods=BASE):
    rows = []
    for key, g in d[d.method.isin(methods)].groupby(list(by)):
        key = key if isinstance(key, tuple) else (key,)
        for arm, label in ARMS:
            o = g[f"out_{arm}"]
            r = dict(zip(by, key))
            r.update(arm=label, pairs=len(g), **{c: 100 * o.eq(c).mean() for c in OUTCOMES})
            rows.append(r)
    t = pd.DataFrame(rows)
    if "method" in t:
        t["method"] = t.method.map(lambda m: NAME.get(m, m))
    return t


def _thr_table(thr_b, thr_ab):
    rows = []
    for part in sorted(set(thr_b) | set(thr_ab)):
        for arm, t in (("B on the original poses", thr_b), ("B after A", thr_ab)):
            e = t.get(part) or {}
            rows.append(dict(part=part, arm=arm, threshold="accept none" if e.get("threshold") is None else _r(e["threshold"], 3),
                             calibration_poses=e.get("poses", 0), right=e.get("right", 0), wrong=e.get("wrong", 0)))
    return pd.DataFrame(rows)


def _figure_checks(cal, thr, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    parts = sorted(cal.part.unique())
    fig, axes = plt.subplots(len(parts), 1, figsize=(8, 1.3 * len(parts) + 0.8), sharex=True)
    axes = np.atleast_1d(axes)
    rng = np.random.default_rng(0)
    g_all = cal[cal.method.isin(MATCHERS) & cal.success & cal.has_pose & cal.check_ref.notna()]
    for ax, part in zip(axes, parts):
        g = g_all[g_all.part == part]
        for y, (lab, sel, col) in enumerate((("wrong", g.k_ref > 1, "#e34948"), ("right", g.k_ref <= 1, "#2a78d6"))):
            v = g.loc[sel, "check_ref"]
            ax.scatter(v, y + rng.uniform(-0.18, 0.18, len(v)), s=14, color=col, alpha=0.6, linewidths=0)
        t = (thr.get(part) or {}).get("threshold")
        if t is not None:
            ax.axvline(t, color="#0b0b0b", linewidth=1.2, linestyle=(0, (4, 3)))
        ax.set_yticks([0, 1], ["wrong", "right"])
        ax.set_ylim(-0.6, 1.6)
        ax.set_ylabel(part, rotation=0, ha="right", va="center", fontsize=10)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    axes[-1].set_xlim(0, 1)
    axes[-1].set_xlabel("check B: edge agreement of the refined pose (dashed: threshold fitted on all calibration images)")
    fig.tight_layout()
    p = os.path.join(out, "pilot_check_scores.png")
    fig.savefig(p, dpi=160)
    plt.close(fig)
    return p


# ---------------------------------------------------------------------------------------------------------------------------
# 2. pilot

def pilot(folders, out):
    os.makedirs(out, exist_ok=True)
    cal = load(folders)
    evaluated = []
    for part, g in cal.groupby("part"):
        tests = sorted(g.test.unique())
        half = {t: i % 2 for i, t in enumerate(tests)}
        h = g.test.map(half)
        for f in (0, 1):
            fit, ev = g[h == f], g[h != f]
            evaluated.append(arms(ev, fit_thresholds(fit, "check_pub", "k_pub"), fit_thresholds(fit, "check_ref", "k_ref")))
    ev = pd.concat(evaluated, ignore_index=True)
    thr_b, thr_ab = fit_thresholds(cal, "check_pub", "k_pub"), fit_thresholds(cal, "check_ref", "k_ref")
    _, preds = read_plan()
    v = prediction_values(ev)
    j = judge(v, preds, pilot=True)
    auroc = []
    g = cal[cal.method.isin(MATCHERS) & cal.success & cal.has_pose]
    for part, x in g.groupby("part"):
        for col, kc, lab in (("check_pub", "k_pub", "original poses"), ("check_ref", "k_ref", "refined poses")):
            r = (x[kc] <= 1).to_numpy()
            ok = x[col].notna().to_numpy()
            auroc.append(dict(part=part, poses=lab, right=int(r[ok].sum()), wrong=int((~r[ok]).sum()),
                              auroc=GS.auroc(x[col][ok], r[ok]) if 0 < r[ok].sum() < ok.sum() else np.nan))
    fig = _figure_checks(cal, thr_ab, out)
    t_ref, t_chk = cal.t_refine_ms.median(), cal.t_check_ms.median()
    md = ["# Pilot on the calibration images\n",
          f"inspalign {__version__}. Calibration images only; no test image was used. B's numbers come from a split by image: the "
          "threshold is fitted on half of each part's calibration images and judged on the other half, then the halves swap. "
          "The pools here are smaller than the test set's, so a prediction stated as a count (P1, P2, P6, P8) is judged as the "
          "same share of the pool the plan names: P1's 80 of 101 near misses is 79%.\n",
          "## Estimates next to the predictions\n", GS.md_table(j),
          "## Does the check separate right from wrong? (AUROC, all calibration poses the method accepted)\n",
          GS.md_table(pd.DataFrame(auroc), "{:.2f}"),
          "## Thresholds fitted on all calibration images (these are the ones the test run will use)\n", GS.md_table(_thr_table(thr_b, thr_ab)),
          "## Outcomes on the held-out halves, all parts\n", GS.md_table(outcome_table(ev), "{:.1f}"),
          f"Median time per pose: refinement {_r(t_ref)} ms, check {_r(t_chk, 1)} ms.\n",
          f"![]({os.path.basename(fig)})\n"]
    with open(os.path.join(out, "REPORT.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md))
    ev.to_csv(os.path.join(out, "pilot_evaluated.csv"), index=False)
    print("\n".join(md[:4]))
    print(f"wrote {out}/REPORT.md")
    return j


# ---------------------------------------------------------------------------------------------------------------------------
# 3. report

def report(test_folders, calib_folders, out, check_plan=True):
    if check_plan:
        require_committed_plan()
    os.makedirs(out, exist_ok=True)
    cal, tst = load(calib_folders), load(test_folders)
    thr_b, thr_ab = fit_thresholds(cal, "check_pub", "k_pub"), fit_thresholds(cal, "check_ref", "k_ref")
    d = arms(tst, thr_b, thr_ab)
    _, preds = read_plan()
    v = prediction_values(d)
    j = judge(v, preds)
    ci = []
    for m in BASE:
        g = d[d.method == m]
        if g.empty:
            continue
        for arm, label in ARMS:
            for o in ("correct", "silent_wrong"):
                e = g[f"out_{arm}"].eq(o)
                lo, hi = GS.boot_ci(g, e)
                ci.append(dict(method=NAME[m], arm=label, outcome=o, value=100 * e.mean(), lo=lo, hi=hi))
    disk = d[(d.method == "lightglue_disk") & d.success.astype(bool) & d.has_pose & (d.k_pub > 1)]
    trans = []
    for kind, g in disk.groupby("kind_pub"):
        trans.append(dict(kind=kind, poses=len(g), made_correct_by_A=int((g.k_ref <= 1).sum()),
                          rejected_by_A_then_B=int((~g.acc_AB).sum()), still_silent_wrong=int(g.out_AB.eq("silent_wrong").sum())))
    trans = pd.DataFrame(trans)
    if len(trans):
        trans["kind"] = pd.Categorical(trans.kind, GS.ANATOMY_KINDS)
        trans = trans.sort_values("kind")
    cor = d[d.method.isin(MATCHERS) & d.success.astype(bool) & (d.k_pub <= 1)]
    cost = pd.DataFrame([dict(method=NAME[m], correct_published=len(g), made_wrong_by_A=int((g.k_ref > 1).sum()),
                              rejected_by_A_then_B=int((~g.acc_AB).sum())) for m, g in cor.groupby("method")])
    appendix = outcome_table(d, methods=sorted(set(d.method) - set(BASE)))
    md = ["# Repairs on the test images\n",
          f"inspalign {__version__}; the plan in FOLLOWUP.md was committed before this run. Thresholds of check B were fitted on "
          "the calibration images only.\n",
          "## Predictions\n", GS.md_table(j),
          "## Outcomes, all five parts pooled (% of pairs)\n", GS.md_table(outcome_table(d), "{:.1f}"),
          "Contour matching: check B is its own score, so B is not an independent check there.\n",
          "95% intervals over test images:\n", GS.md_table(pd.DataFrame(ci), "{:.1f}"),
          "## LightGlue on DISK: what happened to each kind of wrong pose it accepted\n", GS.md_table(trans),
          "## The cost: published correct poses\n", GS.md_table(cost),
          "## Per part\n", GS.md_table(outcome_table(d, by=("part", "method")), "{:.1f}"),
          "## Thresholds\n", GS.md_table(_thr_table(thr_b, thr_ab)),
          f"Median time per pose: refinement {_r(d.t_refine_ms.median())} ms, check {_r(d.t_check_ms.median(), 1)} ms.\n",
          "## Appendix: rotation-search arms\n", GS.md_table(appendix, "{:.1f}") if len(appendix) else "(none)\n"]
    with open(os.path.join(out, "REPORT.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md))
    d.to_csv(os.path.join(out, "evaluated.csv"), index=False)
    j.to_csv(os.path.join(out, "predictions.csv"), index=False)
    print(GS.md_table(j))
    print(f"wrote {out}/REPORT.md")
    return j


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("score", help="refine and check every pose of one run (needs the images)")
    s.add_argument("--config", default=None, help="the part's config (configs/parts/<part>.yaml)")
    s.add_argument("--data", required=True, help="the data folder the run was made on")
    s.add_argument("--run", required=True, help="the evaluate.py output folder (results.csv, pairs.csv)")
    s.add_argument("--out", required=True)
    s.add_argument("--set", required=True, choices=["calib", "test"])
    s.add_argument("--part", default=None, help="part name (default: the config file's name)")
    s.add_argument("--limit", type=int, default=None)
    p = sub.add_parser("pilot", help="calibration images only: estimates next to the predictions")
    p.add_argument("folders", nargs="+", help="score outputs of the calibration runs")
    p.add_argument("--out", required=True)
    r = sub.add_parser("report", help="the test images, after FOLLOWUP.md is committed")
    r.add_argument("--test", nargs="+", required=True)
    r.add_argument("--calib", nargs="+", required=True)
    r.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "score":
        df = score(a.config, a.data, a.run, a.out, a.set, a.part, a.limit)
        print(f"wrote {a.out}/repair.csv: {len(df)} poses")
    elif a.cmd == "pilot":
        pilot(a.folders, a.out)
    else:
        report(a.test, a.calib, a.out)


if __name__ == "__main__":
    main()
