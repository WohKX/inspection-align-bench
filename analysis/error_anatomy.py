"""How wrong are the accepted wrong poses? An analysis after the protocol freeze (PROTOCOL.md, section 12).

    python analysis/error_anatomy.py                                 # -> analysis/error_anatomy/
    python analysis/error_anatomy.py --theme teal --out analysis/error_anatomy_teal --no-report

It reads only files that are published in this repository and runs no method:
    results/<part>/results.csv, pairs.csv           the test runs (poses, errors, scores)
    results/<part>_calib/results.csv                the calibration runs (only for the golden-choice section)
    annotations/<part>/landmarks.json               where published (VisA parts): a check of the part radius
    analysis/overlay_check.csv                      the pictures to look at, with the cause written in by a person

What it computes (definitions in PROTOCOL.md, section 12):
    1. the headline under stress tests: a bootstrap over test images, one golden at a time, the tolerance with the
       degrees-of-freedom correction (a sensitivity only, never a replacement of tau), tau x 2 and x 4
    2. whether the wrong poses are the method's or the annotation's: was another method right on the same pair?
    3. how far off the wrong poses are, in units of the part's tolerance
    4. the tolerance relative to the size of the part (radius of the landmarks)
    5. the anatomy of every wrong accepted pose: near miss, or the error at the landmarks split into a shift of the part's
       centre and a turn (with scale) about it, each compared with tau
    6. whether the method's own score can tell each kind of wrong pose from a correct one (AUROC)
    7. a preview for later work: choosing one golden on the calibration images
    8. the causes written into overlay_check.csv after looking at the pictures

The error split is exact for least-squares landmarks: mean |d|^2 = |centre shift|^2 + mean |turn part|^2 + floor_rms^2,
because the annotation residuals of a least-squares similarity fit are orthogonal to any similarity motion. For a part with
symmetry the residual of the matched labelling is approximated by that of the clicked labelling.
"""
import argparse
import json
import os
import sys
from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from inspalign import __version__  # noqa: E402
from inspalign import gtsummary as GS  # noqa: E402

PARTS = ["pcb", "metal_nut", "screw", "chewing_gum", "fryum"]
LABEL = {"pcb": "PCB", "metal_nut": "Metal nut", "screw": "Screw", "chewing_gum": "Chewing gum", "fryum": "Fryum"}
BASE = ["phase_correlation", "sift_ransac", "lightglue_disk", "lightglue_sift", "contour_shape_match"]
NAME = {"phase_correlation": "Phase correlation", "sift_ransac": "SIFT + RANSAC", "lightglue_disk": "LightGlue on DISK",
        "lightglue_sift": "LightGlue on SIFT", "contour_shape_match": "Contour matching"}
KINDS = ["near miss", "turned", "shifted", "turned and shifted", "spread"]
BANDS = [(1, 2), (2, 4), (4, 10), (10, 20), (20, np.inf)]
N_BOOT, SEED = 4000, 0
CAUSES = ["repeated_feature", "background", "end_for_end", "partial", "near", "unclear", "other"]

THEMES = {
    "repo": dict(surface="#fcfcfb", ink="#0b0b0b", ink2="#52514e", muted="#898781", grid="#e1e0d9", axis="#c3c2b7",
                 accent="#e34948", main="#2a78d6", second="#eb6834", neutral="#898781",
                 kinds={"near miss": "#86b6ef", "turned": "#2a78d6", "shifted": "#eb6834", "turned and shifted": "#0d366b",
                        "spread": "#c3c2b7"},
                 font=["DejaVu Sans"]),
    "teal": dict(surface="#ffffff", ink="#0b1f24", ink2="#3d5257", muted="#5c7377", grid="#e0e2e3", axis="#c9d3d4",
                 accent="#c1440e", main="#028090", second="#0b1f24", neutral="#9fb0b2",
                 kinds={"near miss": "#8fcfc8", "turned": "#028090", "shifted": "#c1440e", "turned and shifted": "#0b1f24",
                        "spread": "#c9d3d4"},
                 font=["Carlito", "Calibri", "DejaVu Sans"]),
}


def r0(v, nd=0):
    """Round half up for display (26.5 -> 27), as the report does."""
    return GS.half_up(v, nd)


# ---------------------------------------------------------------------------------------------------------------------------
# data

def load(root, suffix=""):
    out = []
    for p in PARTS:
        run = os.path.join(root, "results", p + suffix)
        if not os.path.isfile(os.path.join(run, "results.csv")):
            continue
        r = GS.prepare(pd.read_csv(os.path.join(run, "results.csv")))
        pr = pd.read_csv(os.path.join(run, "pairs.csv"), encoding="utf-8-sig")[["pair_id", "gt_sim_rms_px", "n_points"]]
        r = r.drop(columns=[c for c in ("n_points",) if c in r]).merge(pr, on="pair_id", how="left")
        r["part"] = p
        out.append(r)
    R = pd.concat(out, ignore_index=True)
    R = R[R.method != "identity"].copy()
    R["k"] = R.err_mean_px / R.tau_px                                    # error in units of the part's tolerance
    R["acc"] = R.success_b & R.has_pose
    R["right"] = R.has_pose & (R.k <= 1)
    R["sw"] = R.acc & (R.k > 1)                                          # silent wrong
    R["correct"] = R.acc & (R.k <= 1)
    R["shift_k"] = R.err_centroid_px / R.tau_px
    R["turn_k"] = np.sqrt(np.maximum(R.err_rms_px ** 2 - R.err_centroid_px ** 2 - R.gt_sim_rms_px ** 2, 0)) / R.tau_px
    R["kind"] = kind_of(R)
    return R


def kind_of(d):
    return np.select([d.k <= 1, d.k <= 2, (d.shift_k > 1) & (d.turn_k > 1), d.shift_k > 1, d.turn_k > 1],
                     ["correct", "near miss", "turned and shifted", "shifted", "turned"], "spread")


def boot_ci(df, event, n=N_BOOT, seed=SEED):
    """95% interval of the share of pairs with `event`, resampling test images within each part (the unit, PROTOCOL 2)."""
    rng = np.random.default_rng(seed)
    counts = df.assign(e=event).groupby(["part", "test"]).e.agg(["sum", "size"])
    tot = np.zeros(n)
    den = np.zeros(n)
    for _, g in counts.groupby(level="part"):
        s, z = g["sum"].to_numpy(float), g["size"].to_numpy(float)
        idx = rng.integers(0, len(g), size=(n, len(g)))
        tot += s[idx].sum(1)
        den += z[idx].sum(1)
    v = 100 * tot / den
    return float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))


def radius_from_errors(R):
    """rms radius of the landmarks about their centre, from poses turned 5-175 deg: turn_rms / |s e^(i theta) - 1|."""
    th = np.radians(R.err_rot_deg)
    s = 1 + R.err_scale_pct / 100
    amp = np.abs(s * np.exp(1j * th) - 1)
    turn = np.sqrt(np.maximum(R.err_rms_px ** 2 - R.err_centroid_px ** 2 - R.gt_sim_rms_px ** 2, 0))
    ok = R.has_pose & R.err_rot_deg.abs().between(5, 175)
    est = (turn / amp)[ok]
    return est.groupby(R.part[ok]).median()


def radius_from_landmarks(root, part):
    path = os.path.join(root, "annotations", part, "landmarks.json")
    if not os.path.isfile(path):
        return np.nan
    rr = []
    for reg in json.load(open(path, encoding="utf-8"))["regions"].values():
        for im in reg.get("images") or []:
            P = np.array(list((im.get("points") or {}).values()), float)
            if len(P) >= 2:
                rr.append(np.sqrt((np.hypot(*(P - P.mean(0)).T) ** 2).mean()))
    return float(np.median(rr)) if rr else np.nan


# ---------------------------------------------------------------------------------------------------------------------------
# sections

def stress(R, method):
    d = R[R.method == method]
    rows = []
    lo, hi = boot_ci(d, d.sw)
    rows.append(dict(test="as published (tau)", value=100 * d.sw.mean(), lo=lo, hi=hi))
    gi = d.groupby("part").golden.transform(lambda s: s.rank(method="dense").astype(int))
    for g in sorted(gi.unique()):
        x = d[gi == g]
        rows.append(dict(test=f"golden {g} only", value=100 * x.sw.mean(), lo=np.nan, hi=np.nan))
    n = d.n_points.clip(lower=3)
    t_dof = d.tau_px / np.sqrt((n - 2) / n)                               # PROTOCOL 11: the floor understates the click scatter
    e = d.acc & (d.err_mean_px > t_dof)
    lo, hi = boot_ci(d, e)
    rows.append(dict(test="tau corrected for degrees of freedom (sensitivity)", value=100 * e.mean(), lo=lo, hi=hi))
    for m in (2, 4):
        e = d.acc & (d.k > m)
        lo, hi = boot_ci(d, e)
        rows.append(dict(test=f"tau x {m}", value=100 * e.mean(), lo=lo, hi=hi))
    per_part = []
    for p in PARTS:
        x = d[d.part == p]
        if len(x):
            lo, hi = boot_ci(x, x.sw)
            per_part.append(dict(part=LABEL[p], silent_wrong=100 * x.sw.mean(), lo=lo, hi=hi))
    methods = []
    for m in BASE:
        x = R[R.method == m]
        lo, hi = boot_ci(x, x.sw)
        methods.append(dict(method=NAME[m], **{f"tau x {k}": 100 * (x.acc & (x.k > k)).mean() for k in (1, 2, 4)}, lo_x1=lo, hi_x1=hi))
    sweep = []
    for m in BASE:
        x = R[R.method == m]
        for k in np.round(np.geomspace(1, 50, 40), 3):
            sweep.append(dict(method=m, k=k, silent_wrong=100 * (x.acc & (x.k > k)).mean()))
    return pd.DataFrame(rows), pd.DataFrame(per_part), pd.DataFrame(methods), pd.DataFrame(sweep)


def not_annotation(R, method):
    d = R[R.method == method]
    best = R.groupby(["part", "pair_id"]).k.min().rename("best_k")      # best of all arms on the same pair
    others = R[(R.method != method) & R.method.isin(BASE)]
    o_right = others.groupby(["part", "pair_id"]).right.any().rename("other_right")
    o_correct = others.groupby(["part", "pair_id"]).correct.any().rename("other_correct")
    o_best = others.groupby(["part", "pair_id"]).k.min().rename("other_best_k")
    w = d[d.sw].join(o_right, on=["part", "pair_id"]).join(o_correct, on=["part", "pair_id"]).join(o_best, on=["part", "pair_id"])
    rows = []
    for p in PARTS:
        x = w[w.part == p]
        if len(x):
            rows.append(dict(part=LABEL[p], wrong=len(x), another_found_right=int(x.other_right.sum()),
                             another_correct=int(x.other_correct.sum()),
                             pairs_nobody_solved=int((best.loc[p] > 1).sum()), pairs=int(len(best.loc[p]))))
    near = w[w.kind == "near miss"]
    info = dict(near=len(near), near_other_right=int(near.other_right.sum()), near_other_best_k=float(near.other_best_k.median()),
                near_floor_k=float((near.gt_floor_mean_px / near.tau_px).median()),
                all_floor_k=float((d.gt_floor_mean_px / d.tau_px).median()),
                wrong=len(w), wrong_other_right=int(w.other_right.sum()), wrong_other_correct=int(w.other_correct.sum()))
    return pd.DataFrame(rows), info


def how_far(R, method):
    w = R[(R.method == method) & R.sw]
    bands = [dict(band=f"{a:g}-{b:g} tau" if np.isfinite(b) else f"over {a:g} tau", n=int(((w.k > a) & (w.k <= b)).sum()))
             for a, b in BANDS]
    bands = pd.DataFrame(bands)
    bands["share"] = 100 * bands.n / max(len(w), 1)
    parts = w.groupby("part").agg(wrong=("k", "size"), median_tau=("k", "median"), max_tau=("k", "max"),
                                  median_px=("err_mean_px", "median")).reindex([p for p in PARTS if p in set(w.part)])
    parts.index = parts.index.map(LABEL)
    return bands, parts, w


def tolerance_scale(root, R):
    est = radius_from_errors(R)
    rows = []
    for p in PARTS:
        if p not in est:
            continue
        tau = float(R[R.part == p].tau_px.iloc[0])
        r = float(est[p])
        rows.append(dict(part=LABEL[p], tau_px=tau, radius_px=r, radius_from_landmarks_px=radius_from_landmarks(root, p),
                         tau_pct_of_radius=100 * tau / r, turn_deg_that_alone_moves_points_by_tau=float(np.degrees(tau / r))))
    return pd.DataFrame(rows)


def anatomy(R, method, radius):
    counts = []
    for m in BASE:
        w = R[(R.method == m) & R.sw]
        c = pd.crosstab(w.part, w.kind).reindex(index=[p for p in PARTS], columns=KINDS).fillna(0).astype(int)
        c.loc["all"] = c.sum()
        c.insert(0, "method", NAME[m])
        c.index = [LABEL.get(i, i) for i in c.index]
        counts.append(c.reset_index().rename(columns={"index": "part"}))
    counts = pd.concat(counts, ignore_index=True)
    w = R[(R.method == method) & R.sw].copy()
    rad = w.part.map(radius)
    w["rot_k"] = rad * 2 * np.sin(np.radians(w.err_rot_deg.abs()) / 2) / w.tau_px
    w["scale_k"] = rad * (w.err_scale_pct.abs() / 100) / w.tau_px
    sig = w.groupby(["part", "kind"]).agg(n=("k", "size"), median_tau=("k", "median"), centre_shift_tau=("shift_k", "median"),
                                          turn_tau=("turn_k", "median"), turn_deg=("err_rot_deg", lambda s: s.abs().median()),
                                          scale_pct=("err_scale_pct", lambda s: s.abs().median())).reset_index()
    sig["part"] = pd.Categorical(sig.part, PARTS)
    sig["kind"] = pd.Categorical(sig.kind, KINDS)
    sig = sig.sort_values(["part", "kind"])
    sig["part"] = sig.part.map(LABEL)
    turned = w[w.kind.isin(["turned", "turned and shifted"])]
    scale_note = dict(turned=len(turned), scale_larger=int((turned.scale_k > turned.rot_k).sum()))
    old = np.where(w.k <= 2, "near miss", np.where(w.err_rot_deg.abs() > 20, "turned > 20 deg", "turned <= 20 deg"))
    old_vs_new = pd.crosstab(pd.Series(old, name="20-degree rule"), pd.Series(w.kind.to_numpy(), name="this split")).reindex(columns=KINDS).fillna(0).astype(int)
    old_sens = pd.DataFrame([dict(cut_deg=c, turned=int(((w.k > 2) & (w.err_rot_deg.abs() > c)).sum()),
                                  not_turned=int(((w.k > 2) & (w.err_rot_deg.abs() <= c)).sum())) for c in (5, 10, 20, 30, 45)])
    return counts, sig, scale_note, old_vs_new, old_sens, w


def score_by_kind(R, methods=("lightglue_disk", "lightglue_sift", "sift_ransac")):
    rows = []
    for m in methods:
        d = R[(R.method == m) & R.acc]
        for p in PARTS:
            g = d[d.part == p]
            c = g[g.kind == "correct"].score
            for k in KINDS:
                x = g[g.kind == k].score
                if len(c) >= 3 and len(x) >= 3:
                    s = pd.concat([c, x])
                    rows.append(dict(method=NAME[m], part=LABEL[p], kind=k, correct_poses=len(c), poses_of_kind=len(x),
                                     median_score_correct=float(c.median()), median_score_kind=float(x.median()),
                                     auroc=GS.auroc(s, np.r_[np.ones(len(c), bool), np.zeros(len(x), bool)])))
    return pd.DataFrame(rows)


def golden_pick(R, C):
    rows = []
    for m in BASE:
        for p in PARTS:
            cal, tst = C[(C.method == m) & (C.part == p)], R[(R.method == m) & (R.part == p)]
            if cal.empty or tst.empty:
                continue
            c_sw, c_cor = cal.groupby("golden").sw.mean(), cal.groupby("golden").correct.mean()
            pick = sorted(c_sw.index, key=lambda g: (round(float(c_sw[g]), 9), -float(c_cor[g]), str(g)))[0]
            t_sw = tst.groupby("golden").sw.mean()
            rows.append(dict(method=NAME[m], part=LABEL[p], picked_on_calibration=pick,
                             silent_wrong_all_goldens=100 * tst.sw.mean(), silent_wrong_picked=100 * t_sw[pick],
                             best_golden=100 * t_sw.min(), worst_golden=100 * t_sw.max()))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------------------------------------------------------
# the pictures to look at (written once, then filled in by a person; never overwritten)

def overlay_list(w, per_kind=6, near_per_part=3):
    pick = []
    for (p, k), g in w.groupby(["part", "kind"]):
        n = near_per_part if k == "near miss" else per_kind
        g = g.sort_values("k")
        idx = np.unique(np.linspace(0, len(g) - 1, min(n, len(g))).round().astype(int))
        pick.append(g.iloc[idx])
    s = pd.concat(pick)
    s["part"] = pd.Categorical(s.part, PARTS)
    s = s.sort_values(["part", "kind", "k"])
    safe = lambda x: "".join(c if c.isalnum() or c in "-_." else "_" for c in x)
    return pd.DataFrame(dict(part=s.part.astype(str), method=s.method, pair_id=s.pair_id,
                             overlay=[f"overlays/{safe(pid.replace('/', '__') + '__' + m)}.png" for pid, m in zip(s.pair_id, s.method)],
                             kind=s.kind, error_tau=s.k.round(1), centre_shift_tau=s.shift_k.round(1), turn_tau=s.turn_k.round(1),
                             turn_deg=s.err_rot_deg.round(1), score=s.score, cause="", note=""))


def causes(path):
    if not os.path.isfile(path):
        return None, 0
    c = pd.read_csv(path, dtype=str, keep_default_na=False)
    done = c[c.cause.str.strip() != ""]
    if done.empty:
        return None, len(c)
    bad = sorted(set(done.cause.str.strip()) - set(CAUSES))
    if bad:
        raise SystemExit(f"{path}: unknown cause(s) {bad}; use one of {CAUSES} (and the note column for detail)")
    t = pd.crosstab([done.part.map(LABEL), done.kind], done.cause.str.strip()).reindex(columns=CAUSES).fillna(0).astype(int)
    t["looked_at"] = t.sum(axis=1)
    return t.reset_index(), len(c)


# ---------------------------------------------------------------------------------------------------------------------------
# figures

def _setup(theme):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    T = THEMES[theme]
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": T["font"], "font.size": 12, "text.color": T["ink"],
                         "axes.labelcolor": T["ink2"], "xtick.color": T["ink2"], "ytick.color": T["ink2"], "axes.edgecolor": T["axis"],
                         "axes.linewidth": 0.8, "figure.facecolor": T["surface"], "axes.facecolor": T["surface"],
                         "savefig.facecolor": T["surface"]})
    return plt, T


def _clean(ax, T, grid="x"):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(T["axis"])
    if grid:
        ax.grid(axis=grid, color=T["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def figures(out, theme, method, st, st_parts, sweep, bands, tol, counts, sbk, solv):
    plt, T = _setup(theme)
    W, H, DPI = 8.0, 5.0, 200
    files = []

    def save(fig, name):
        p = os.path.join(out, name)
        fig.savefig(p, dpi=DPI)
        plt.close(fig)
        files.append(p)

    # 1. the headline under stress tests
    fig, ax = plt.subplots(figsize=(W, H))
    fig.subplots_adjust(left=0.27, right=0.95, top=0.95, bottom=0.14)
    y = np.arange(len(st))[::-1]
    short = {"as published (tau)": "As published", "tau corrected for degrees of freedom (sensitivity)": "Tau, DoF-corrected*",
             "tau x 2": "Tolerance x 2", "tau x 4": "Tolerance x 4"}
    for yy, r in zip(y, st.itertuples()):
        if np.isfinite(r.lo):
            ax.plot([r.lo, r.hi], [yy, yy], color=T["accent"], linewidth=9, solid_capstyle="round", alpha=0.22, zorder=2)
        ax.scatter([r.value], [yy], s=110, color=T["accent"], edgecolor=T["surface"], linewidth=1.5, zorder=3)
        ax.text((r.hi if np.isfinite(r.hi) else r.value) + 2.5, yy, f"{r0(r.value)}%", ha="left", va="center", fontsize=13,
                color=T["ink"], fontweight="bold")
    ax.set_yticks(y, [short.get(t, t[0].upper() + t[1:]) for t in st.test], fontsize=12)
    ax.set_xlim(0, 100); ax.set_ylim(-0.6, len(st) - 0.4)
    ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"])
    ax.set_xlabel("wrong poses accepted, share of pairs (shaded: 95% interval over test images)", fontsize=10)
    _clean(ax, T)
    save(fig, "a1_headline_stress.png")

    # 2. silent wrong against the tolerance, every method
    fig, ax = plt.subplots(figsize=(W, H))
    fig.subplots_adjust(left=0.09, right=0.95, top=0.95, bottom=0.14)
    styles = {"lightglue_disk": (T["accent"], "-", 3.2), "lightglue_sift": (T["main"], "-", 2.4),
              "phase_correlation": (T["neutral"], (0, (5, 3)), 2.0), "sift_ransac": (T["neutral"], (0, (1, 2)), 2.2),
              "contour_shape_match": (T["neutral"], "-", 1.4)}
    for m in BASE:
        s = sweep[(sweep.method == m) & (sweep.k <= 20)]
        col, ls, lw = styles[m]
        ax.plot(s.k, s.silent_wrong, color=col, linestyle=ls, linewidth=lw, zorder=3 if m == method else 2, label=NAME[m])
    d = sweep[sweep.method == method]
    for k in (1, 2, 4):
        v = float(np.interp(np.log(k), np.log(d.k), d.silent_wrong))
        ax.scatter([k], [v], s=60, color=T["accent"], edgecolor=T["surface"], linewidth=1.5, zorder=4)
        ax.text(k * 1.05, v + 2.2, f"{r0(v)}%", fontsize=12, fontweight="bold", color=T["ink"])
    ax.legend(loc="upper right", frameon=False, fontsize=10.5, handlelength=2.6)
    ax.set_xscale("log")
    ax.set_xticks([1, 2, 4, 10, 20], ["1 x", "2 x", "4 x", "10 x", "20 x"])
    ax.minorticks_off()
    ax.set_xlim(0.95, 20); ax.set_ylim(0, 72)
    ax.set_yticks([0, 20, 40, 60], ["0", "20", "40", "60%"])
    ax.set_xlabel("tolerance, as a multiple of the part's tau", fontsize=10)
    ax.set_ylabel("wrong poses accepted (share of pairs)", fontsize=10)
    _clean(ax, T, "y")
    ax.spines["left"].set_visible(False)
    save(fig, "a2_tolerance_sweep.png")

    # 3. how far off: bands
    fig, ax = plt.subplots(figsize=(W, H))
    fig.subplots_adjust(left=0.08, right=0.97, top=0.9, bottom=0.14)
    x = np.arange(len(bands))
    cols = [T["kinds"]["near miss"]] + [T["accent"]] * (len(bands) - 1)
    ax.bar(x, bands.n, width=0.62, color=cols)
    for xx, r in zip(x, bands.itertuples()):
        ax.text(xx, r.n + 4, f"{r.n}  ({r0(r.share)}%)", ha="center", va="bottom", fontsize=12, color=T["ink"])
    ax.set_xticks(x, [b.replace("-", " to ") for b in bands.band])
    ax.set_yticks([])
    ax.set_ylim(0, bands.n.max() * 1.18)
    ax.set_xlabel(f"how far off, in units of the part's tolerance ({NAME[method]}, {int(bands.n.sum())} wrong poses accepted)", fontsize=10)
    _clean(ax, T, None)
    save(fig, "a3_how_far.png")

    # 4. anatomy per part
    c = counts[(counts.method == NAME[method]) & (counts.part != "all")].set_index("part")
    fig, ax = plt.subplots(figsize=(W, H))
    fig.subplots_adjust(left=0.16, right=0.97, top=0.82, bottom=0.12)
    yy = np.arange(len(c))[::-1]
    left = np.zeros(len(c))
    kinds = [k for k in KINDS if c[k].sum() > 0]
    for k in kinds:
        v = c[k].to_numpy(float)
        ax.barh(yy, v, left=left, height=0.62, color=T["kinds"][k], edgecolor=T["surface"], linewidth=1.5)
        for i in range(len(v)):
            if v[i] >= 6:
                dark = k in ("turned", "turned and shifted", "shifted")
                ax.text(left[i] + v[i] / 2, yy[i], f"{int(v[i])}", ha="center", va="center", fontsize=11,
                        color="#ffffff" if dark else T["ink"])
        left += v
    for i, p in enumerate(c.index):
        ax.text(left[i] + 1.5, yy[i], f"{int(left[i])}", va="center", fontsize=11, color=T["ink2"])
    ax.set_yticks(yy, list(c.index))
    ax.set_xticks([])
    ax.set_xlim(0, left.max() * 1.08)
    handles = [plt.Rectangle((0, 0), 1, 1, color=T["kinds"][k]) for k in kinds]
    fig.legend(handles, kinds, loc="upper left", bbox_to_anchor=(0.16, 0.99), ncol=len(kinds), frameon=False, fontsize=11,
               handlelength=1.2, columnspacing=1.4)
    _clean(ax, T, None)
    ax.spines["bottom"].set_visible(False)
    save(fig, "a4_anatomy_by_part.png")

    # 5. the tolerance relative to the part's size
    t = tol.set_index("part").reindex([LABEL[p] for p in PARTS]).dropna(subset=["tau_pct_of_radius"])
    fig, ax = plt.subplots(figsize=(W, H))
    fig.subplots_adjust(left=0.16, right=0.70, top=0.86, bottom=0.12)
    yy = np.arange(len(t))[::-1]
    ax.set_xlim(0, float(t.tau_pct_of_radius.max()) * 1.22)
    ax.barh(yy, t.tau_pct_of_radius, height=0.55, color=T["main"])
    for i, r in enumerate(t.itertuples()):
        ax.text(r.tau_pct_of_radius + 0.3, yy[i], f"{r0(r.tau_pct_of_radius, 1)}%", va="center", fontsize=12, color=T["ink"])
        ax.text(1.02, yy[i], f"{r0(r.turn_deg_that_alone_moves_points_by_tau, 1)}°  ({r0(r.tau_px, 1)} px)", va="center",
                fontsize=12, color=T["ink"], transform=ax.get_yaxis_transform())
    ax.text(1.02, len(t) - 0.55, "a turn that alone\nbreaks tolerance", fontsize=10.5, color=T["ink2"], va="bottom",
            transform=ax.get_yaxis_transform())
    ax.text(0, len(t) - 0.55, "tolerance as a share of the part's radius", fontsize=10.5, color=T["ink2"], va="bottom")
    ax.set_yticks(yy, list(t.index))
    ax.set_xticks([])
    ax.set_ylim(-0.6, len(t) - 0.1)
    _clean(ax, T, None)
    ax.spines["bottom"].set_visible(False)
    save(fig, "a5_tolerance_vs_size.png")

    # 6. can the own score see each kind?
    s = sbk[sbk.method.isin([NAME["lightglue_disk"], NAME["lightglue_sift"]])]
    ks = [k for k in KINDS if k in set(s.kind)]
    fig, ax = plt.subplots(figsize=(W, H))
    fig.subplots_adjust(left=0.24, right=0.97, top=0.86, bottom=0.14)
    ax.axvspan(0, 0.5, color=T["grid"], alpha=0.6, zorder=0)
    ax.axvline(0.5, color=T["muted"], linewidth=1, linestyle=(0, (4, 4)))
    ax.text(0.25, len(ks) - 0.45, "the wrong poses score HIGHER", ha="center", fontsize=10, color=T["ink2"])
    for j, (mname, col, dy, mk) in enumerate([(NAME["lightglue_disk"], T["accent"], -0.12, "o"),
                                              (NAME["lightglue_sift"], T["main"], 0.12, "s")]):
        for i, k in enumerate(ks):
            v = s[(s.method == mname) & (s.kind == k)]
            ax.scatter(v.auroc, np.full(len(v), len(ks) - 1 - i + dy), s=70, color=col, marker=mk, edgecolor=T["surface"],
                       linewidth=1.2, zorder=3, label=mname if i == 0 else None)
    ax.set_yticks(np.arange(len(ks))[::-1], ks)
    ax.set_xlim(0, 1); ax.set_ylim(-0.6, len(ks) - 0.1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0", "0.25", "0.5", "0.75", "1"])
    ax.set_xlabel("AUROC of the own score, correct vs this kind (a mark per part; 0.5 = coin flip)", fontsize=10)
    fig.legend(loc="upper left", bbox_to_anchor=(0.24, 0.99), ncol=2, frameon=False, fontsize=11)
    _clean(ax, T)
    save(fig, "a6_score_by_kind.png")

    # 7. was another method right on the same pair?
    v = solv.set_index("part")
    fig, ax = plt.subplots(figsize=(W, H))
    fig.subplots_adjust(left=0.16, right=0.86, top=0.86, bottom=0.12)
    yy = np.arange(len(v))[::-1]
    ax.barh(yy, v.wrong, height=0.6, color=T["grid"])
    ax.barh(yy, v.another_found_right, height=0.6, color=T["main"])
    for i, r in enumerate(v.itertuples()):
        ax.text(r.wrong + 1.5, yy[i], f"{r.another_found_right} of {r.wrong}", va="center", fontsize=12, color=T["ink"])
    ax.set_yticks(yy, list(v.index))
    ax.set_xticks([])
    handles = [plt.Rectangle((0, 0), 1, 1, color=T["main"]), plt.Rectangle((0, 0), 1, 1, color=T["grid"])]
    fig.legend(handles, ["another method found the right pose on the same pair", "no other method did"], loc="upper left",
               bbox_to_anchor=(0.16, 0.99), ncol=1, frameon=False, fontsize=11)
    _clean(ax, T, None)
    ax.spines["bottom"].set_visible(False)
    save(fig, "a7_solvable.png")
    return files


# ---------------------------------------------------------------------------------------------------------------------------

def table(df, fmt="{:.0f}"):
    return GS.md_table(df, fmt)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=ROOT, help="the repository folder")
    ap.add_argument("--out", default=os.path.join(ROOT, "analysis", "error_anatomy"))
    ap.add_argument("--method", default="lightglue_disk")
    ap.add_argument("--theme", default="repo", choices=sorted(THEMES))
    ap.add_argument("--overlay-check", default=os.path.join(ROOT, "analysis", "overlay_check.csv"))
    ap.add_argument("--no-report", action="store_true", help="figures only")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)

    R = load(a.root)
    st, st_parts, st_methods, sweep = stress(R, a.method)
    solv, ann = not_annotation(R, a.method)
    bands, far_parts, far_w = how_far(R, a.method)
    tol = tolerance_scale(a.root, R)
    radius = {p: float(tol.set_index("part").radius_px[LABEL[p]]) for p in PARTS if LABEL[p] in set(tol.part)}
    counts, sig, scale_note, old_vs_new, old_sens, w = anatomy(R, a.method, radius)
    sbk = score_by_kind(R)
    files = figures(a.out, a.theme, a.method, st, st_parts, sweep, bands, tol, counts, sbk, solv)
    if a.no_report:
        print(f"wrote {len(files)} figures to {a.out}")
        return

    if not os.path.isfile(a.overlay_check):
        overlay_list(w).to_csv(a.overlay_check, index=False)
        print(f"wrote {a.overlay_check}: pictures to look at; write a cause into each row ({', '.join(CAUSES)})")
    ct, n_listed = causes(a.overlay_check)
    gp = pd.DataFrame()
    try:
        gp = golden_pick(R, load(a.root, "_calib"))
    except ValueError:
        pass

    for name, df in [("stress.csv", st), ("stress_by_part.csv", st_parts), ("stress_methods.csv", st_methods), ("sweep.csv", sweep),
                     ("not_annotation.csv", solv), ("how_far.csv", bands), ("how_far_by_part.csv", far_parts.reset_index()),
                     ("tolerance_vs_size.csv", tol), ("anatomy_counts.csv", counts), ("anatomy_signatures.csv", sig),
                     ("score_by_kind.csv", sbk), ("golden_pick.csv", gp)]:
        df.to_csv(os.path.join(a.out, name), index=False)
    w[["part", "method", "pair_id", "golden", "test", "k", "shift_k", "turn_k", "err_rot_deg", "err_scale_pct", "err_mean_px", "score",
       "kind"]].to_csv(os.path.join(a.out, "wrong_poses.csv"), index=False)

    M = NAME[a.method]
    pub = st.iloc[0]
    g = st[st.test.str.startswith("golden")]
    dof = st[st.test.str.startswith("tau corrected")].iloc[0]
    x2, x4 = st[st.test == "tau x 2"].iloc[0], st[st.test == "tau x 4"].iloc[0]
    allk = counts[(counts.method == M) & (counts.part == "all")].iloc[0]
    md = [f"# How wrong are the accepted wrong poses?\n",
          f"An analysis after the protocol freeze (PROTOCOL.md, section 12), from the published result files only; inspalign "
          f"{__version__}. Method in focus: {M}. Rebuild: `python analysis/error_anatomy.py`. Numbers are rounded half up.\n",
          "## 1. The headline under stress tests\n",
          f"{M} accepted a wrong pose on {r0(pub.value)}% of {int((R.method == a.method).sum())} pairs (95% interval "
          f"{r0(pub.lo)}-{r0(pub.hi)}%, resampling the {R.groupby('part').test.nunique().sum()} test images within each part). "
          f"With one golden only: {', '.join(f'{r0(v)}%' for v in g.value)}. With the degrees-of-freedom correction of tau "
          f"(sensitivity only; tau stays as frozen): {r0(dof.value)}%. At 2 x tau: {r0(x2.value)}% ({r0(x2.lo)}-{r0(x2.hi)}); "
          f"at 4 x tau: {r0(x4.value)}% ({r0(x4.lo)}-{r0(x4.hi)}).\n",
          table(st.rename(columns={"value": "silent wrong %", "lo": "95% low", "hi": "95% high"})),
          "Per part (95% interval over test images):\n", table(st_parts),
          "Every method, wrong poses accepted (%) at 1, 2 and 4 x tau:\n", table(st_methods),
          "![](a1_headline_stress.png)\n", "![](a2_tolerance_sweep.png)\n",
          "## 2. The method's error, not the annotation's\n",
          f"Of the {ann['wrong']} wrong poses {M} accepted, another method found the right pose on the same pair for "
          f"{ann['wrong_other_right']}, and another method was correct (right and accepted) for {ann['wrong_other_correct']}. "
          f"Of its {ann['near']} near misses (1-2 x tau), {ann['near_other_right']} had another method within tau "
          f"(median {r0(ann['near_other_best_k'], 2)} x tau). The annotation floor of those pairs is typical "
          f"(median {r0(ann['near_floor_k'], 2)} x tau, all pairs {r0(ann['all_floor_k'], 2)}). Pairs no arm solved: see the "
          f"last column; on the screw, almost none was solved by anything at its tolerance.\n",
          table(solv), "![](a7_solvable.png)\n",
          "## 3. How far off\n",
          f"{len(far_w)} wrong poses accepted; error at the landmarks: median {r0(far_w.err_mean_px.median())} px, largest "
          f"{r0(far_w.err_mean_px.max())} px. More than 4 x tau: {int((far_w.k > 4).sum())}; more than 10 x tau: "
          f"{int((far_w.k > 10).sum())}.\n", table(bands, "{:.1f}"), table(far_parts.reset_index().rename(columns={"part": "part"}), "{:.1f}"),
          "![](a3_how_far.png)\n",
          "## 4. The tolerance relative to the part\n",
          "Radius: rms distance of the landmarks from their centre, estimated from the errors of turned poses "
          "(turn part / |s e^(i theta) - 1|) and checked against the published landmarks where they exist.\n",
          table(tol, "{:.2f}"), "![](a5_tolerance_vs_size.png)\n",
          "## 5. The anatomy of the wrong poses\n",
          "Near miss: 1-2 x tau. Beyond that, the error at the landmarks is split into the shift of the part's centre and the "
          "turn (with scale) about it, each compared with tau: turned (only the turn exceeds tau), shifted (only the shift), "
          "turned and shifted (both), spread (neither alone; did not occur).\n",
          f"{M}: {', '.join(f'{k} {int(allk[k])}' for k in KINDS if allk[k])}. The turn part includes scale; scale alone is "
          f"larger than the turn in {scale_note['scale_larger']} of {scale_note['turned']} turned poses.\n",
          table(counts), "Signatures (medians):\n", table(sig, "{:.1f}"), "![](a4_anatomy_by_part.png)\n",
          "Why not a fixed angle (for example 20 degrees): the turn that alone breaks tolerance ranges from under 1 degree to "
          "10 degrees (section 4), and the count of 'turned' poses depends on the cut:\n", table(old_sens),
          table(old_vs_new.reset_index()),
          "## 6. Can the method's own score see each kind?\n",
          "AUROC of the method's score, correct accepted poses against the accepted poses of one kind, within a part (at least 3 "
          "of each). Below 0.5 the wrong poses score higher than the correct ones.\n", table(sbk, "{:.2f}"),
          "![](a6_score_by_kind.png)\n",
          "## 7. Preview: one golden chosen on the calibration images\n",
          "The golden with the fewest wrong accepted poses on the 10 calibration images of the part, used on the test images. "
          "Not part of any reported result; kept for later work.\n", table(gp) if len(gp) else "(no calibration runs)\n",
          "## 8. Causes, from looking at the pictures\n"]
    if ct is None:
        md.append(f"Not filled in yet: `{os.path.relpath(a.overlay_check, a.root)}` lists {n_listed} pictures (the `overlay` "
                  f"column, inside each part's run folder; overlays are not published). Write one of {', '.join(CAUSES)} into "
                  f"`cause` for each, then re-run. Only causes counted here are claimed anywhere.\n")
    else:
        md += [f"Looked at {int(ct.looked_at.sum())} of {n_listed} listed pictures.\n", table(ct)]
    with open(os.path.join(a.out, "REPORT.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print(f"wrote {a.out}: REPORT.md, {len(files)} figures, CSVs")


if __name__ == "__main__":
    main()
