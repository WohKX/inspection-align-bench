# Pilot on the calibration images

inspalign 0.11.3. Calibration images only; no test image was used. B's numbers come from a split by image: the threshold is fitted on half of each part's calibration images and judged on the other half, then the halves swap. The pools here are smaller than the test set's, so a prediction stated as a count (P1, P2, P6, P8) is judged as the same share of the pool the plan names: P1's 80 of 101 near misses is 79%.

## Estimates next to the predictions

| prediction | predicted | measured | result |
|---|---|---|---|
| P1 | >= 80 of 101 near misses repaired (79%) | 35 of 36 (97%) | held |
| P2 | <= 2 of 152 poses beyond 10 tau repaired (1%) (sanity check) | 0 of 37 (0%) | held |
| P3 | <= 2% of correct poses spoiled (without the screw) | 0 of 127 (0.0%) | held |
| P4 | >= 80% of DISK's poses beyond 4 tau rejected | 51 of 58 (88%) | held |
| P5 | >= 90% of SIFT and LightGlue-SIFT correct poses kept | 96 of 100 (96%) | held |
| P6 | PCB's shifted DISK poses: B alone rejects >= 4 of 5 (80%); of those, A then B lets >= 1 of 5 (20%) through | B alone rejected 4 of 4 (100%); let through after A 3 of 4 (75%) | held |
| P7 | DISK silent wrong < 15% and correct >= 24% | silent wrong 5%, correct 37% | held |
| P8 | >= 3 of 14 screw correct poses spoiled by A (21%) | 3 of 3 (100%) | held |

## The same, with the thresholds the test run will use

Fitted on all calibration images and judged on the same images, so in-sample and optimistic. The held-out estimates above use thresholds fitted on 5 images, which can sit far lower (next section).

| prediction | predicted | measured | result |
|---|---|---|---|
| P1 | >= 80 of 101 near misses repaired (79%) | 35 of 36 (97%) | held |
| P2 | <= 2 of 152 poses beyond 10 tau repaired (1%) (sanity check) | 0 of 37 (0%) | held |
| P3 | <= 2% of correct poses spoiled (without the screw) | 0 of 127 (0.0%) | held |
| P4 | >= 80% of DISK's poses beyond 4 tau rejected | 54 of 58 (93%) | held |
| P5 | >= 90% of SIFT and LightGlue-SIFT correct poses kept | 96 of 100 (96%) | held |
| P6 | PCB's shifted DISK poses: B alone rejects >= 4 of 5 (80%); of those, A then B lets >= 1 of 5 (20%) through | B alone rejected 4 of 4 (100%); let through after A 1 of 4 (25%) | held |
| P7 | DISK silent wrong < 15% and correct >= 24% | silent wrong 4%, correct 35% | held |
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

| part | arm | threshold | calibration_poses | right | wrong | lowest_right | highest_wrong | wrong_passed_below_every_right |
|---|---|---|---|---|---|---|---|---|
| chewing_gum | B on the original poses | accept none | 27 | 1 | 26 | 0.297 | 0.384 | 0 |
| chewing_gum | B after A | 0.815 | 27 | 8 | 19 | 0.815 | 0.362 | 0 |
| fryum | B on the original poses | 0.128 | 75 | 42 | 33 | 0.060 | 0.165 | 0 |
| fryum | B after A | 0.063 | 75 | 72 | 3 | 0.187 | 0.190 | 2 |
| metal_nut | B on the original poses | 0.157 | 69 | 9 | 60 | 0.122 | 0.150 | 0 |
| metal_nut | B after A | 0.192 | 69 | 23 | 46 | 0.137 | 0.189 | 0 |
| pcb | B on the original poses | 0.213 | 118 | 75 | 43 | 0.158 | 0.263 | 0 |
| pcb | B after A | 0.077 | 118 | 109 | 9 | 0.222 | 0.213 | 5 |
| screw | B on the original poses | accept none | 45 | 3 | 42 | 0.337 | 0.434 | 0 |
| screw | B after A | accept none | 45 | 0 | 45 | - | 0.484 | 0 |

The rule takes the lowest threshold with at most 5% wrong among the accepted poses, so where few wrong poses are left it can sit below every right pose and let the wrong ones between pass (last column). The budget is per part, pooled over the four matchers: one matcher's share of wrong among its accepted poses can be higher (see the outcome table's last column).

## Thresholds fitted on each half (the held-out estimates use these)

| part | fitted_on | judged_on | arm | threshold | right | wrong |
|---|---|---|---|---|---|---|
| chewing_gum | half 0 | half 1 | B on the original poses | accept none | 0 | 10 |
| chewing_gum | half 0 | half 1 | B after A | 0.8425 | 4 | 6 |
| chewing_gum | half 1 | half 0 | B on the original poses | 0.2968 | 1 | 16 |
| chewing_gum | half 1 | half 0 | B after A | 0.8153 | 4 | 13 |
| fryum | half 0 | half 1 | B on the original poses | 0.1814 | 16 | 19 |
| fryum | half 0 | half 1 | B after A | 0.0662 | 33 | 2 |
| fryum | half 1 | half 0 | B on the original poses | 0.1282 | 26 | 14 |
| fryum | half 1 | half 0 | B after A | 0.1865 | 39 | 1 |
| metal_nut | half 0 | half 1 | B on the original poses | 0.1591 | 7 | 29 |
| metal_nut | half 0 | half 1 | B after A | 0.1921 | 15 | 21 |
| metal_nut | half 1 | half 0 | B on the original poses | 0.1485 | 2 | 31 |
| metal_nut | half 1 | half 0 | B after A | 0.1608 | 8 | 25 |
| pcb | half 0 | half 1 | B on the original poses | 0.2353 | 34 | 24 |
| pcb | half 0 | half 1 | B after A | 0.1602 | 51 | 7 |
| pcb | half 1 | half 0 | B on the original poses | 0.1705 | 41 | 19 |
| pcb | half 1 | half 0 | B after A | 0.0043 | 58 | 2 |
| screw | half 0 | half 1 | B on the original poses | accept none | 1 | 20 |
| screw | half 0 | half 1 | B after A | accept none | 0 | 21 |
| screw | half 1 | half 0 | B on the original poses | accept none | 2 | 22 |
| screw | half 1 | half 0 | B after A | accept none | 0 | 24 |

## Outcomes on the held-out halves, all parts

Outcomes are % of all pairs; the last column is % wrong among the poses accepted.

| method | arm | pairs | correct | silent_wrong | lost | declined | wrong_among_accepted |
|---|---|---|---|---|---|---|---|
| Contour matching | as published | 150 | 22.0 | 0.0 | 56.0 | 22.0 | 0.0 |
| Contour matching | A: refine | 150 | 22.0 | 0.0 | 54.7 | 23.3 | 0.0 |
| Contour matching | B: check | 150 | 12.0 | 0.0 | 66.0 | 22.0 | 0.0 |
| Contour matching | A then B | 150 | 20.0 | 0.0 | 56.7 | 23.3 | 0.0 |
| Contour matching | B then A | 150 | 12.0 | 0.0 | 66.0 | 22.0 | 0.0 |
| LightGlue on DISK | as published | 150 | 6.0 | 74.7 | 0.0 | 19.3 | 92.6 |
| LightGlue on DISK | A: refine | 150 | 37.3 | 43.3 | 2.7 | 16.7 | 53.7 |
| LightGlue on DISK | B: check | 150 | 4.7 | 2.7 | 1.3 | 91.3 | 36.4 |
| LightGlue on DISK | A then B | 150 | 36.7 | 5.3 | 3.3 | 54.7 | 12.7 |
| LightGlue on DISK | B then A | 150 | 6.7 | 0.7 | 1.3 | 91.3 | 9.1 |
| LightGlue on SIFT | as published | 150 | 37.3 | 35.3 | 2.0 | 25.3 | 48.6 |
| LightGlue on SIFT | A: refine | 150 | 54.0 | 18.7 | 10.0 | 17.3 | 25.7 |
| LightGlue on SIFT | B: check | 150 | 26.7 | 2.0 | 12.7 | 58.7 | 7.0 |
| LightGlue on SIFT | A then B | 150 | 49.3 | 3.3 | 14.7 | 32.7 | 6.3 |
| LightGlue on SIFT | B then A | 150 | 28.7 | 0.0 | 12.7 | 58.7 | 0.0 |
| Phase correlation | as published | 150 | 14.0 | 12.7 | 14.7 | 58.7 | 47.5 |
| Phase correlation | A: refine | 150 | 19.3 | 7.3 | 32.0 | 41.3 | 27.5 |
| Phase correlation | B: check | 150 | 10.7 | 1.3 | 18.0 | 70.0 | 11.1 |
| Phase correlation | A then B | 150 | 19.3 | 1.3 | 32.0 | 47.3 | 6.5 |
| Phase correlation | B then A | 150 | 11.3 | 0.7 | 18.0 | 70.0 | 5.6 |
| SIFT + RANSAC | as published | 150 | 29.3 | 15.3 | 6.7 | 48.7 | 34.3 |
| SIFT + RANSAC | A: refine | 150 | 30.7 | 14.0 | 13.3 | 42.0 | 31.3 |
| SIFT + RANSAC | B: check | 150 | 27.3 | 0.7 | 8.7 | 63.3 | 2.4 |
| SIFT + RANSAC | A then B | 150 | 30.7 | 0.7 | 13.3 | 55.3 | 2.1 |
| SIFT + RANSAC | B then A | 150 | 28.0 | 0.0 | 8.7 | 63.3 | 0.0 |

Median time per pose: building the edge model 31 ms (once per pair; the golden's side could be built in advance), refinement 8 ms, check 0.06 ms. Scored before 0.11.3, without a fixed OpenCV thread count, so these are not one-thread times.

![](pilot_check_scores.png)
