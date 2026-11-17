# How wrong are the accepted wrong poses?

An analysis after the protocol freeze (PROTOCOL.md, section 12), from the published result files only; inspalign 0.10.0. Method in focus: LightGlue on DISK. Rebuild: `python analysis/error_anatomy.py`. Numbers are rounded half up.

## 1. The headline under stress tests

LightGlue on DISK accepted a wrong pose on 66% of 600 pairs (95% interval 62-69%, resampling the 200 test images within each part). With one golden only: 65%, 72%, 62%. With the degrees-of-freedom correction of tau (sensitivity only; tau stays as frozen): 61%. At 2 x tau: 49% (45-53); at 4 x tau: 34% (30-37).

| test | silent wrong % | 95% low | 95% high |
|---|---|---|---|
| as published (tau) | 66 | 62 | 69 |
| golden 1 only | 65 |  |  |
| golden 2 only | 72 |  |  |
| golden 3 only | 62 |  |  |
| tau corrected for degrees of freedom (sensitivity) | 61 | 58 | 65 |
| tau x 2 | 49 | 45 | 53 |
| tau x 4 | 34 | 30 | 37 |

Per part (95% interval over test images):

| part | silent_wrong | lo | hi |
|---|---|---|---|
| PCB | 78 | 69 | 87 |
| Metal nut | 92 | 86 | 97 |
| Screw | 55 | 45 | 65 |
| Chewing gum | 35 | 28 | 42 |
| Fryum | 69 | 61 | 78 |

Every method, wrong poses accepted (%) at 1, 2 and 4 x tau:

| method | tau x 1 | tau x 2 | tau x 4 | lo_x1 | hi_x1 |
|---|---|---|---|---|---|
| Phase correlation | 12 | 6 | 6 | 10 | 15 |
| SIFT + RANSAC | 11 | 8 | 5 | 8 | 13 |
| LightGlue on DISK | 66 | 49 | 34 | 62 | 69 |
| LightGlue on SIFT | 32 | 18 | 9 | 28 | 35 |
| Contour matching | 0 | 0 | 0 | 0 | 1 |

![](a1_headline_stress.png)

![](a2_tolerance_sweep.png)

## 2. The method's error, not the annotation's

Of the 395 wrong poses LightGlue on DISK accepted, another method found the right pose on the same pair for 327, and another method was correct (right and accepted) for 224. Of its 101 near misses (1-2 x tau), 97 had another method within tau (median 0.41 x tau). The annotation floor of those pairs is typical (median 0.30 x tau, all pairs 0.30). Pairs no arm solved: see the last column; on the screw, almost none was solved by anything at its tolerance.

| part | wrong | another_found_right | another_correct | pairs_nobody_solved | pairs |
|---|---|---|---|---|---|
| PCB | 94 | 94 | 94 | 0 | 120 |
| Metal nut | 110 | 97 | 28 | 7 | 120 |
| Screw | 66 | 11 | 7 | 98 | 120 |
| Chewing gum | 42 | 42 | 42 | 0 | 120 |
| Fryum | 83 | 83 | 53 | 0 | 120 |

![](a7_solvable.png)

## 3. How far off

395 wrong poses accepted; error at the landmarks: median 85 px, largest 1278 px. More than 4 x tau: 202; more than 10 x tau: 152.

| band | n | share |
|---|---|---|
| 1-2 tau | 101 | 25.6 |
| 2-4 tau | 92 | 23.3 |
| 4-10 tau | 50 | 12.7 |
| 10-20 tau | 76 | 19.2 |
| over 20 tau | 76 | 19.2 |

| part | wrong | median_tau | max_tau | median_px |
|---|---|---|---|---|
| PCB | 94 | 1.9 | 123.4 | 14.0 |
| Metal nut | 110 | 10.7 | 19.4 | 110.2 |
| Screw | 66 | 95.2 | 209.5 | 580.8 |
| Chewing gum | 42 | 19.6 | 60.2 | 405.1 |
| Fryum | 83 | 2.1 | 3.8 | 77.3 |

![](a3_how_far.png)

## 4. The tolerance relative to the part

Radius: rms distance of the landmarks from their centre, estimated from the errors of turned poses (turn part / |s e^(i theta) - 1|) and checked against the published landmarks where they exist.

| part | tau_px | radius_px | radius_from_landmarks_px | tau_pct_of_radius | turn_deg_that_alone_moves_points_by_tau |
|---|---|---|---|---|---|
| PCB | 7.20 | 484.11 | 484.61 | 1.49 | 0.85 |
| Metal nut | 10.30 | 269.46 |  | 3.82 | 2.19 |
| Screw | 6.10 | 427.59 |  | 1.43 | 0.82 |
| Chewing gum | 20.70 | 413.12 | 412.80 | 5.01 | 2.87 |
| Fryum | 36.60 | 207.94 | 206.43 | 17.60 | 10.08 |

![](a5_tolerance_vs_size.png)

## 5. The anatomy of the wrong poses

Near miss: 1-2 x tau. Beyond that, the error at the landmarks is split into the shift of the part's centre and the turn (with scale) about it, each compared with tau: turned (only the turn exceeds tau), shifted (only the shift), turned and shifted (both), spread (neither alone; did not occur).

LightGlue on DISK: near miss 101, turned 107, shifted 38, turned and shifted 149. The turn part includes scale; scale alone is larger than the turn in 18 of 256 turned poses.

| part | method | near miss | turned | shifted | turned and shifted | spread |
|---|---|---|---|---|---|---|
| PCB | Phase correlation | 33 | 0 | 0 | 3 | 0 |
| Metal nut | Phase correlation | 4 | 29 | 0 | 1 | 0 |
| Screw | Phase correlation | 0 | 0 | 0 | 0 | 0 |
| Chewing gum | Phase correlation | 0 | 0 | 1 | 3 | 0 |
| Fryum | Phase correlation | 0 | 0 | 0 | 0 | 0 |
| all | Phase correlation | 37 | 29 | 1 | 7 | 0 |
| PCB | SIFT + RANSAC | 0 | 0 | 0 | 0 | 0 |
| Metal nut | SIFT + RANSAC | 0 | 0 | 0 | 1 | 0 |
| Screw | SIFT + RANSAC | 15 | 0 | 4 | 21 | 0 |
| Chewing gum | SIFT + RANSAC | 0 | 0 | 3 | 4 | 0 |
| Fryum | SIFT + RANSAC | 0 | 2 | 0 | 13 | 0 |
| all | SIFT + RANSAC | 15 | 2 | 7 | 39 | 0 |
| PCB | LightGlue on DISK | 49 | 6 | 5 | 34 | 0 |
| Metal nut | LightGlue on DISK | 10 | 92 | 0 | 8 | 0 |
| Screw | LightGlue on DISK | 5 | 0 | 6 | 55 | 0 |
| Chewing gum | LightGlue on DISK | 1 | 0 | 21 | 20 | 0 |
| Fryum | LightGlue on DISK | 36 | 9 | 6 | 32 | 0 |
| all | LightGlue on DISK | 101 | 107 | 38 | 149 | 0 |
| PCB | LightGlue on SIFT | 16 | 0 | 0 | 3 | 0 |
| Metal nut | LightGlue on SIFT | 18 | 18 | 0 | 27 | 0 |
| Screw | LightGlue on SIFT | 20 | 0 | 9 | 19 | 0 |
| Chewing gum | LightGlue on SIFT | 1 | 0 | 10 | 8 | 0 |
| Fryum | LightGlue on SIFT | 25 | 6 | 0 | 10 | 0 |
| all | LightGlue on SIFT | 80 | 24 | 19 | 67 | 0 |
| PCB | Contour matching | 0 | 0 | 0 | 0 | 0 |
| Metal nut | Contour matching | 0 | 0 | 0 | 0 | 0 |
| Screw | Contour matching | 2 | 0 | 0 | 0 | 0 |
| Chewing gum | Contour matching | 0 | 0 | 0 | 0 | 0 |
| Fryum | Contour matching | 0 | 0 | 0 | 0 | 0 |
| all | Contour matching | 2 | 0 | 0 | 0 | 0 |

Signatures (medians):

| part | kind | n | median_tau | centre_shift_tau | turn_tau | turn_deg | scale_pct |
|---|---|---|---|---|---|---|---|
| PCB | near miss | 49 | 1.6 | 1.1 | 1.0 | 0.5 | 0.8 |
| PCB | turned | 6 | 2.2 | 0.6 | 2.2 | 1.6 | 0.8 |
| PCB | shifted | 5 | 15.9 | 15.9 | 0.6 | 0.3 | 0.4 |
| PCB | turned and shifted | 34 | 5.3 | 2.9 | 2.4 | 1.7 | 1.3 |
| Metal nut | near miss | 10 | 1.4 | 0.4 | 1.4 | 3.0 | 1.1 |
| Metal nut | turned | 92 | 11.0 | 0.4 | 12.2 | 26.6 | 1.9 |
| Metal nut | turned and shifted | 8 | 11.5 | 1.2 | 12.6 | 28.5 | 4.7 |
| Screw | near miss | 5 | 1.7 | 1.6 | 0.6 | 0.1 | 0.4 |
| Screw | shifted | 6 | 3.2 | 3.2 | 0.6 | 0.3 | 0.4 |
| Screw | turned and shifted | 55 | 118.6 | 44.5 | 103.8 | 91.9 | 0.7 |
| Chewing gum | near miss | 1 | 1.4 | 1.1 | 1.2 | 1.6 | 5.4 |
| Chewing gum | shifted | 21 | 19.3 | 19.3 | 0.5 | 1.1 | 0.5 |
| Chewing gum | turned and shifted | 20 | 21.0 | 21.0 | 1.4 | 4.1 | 0.9 |
| Fryum | near miss | 36 | 1.4 | 1.1 | 1.0 | 10.4 | 1.4 |
| Fryum | turned | 9 | 2.4 | 0.5 | 2.5 | 24.9 | 2.5 |
| Fryum | shifted | 6 | 2.7 | 2.6 | 0.7 | 7.3 | 2.2 |
| Fryum | turned and shifted | 32 | 2.5 | 2.0 | 1.9 | 19.4 | 2.9 |

![](a4_anatomy_by_part.png)

Why not a fixed angle (for example 20 degrees): the turn that alone breaks tolerance ranges from under 1 degree to 10 degrees (section 4), and the count of 'turned' poses depends on the cut:

| cut_deg | turned | not_turned |
|---|---|---|
| 5 | 204 | 90 |
| 10 | 179 | 115 |
| 20 | 139 | 155 |
| 30 | 84 | 210 |
| 45 | 40 | 254 |

| 20-degree rule | near miss | turned | shifted | turned and shifted | spread |
|---|---|---|---|---|---|
| near miss | 101 | 0 | 0 | 0 | 0 |
| turned <= 20 deg | 0 | 35 | 38 | 82 | 0 |
| turned > 20 deg | 0 | 72 | 0 | 67 | 0 |

## 6. Can the method's own score see each kind?

AUROC of the method's score, correct accepted poses against the accepted poses of one kind, within a part (at least 3 of each). Below 0.5 the wrong poses score higher than the correct ones.

| method | part | kind | correct_poses | poses_of_kind | median_score_correct | median_score_kind | auroc |
|---|---|---|---|---|---|---|---|
| LightGlue on DISK | PCB | near miss | 26 | 49 | 101.50 | 135.00 | 0.31 |
| LightGlue on DISK | PCB | turned | 26 | 6 | 101.50 | 99.00 | 0.43 |
| LightGlue on DISK | PCB | shifted | 26 | 5 | 101.50 | 133.00 | 0.24 |
| LightGlue on DISK | PCB | turned and shifted | 26 | 34 | 101.50 | 140.50 | 0.28 |
| LightGlue on DISK | Metal nut | near miss | 10 | 10 | 55.00 | 52.50 | 0.66 |
| LightGlue on DISK | Metal nut | turned | 10 | 92 | 55.00 | 36.50 | 0.86 |
| LightGlue on DISK | Metal nut | turned and shifted | 10 | 8 | 55.00 | 33.50 | 0.96 |
| LightGlue on DISK | Fryum | near miss | 37 | 36 | 101.00 | 253.00 | 0.28 |
| LightGlue on DISK | Fryum | turned | 37 | 9 | 101.00 | 329.00 | 0.28 |
| LightGlue on DISK | Fryum | shifted | 37 | 6 | 101.00 | 177.00 | 0.38 |
| LightGlue on DISK | Fryum | turned and shifted | 37 | 32 | 101.00 | 110.50 | 0.50 |
| LightGlue on SIFT | PCB | near miss | 101 | 16 | 299.00 | 300.50 | 0.49 |
| LightGlue on SIFT | PCB | turned and shifted | 101 | 3 | 299.00 | 212.00 | 0.76 |
| LightGlue on SIFT | Metal nut | near miss | 35 | 18 | 42.00 | 30.50 | 0.63 |
| LightGlue on SIFT | Metal nut | turned | 35 | 18 | 42.00 | 10.50 | 0.89 |
| LightGlue on SIFT | Metal nut | turned and shifted | 35 | 27 | 42.00 | 9.00 | 0.88 |
| LightGlue on SIFT | Screw | near miss | 8 | 20 | 103.00 | 39.00 | 0.58 |
| LightGlue on SIFT | Screw | shifted | 8 | 9 | 103.00 | 156.00 | 0.35 |
| LightGlue on SIFT | Screw | turned and shifted | 8 | 19 | 103.00 | 12.00 | 0.82 |
| LightGlue on SIFT | Fryum | near miss | 72 | 25 | 35.50 | 36.00 | 0.55 |
| LightGlue on SIFT | Fryum | turned | 72 | 6 | 35.50 | 20.50 | 0.74 |
| LightGlue on SIFT | Fryum | turned and shifted | 72 | 10 | 35.50 | 9.00 | 0.92 |
| SIFT + RANSAC | Screw | near miss | 6 | 15 | 11.00 | 11.00 | 0.56 |
| SIFT + RANSAC | Screw | shifted | 6 | 4 | 11.00 | 8.50 | 0.75 |
| SIFT + RANSAC | Screw | turned and shifted | 6 | 21 | 11.00 | 7.00 | 0.80 |
| SIFT + RANSAC | Fryum | turned and shifted | 56 | 13 | 7.00 | 6.00 | 0.65 |

![](a6_score_by_kind.png)

## 7. Preview: one golden chosen on the calibration images

The golden with the fewest wrong accepted poses on the 10 calibration images of the part, used on the test images. Not part of any reported result; kept for later work.

| method | part | picked_on_calibration | silent_wrong_all_goldens | silent_wrong_picked | best_golden | worst_golden |
|---|---|---|---|---|---|---|
| Phase correlation | PCB | 0001 | 30 | 28 | 28 | 33 |
| Phase correlation | Metal nut | 002 | 28 | 20 | 20 | 35 |
| Phase correlation | Screw | 000 | 0 | 0 | 0 | 0 |
| Phase correlation | Chewing gum | 001 | 3 | 8 | 0 | 8 |
| Phase correlation | Fryum | 001 | 0 | 0 | 0 | 0 |
| SIFT + RANSAC | PCB | 0000 | 0 | 0 | 0 | 0 |
| SIFT + RANSAC | Metal nut | 000 | 1 | 0 | 0 | 3 |
| SIFT + RANSAC | Screw | 000 | 33 | 38 | 23 | 40 |
| SIFT + RANSAC | Chewing gum | 001 | 6 | 10 | 3 | 10 |
| SIFT + RANSAC | Fryum | 001 | 13 | 15 | 8 | 15 |
| LightGlue on DISK | PCB | 0001 | 78 | 73 | 73 | 85 |
| LightGlue on DISK | Metal nut | 000 | 92 | 93 | 90 | 93 |
| LightGlue on DISK | Screw | 002 | 55 | 25 | 25 | 73 |
| LightGlue on DISK | Chewing gum | 001 | 35 | 45 | 23 | 45 |
| LightGlue on DISK | Fryum | 001 | 69 | 78 | 63 | 78 |
| LightGlue on SIFT | PCB | 0000 | 16 | 10 | 8 | 30 |
| LightGlue on SIFT | Metal nut | 001 | 53 | 50 | 50 | 55 |
| LightGlue on SIFT | Screw | 000 | 40 | 30 | 30 | 48 |
| LightGlue on SIFT | Chewing gum | 001 | 16 | 15 | 13 | 20 |
| LightGlue on SIFT | Fryum | 000 | 34 | 33 | 33 | 35 |
| Contour matching | PCB | 0000 | 0 | 0 | 0 | 0 |
| Contour matching | Metal nut | 000 | 0 | 0 | 0 | 0 |
| Contour matching | Screw | 000 | 2 | 5 | 0 | 5 |
| Contour matching | Chewing gum | 000 | 0 | 0 | 0 | 0 |
| Contour matching | Fryum | 002 | 0 | 0 | 0 | 0 |

## 8. Causes, from looking at the pictures

Not filled in yet: `analysis/overlay_check.csv` lists 84 pictures (the `overlay` column, inside each part's run folder; overlays are not published). Write one of repeated_feature, background, end_for_end, partial, near, unclear, other into `cause` for each, then re-run. Only causes counted here are claimed anywhere.
