# How safe are the margins of the predictions?

Reproduces the resampling and the odds quoted in FOLLOWUP.md, section 7. Reads only published files; no test image is scored. The pilot's numbers come from held-out halves (thresholds fitted on 5 calibration images).

## P4, P5 and P7: resampling the calibration images

4000 resamples (seed 0): each part's calibration images drawn again with replacement. The estimate is the pilot's rate per part, weighted by the size of the prediction's pool on the test images:

* P4 pool, LightGlue on DISK's accepted poses beyond 4 x tau: chewing_gum 37, metal_nut 89, pcb 23, screw 53 (202)
* P5 pool, SIFT + RANSAC's and LightGlue on SIFT's correct poses: fryum 128, metal_nut 45, pcb 221, screw 14 (408)
* P7 pool, LightGlue on DISK's pairs: chewing_gum 120, fryum 120, metal_nut 120, pcb 120, screw 120 (600)

| prediction | quantity | bound | estimate | p5 | p95 | held_in |
|---|---|---|---|---|---|---|
| P4 | rejected by A then B, of LightGlue on DISK's accepted poses beyond 4 x tau | >= 80% | 89.7% | 85.5% | 94.3% | 3998 of 4000 (99.95%) |
| P5 | kept, of SIFT + RANSAC's and LightGlue on SIFT's correct poses | >= 90% | 95.0% | 89.2% | 96.6% | 3758 of 4000 (93.95%) |
| P7 | LightGlue on DISK silent wrong, all pairs | < 15% | 5.3% | 2.7% | 8.7% | 4000 of 4000 (100.00%) |
| P7 | LightGlue on DISK correct, all pairs | >= 24% | 36.7% | 32.7% | 40.0% | 4000 of 4000 (100.00%) |

P7 with both halves together: held in 4000 of 4000.

This shows how much the estimate rests on which calibration images were drawn. It does not cover the difference between calibration and test images, nor thresholds fitted on all 10 images instead of 5.

## P6 and P8: odds from the rate seen so far

Too few calibration poses to resample, so a binomial with the rate seen so far:

* **P6, second half** (at least 1 of 5 let through after A): at the thresholds the test run uses, B alone rejected 4 of the 4 shifted PCB poses on the calibration images and A then B let 1 of them through (rate 0.25, in-sample). Chance of at least 1 of 5: **76%**.
* **P8** (at least 3 of the screw's 14 correct poses spoiled by A): contour matching's own pose, the edge optimum the polish ends at, is 1-3 x tau off on 41 of the screw's 120 test pairs (rate 0.34). Chance of at least 3 of 14: **91%**.

The first half of P6 (B alone rejects at least 4 of 5) rests on 4 of 4 rejected, with edge scores of 0.00-0.01 against a threshold of 0.213; with no miss seen, a rate cannot be estimated from these poses.
