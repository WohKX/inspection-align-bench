"""How safe are the margins of the predictions? The resampling and the odds quoted in FOLLOWUP.md, section 7.

    python analysis/pilot_margins.py                       # -> analysis/pilot_margins/REPORT.md

It reads only files published in this repository and runs no method:
    repair/pilot/pilot_evaluated.csv       the pilot: every calibration pose under every arm, judged on held-out halves
    repair/<part>_calib/                   the scored calibration poses (for the thresholds the test run will use)
    results/<part>/results.csv             the published test runs (only to size each prediction's pool per part)
    configs/parts/<part>.yaml              each part's tolerance tau
    FOLLOWUP.md                            the predictions' bounds

What it computes:
    1. P4, P5 and P7: the pilot's rate per part, weighted by the test set's mix of parts, and how often each prediction's
       bound holds when the calibration images are resampled. Each of the 4,000 resamples draws a part's 10 calibration
       images again with replacement (seed 0, parts in alphabetical order) and recomputes the weighted rate. It measures how
       much the estimate rests on which images happened to be drawn; it does not cover the difference between calibration
       and test images. Where a resample has no pose of a part's pool, that part is left out of the weighted rate, except P5
       on a part where B accepts nothing after A (the screw): its rate is 0, as it must be.
    2. P6 and P8: their pools are too small to resample (4 and 3 calibration poses), so the odds come from a binomial with
       the rate seen so far:
       P6, second half: the share of the PCB's shifted LightGlue on DISK poses that B alone rejects and A then B lets
           through, at the thresholds the test run uses (fitted on all calibration images; in-sample).
       P8: the share of the screw's test pairs on which contour matching's own published pose, the edge optimum, is 1-3 tau
           off: the polish (which ends at that optimum) would move a right pose there.
"""
import argparse
import glob
import math
import os
import sys

import numpy as np
import pandas as pd
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from inspalign import repair as R   # noqa: E402

PARTS = ["chewing_gum", "fryum", "metal_nut", "pcb", "screw"]
SIFTS = ["sift_ransac", "lightglue_sift"]
N_BOOT, SEED = 4000, 0


def _accepted(d):
    return d.success.astype(str).str.lower().isin(["true", "1", "1.0"])


def tau_of(part):
    return float(yaml.safe_load(open(os.path.join(ROOT, "configs", "parts", f"{part}.yaml"), encoding="utf-8"))["tau_px"])


def test_pools():
    """Per part, the size of each prediction's pool on the published test runs (the weights)."""
    pools = {"P4": {}, "P5": {}, "P7": {}, "P3": {}}
    for p in PARTS:
        d = pd.read_csv(os.path.join(ROOT, "results", p, "results.csv"))
        k = d.err_mean_px / tau_of(p)
        acc = _accepted(d) & d.err_mean_px.notna()
        disk = d.method.eq("lightglue_disk")
        pools["P4"][p] = int((disk & acc & (k > 4)).sum())
        pools["P5"][p] = int((d.method.isin(SIFTS) & acc & (k <= 1)).sum())
        pools["P7"][p] = int(disk.sum())
        pools["P3"][p] = int((d.method.isin(R.MATCHERS) & acc & (k <= 1)).sum())
    return pools


def per_image(ev, test_ids):
    """For each part and calibration image: numerator and denominator of each rate."""
    disk = ev[ev.method == "lightglue_disk"]
    acc = disk.success.astype(bool) & disk.has_pose
    far4 = disk[acc & (disk.k_pub > 4)]
    sift_right = ev[ev.method.isin(SIFTS) & ev.success.astype(bool) & (ev.k_pub <= 1)]
    out = {}
    for p in PARTS:
        ids = test_ids[p]
        def count(df, mask=None):
            g = df[df.part == p]
            s = (mask[g.index] if mask is not None else pd.Series(True, index=g.index))
            return np.array([int(s[g.test == t].sum()) for t in ids], float)
        out[p] = dict(
            p4_num=count(far4, ~far4.acc_AB), p4_den=count(far4),
            p5_num=count(sift_right, sift_right.out_AB.eq("correct")), p5_den=count(sift_right),
            p7_sil=count(disk, disk.out_AB.eq("silent_wrong")), p7_cor=count(disk, disk.out_AB.eq("correct")),
            p7_den=count(disk))
    return out


def resample(ev, pools, accept_none_after_a):
    test_ids = {p: sorted(ev[ev.part == p].test.astype(str).unique()) for p in PARTS}
    ev = ev.assign(test=ev.test.astype(str))
    c = per_image(ev, test_ids)
    rng = np.random.default_rng(SEED)
    picks = []                                         # the same draws, in the same order, as the run of 2026-11-30
    for _ in range(N_BOOT):
        row = {}
        for p in PARTS:
            row[p] = rng.choice(len(test_ids[p]), size=len(test_ids[p]), replace=True)
        picks.append(row)

    def estimate(pick):
        def rate(p, num, den, empty=None):
            n, m = c[p][num][pick[p]].sum(), c[p][den][pick[p]].sum()
            return n / m if m else empty
        r4 = [(rate(p, "p4_num", "p4_den"), w) for p, w in pools["P4"].items() if w]
        r5 = [(rate(p, "p5_num", "p5_den", 0.0 if accept_none_after_a.get(p) else None), w) for p, w in pools["P5"].items() if w]
        r4 = [(r, w) for r, w in r4 if r is not None]
        r5 = [(r, w) for r, w in r5 if r is not None]
        w7 = [pools["P7"][p] for p in PARTS]
        sil = np.average([rate(p, "p7_sil", "p7_den") for p in PARTS], weights=w7)
        cor = np.average([rate(p, "p7_cor", "p7_den") for p in PARTS], weights=w7)
        return (np.average([r for r, _ in r4], weights=[w for _, w in r4]),
                np.average([r for r, _ in r5], weights=[w for _, w in r5]), sil, cor)

    point = estimate({p: np.arange(len(test_ids[p])) for p in PARTS})
    boot = np.array([estimate(pk) for pk in picks])
    return point, boot


def binom_at_least(k, n, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pilot", default=os.path.join(ROOT, "repair", "pilot", "pilot_evaluated.csv"))
    ap.add_argument("--calib", nargs="*", default=None, help="scored calibration folders (default: repair/<part>_calib)")
    ap.add_argument("--out", default=os.path.join(HERE, "pilot_margins"))
    a = ap.parse_args(argv)
    _, preds = R.read_plan(os.path.join(ROOT, "FOLLOWUP.md"))
    folders = a.calib or [os.path.join(ROOT, "repair", f"{p}_calib") for p in PARTS]
    cal = R.load(folders)
    thr_b, thr_ab = R.fit_thresholds(cal, "check_pub", "k_pub"), R.fit_thresholds(cal, "check_ref", "k_ref")
    accept_none_after_a = {p: (thr_ab.get(p) or {}).get("threshold") is None for p in PARTS}
    pools = test_pools()
    ev = pd.read_csv(a.pilot)
    point, boot = resample(ev, pools, accept_none_after_a)

    b4, b5 = preds["P4"]["min_rejected_share"], preds["P5"]["min_kept_share"]
    s7, c7 = preds["P7"]["max_silent_share"], preds["P7"]["min_correct_share"]
    rows = [
        ("P4", "rejected by A then B, of LightGlue on DISK's accepted poses beyond 4 x tau", f">= {b4:.0%}", 0, boot[:, 0] >= b4),
        ("P5", "kept, of SIFT + RANSAC's and LightGlue on SIFT's correct poses", f">= {b5:.0%}", 1, boot[:, 1] >= b5),
        ("P7", "LightGlue on DISK silent wrong, all pairs", f"< {s7:.0%}", 2, boot[:, 2] < s7),
        ("P7", "LightGlue on DISK correct, all pairs", f">= {c7:.0%}", 3, boot[:, 3] >= c7),
    ]
    tab = pd.DataFrame([dict(prediction=k, quantity=q, bound=b, estimate=f"{100 * point[i]:.1f}%",
                             p5=f"{100 * np.percentile(boot[:, i], 5):.1f}%", p95=f"{100 * np.percentile(boot[:, i], 95):.1f}%",
                             held_in=f"{int(ok.sum())} of {N_BOOT} ({100 * ok.mean():.2f}%)") for k, q, b, i, ok in rows])
    both7 = ((boot[:, 2] < s7) & (boot[:, 3] >= c7)).mean()

    # P6: at the thresholds the test run uses (in-sample), the PCB's shifted DISK poses B alone rejects and A then B lets through
    full = R.arms(cal, thr_b, thr_ab)
    disk = full[(full.method == "lightglue_disk") & full.success.astype(bool) & full.has_pose]
    sh = disk[(disk.part == "pcb") & (disk.kind_pub == "shifted")]
    through = int((~sh.acc_B & sh.acc_AB).sum())
    rate6 = through / len(sh) if len(sh) else float("nan")
    n6, k6 = preds["P6"]["of"], preds["P6"]["min_let_through_by_A"]
    odds6 = binom_at_least(k6, n6, rate6)
    # P8: share of the screw's test pairs where contour matching's own pose is 1-3 tau off
    sc = pd.read_csv(os.path.join(ROOT, "results", "screw", "results.csv"))
    cs = sc[sc.method == "contour_shape_match"]
    kk = cs.err_mean_px / tau_of("screw")
    off = int(((kk > 1) & (kk <= 3)).sum())
    rate8 = off / len(cs)
    n8, k8 = preds["P8"]["of"], preds["P8"]["min_spoiled"]
    odds8 = binom_at_least(k8, n8, rate8)
    w = lambda q: ", ".join(f"{p} {n}" for p, n in pools[q].items() if n)

    md = ["# How safe are the margins of the predictions?\n",
          "Reproduces the resampling and the odds quoted in FOLLOWUP.md, section 7. Reads only published files; no test image "
          "is scored. The pilot's numbers come from held-out halves (thresholds fitted on 5 calibration images).\n",
          "## P4, P5 and P7: resampling the calibration images\n",
          f"{N_BOOT} resamples (seed {SEED}): each part's calibration images drawn again with replacement. The estimate is the "
          "pilot's rate per part, weighted by the size of the prediction's pool on the test images:\n",
          f"* P4 pool, LightGlue on DISK's accepted poses beyond 4 x tau: {w('P4')} ({sum(pools['P4'].values())})",
          f"* P5 pool, SIFT + RANSAC's and LightGlue on SIFT's correct poses: {w('P5')} ({sum(pools['P5'].values())})",
          f"* P7 pool, LightGlue on DISK's pairs: {w('P7')} ({sum(pools['P7'].values())})\n",
          R.GS.md_table(tab),
          f"P7 with both halves together: held in {int(round(both7 * N_BOOT))} of {N_BOOT}.\n",
          "This shows how much the estimate rests on which calibration images were drawn. It does not cover the difference "
          "between calibration and test images, nor thresholds fitted on all 10 images instead of 5.\n",
          "## P6 and P8: odds from the rate seen so far\n",
          "Too few calibration poses to resample, so a binomial with the rate seen so far:\n",
          f"* **P6, second half** (at least {k6} of {n6} let through after A): at the thresholds the test run uses, B alone "
          f"rejected {int((~sh.acc_B).sum())} of the {len(sh)} shifted PCB poses on the calibration images and A then B let "
          f"{through} of them through (rate {rate6:.2f}, in-sample). Chance of at least {k6} of {n6}: **{100 * odds6:.0f}%**.",
          f"* **P8** (at least {k8} of the screw's {n8} correct poses spoiled by A): contour matching's own pose, the edge optimum "
          f"the polish ends at, is 1-3 x tau off on {off} of the screw's {len(cs)} test pairs (rate {rate8:.2f}). Chance of at "
          f"least {k8} of {n8}: **{100 * odds8:.0f}%**.\n",
          f"The first half of P6 (B alone rejects at least 4 of 5) rests on {int((~sh.acc_B).sum())} of {len(sh)} rejected, "
          f"with edge scores of {sh.check_pub.min():.2f}-{sh.check_pub.max():.2f} against a threshold of "
          f"{thr_b['pcb']['threshold']:.3f}; with no miss seen, a rate cannot be estimated from these poses.\n"]
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "REPORT.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    tab.to_csv(os.path.join(a.out, "resampling.csv"), index=False)
    print("\n".join(md))
    print("wrote", os.path.join(a.out, "REPORT.md"))


if __name__ == "__main__":
    main()
