# Pilot on the calibration images

inspalign 0.11.2. Calibration images only; no test image was used. B's numbers come from a split by image: the threshold is fitted on half of each part's calibration images and judged on the other half, then the halves swap. The pools here are smaller than the test set's, so a prediction stated as a count (P1, P2, P6, P8) is judged as the same share of the pool the plan names: P1's 80 of 101 near misses is 79%.

## Estimates next to the predictions

| prediction | predicted | measured | result |
|---|---|---|---|
| P1 | >= 80 of 101 near misses repaired (79%) | 35 of 36 (97%) | held |
| P2 | <= 2 of 152 poses beyond 10 tau repaired (1%) (sanity check) | 0 of 37 (0%) | held |
| P3 | <= 2% of correct poses spoiled (without the screw) | 0 of 127 (0.0%) | held |
| P4 | >= 80% of DISK's poses beyond 4 tau rejected | 51 of 58 (88%) | held |
| P5 | >= 90% of SIFT and LightGlue-SIFT correct poses kept | 96 of 100 (96%) | held |
| P6 | PCB's shifted DISK poses: B alone rejects >= 4 of 5 (80%), A then B rejects <= 2 of 5 (40%) | B alone 4 of 4 (100%), A then B 1 of 4 (25%) | held |
| P7 | DISK silent wrong < 15% and correct >= 24% | silent wrong 5%, correct 37% | held |
| P8 | >= 3 of 14 screw correct poses spoiled by A (21%) | 3 of 3 (100%) | held |

## Does the check separate right from wrong? (AUROC, all calibration poses the method accepted)

| part | poses | right | wrong | auroc |
|---|---|---|---|---|
| chewing_gum | original poses | 1 | 26 |  |
| chewing_gum | refined poses | 8 | 19 | 1.00 |
| fryum | original poses | 42 | 33 | 0.99 |
| fryum | refined poses | 72 | 3 | 1.00 |
| metal_nut | original poses | 9 | 60 | 0.98 |
| metal_nut | refined poses | 23 | 46 | 0.95 |
| pcb | original poses | 75 | 43 | 0.97 |
| pcb | refined poses | 109 | 9 | 1.00 |
| screw | original poses | 3 | 42 | 0.77 |
| screw | refined poses | 0 | 45 |  |

## Thresholds fitted on all calibration images (these are the ones the test run will use)

| part | arm | threshold | calibration_poses | right | wrong |
|---|---|---|---|---|---|
| chewing_gum | B on the original poses | accept none | 27 | 1 | 26 |
| chewing_gum | B after A | 0.815 | 27 | 8 | 19 |
| fryum | B on the original poses | 0.128 | 75 | 42 | 33 |
| fryum | B after A | 0.063 | 75 | 72 | 3 |
| metal_nut | B on the original poses | 0.157 | 69 | 9 | 60 |
| metal_nut | B after A | 0.192 | 69 | 23 | 46 |
| pcb | B on the original poses | 0.213 | 118 | 75 | 43 |
| pcb | B after A | 0.077 | 118 | 109 | 9 |
| screw | B on the original poses | accept none | 45 | 3 | 42 |
| screw | B after A | accept none | 45 | 0 | 45 |

## Outcomes on the held-out halves, all parts

| method | arm | pairs | correct | silent_wrong | lost | declined |
|---|---|---|---|---|---|---|
| Contour matching | as published | 150 | 22.0 | 0.0 | 56.0 | 22.0 |
| Contour matching | A: refine | 150 | 22.0 | 0.0 | 54.7 | 23.3 |
| Contour matching | B: check | 150 | 12.0 | 0.0 | 66.0 | 22.0 |
| Contour matching | A then B | 150 | 20.0 | 0.0 | 56.7 | 23.3 |
| LightGlue on DISK | as published | 150 | 6.0 | 74.7 | 0.0 | 19.3 |
| LightGlue on DISK | A: refine | 150 | 37.3 | 43.3 | 2.7 | 16.7 |
| LightGlue on DISK | B: check | 150 | 4.7 | 2.7 | 1.3 | 91.3 |
| LightGlue on DISK | A then B | 150 | 36.7 | 5.3 | 3.3 | 54.7 |
| LightGlue on SIFT | as published | 150 | 37.3 | 35.3 | 2.0 | 25.3 |
| LightGlue on SIFT | A: refine | 150 | 54.0 | 18.7 | 10.0 | 17.3 |
| LightGlue on SIFT | B: check | 150 | 26.7 | 2.0 | 12.7 | 58.7 |
| LightGlue on SIFT | A then B | 150 | 49.3 | 3.3 | 14.7 | 32.7 |
| Phase correlation | as published | 150 | 14.0 | 12.7 | 14.7 | 58.7 |
| Phase correlation | A: refine | 150 | 19.3 | 7.3 | 32.0 | 41.3 |
| Phase correlation | B: check | 150 | 10.7 | 1.3 | 18.0 | 70.0 |
| Phase correlation | A then B | 150 | 19.3 | 1.3 | 32.0 | 47.3 |
| SIFT + RANSAC | as published | 150 | 29.3 | 15.3 | 6.7 | 48.7 |
| SIFT + RANSAC | A: refine | 150 | 30.7 | 14.0 | 13.3 | 42.0 |
| SIFT + RANSAC | B: check | 150 | 27.3 | 0.7 | 8.7 | 63.3 |
| SIFT + RANSAC | A then B | 150 | 30.7 | 0.7 | 13.3 | 55.3 |

Median time per pose: refinement 8 ms, check 0.1 ms.

![](pilot_check_scores.png)
