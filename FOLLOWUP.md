# Follow-up: can a refinement step and an independent check repair the accepted wrong poses?

Status: **pre-registered.** Written on 2026-11-05; the pilot on the calibration images ran on 2026-11-30 and P4-P8
were set from it (sections 7 and 10). The commit that sets this status comes before any test image is scored. Later changes go
into section 10 as dated notes, made before the run they affect.

It builds on the analysis in PROTOCOL.md, section 12 (`analysis/error_anatomy/REPORT.md`): of the 395 wrong poses LightGlue on
DISK accepted, 101 are near misses (1-2 x tau), 107 turned, 38 shifted and 149 turned and shifted. The method's own score
cannot see the near misses, and on the PCB it rates the shifted ones higher than its correct poses. Rotation search made
things worse (66% -> 75% silent wrong), because it trusts the same score. Hence two repairs that do not use the method's own
score: a refinement for poses that are close, and an independent check for poses that are not.

## 1. Question

On the poses already in the published result files, with no method re-run:

1. Does a local refinement turn near misses into correct poses, without spoiling correct ones?
2. Does an independent check, calibrated on held-out images, reject the turned and shifted wrong poses that the methods
   accepted, and how many correct poses does it cost?

## 2. Poses, data and rules

* Poses: the test -> golden matrices (`m00`-`m22`) in `results/<part>/results.csv` (test) and `results/<part>_calib/results.csv`
  (calibration), of the five methods without rotation search. The rotation-search arms are reported in an appendix only.
* Images, landmarks, tau, symmetry, outcomes and the bootstrap intervals exactly as in PROTOCOL.md, sections 2-4, 7 and 12.
* The calibration images (10 per part) are used only to set the check's thresholds (section 4).

## 3. Repair A: refinement (from the contour method)

* Starting from a method's pose, the contour method's own coarse-to-fine refinement is run (`inspalign/methods/contour.py`,
  steps 3 and 4: local search tracked down the image pyramid, then the sub-pixel least-squares fit of the golden's edge points
  to the test image's edges), with the part's configured contour settings and no exhaustive search.
* Reach, fixed in advance: tracking starts on the lowest pyramid level from which the +/-2 px windows of every level down to
  full resolution add up to 2 x tau (capped at the top level the contour method uses for that part). So A is built to repair
  near misses, not more. On a synthetic part (self-test), a nominal reach of 12 px corrected starting poses up to 20 px off
  and none 30 px off: the effective reach is about 2 x tau to 4 x tau.
* A only moves the pose. It does not change the method's accept or reject decision. A keeps the refined pose only when its
  edge score (B's score) is at least that of the starting pose; otherwise, and when A cannot run (too few edge points, or a
  collapsed pose: see section 4), the pose stays as it was, and the report counts it.

## 4. Repair B: an independent check

* Score: edge-direction agreement between the golden's edge model and the test image under the final pose (Steger, DAGM 2001;
  the mean cosine over the model points at full resolution, 0-1; `_score_exact` in contour.py). It does not use the method's
  own score. For contour matching it is its own score, so B is not independent there; that row is reported and marked.
* Threshold: one per part, because the check scores a pose, not a method. It is fitted on the calibration poses of the four
  matchers pooled (after A, when A is used): the lowest threshold with at most 5% wrong among the accepted poses (the rule of
  PROTOCOL.md, section 9). Contour matching's own poses are left out of the fit, because they were chosen by this score. If no
  threshold meets the rule, B rejects every pose on that part, and the report says so.
* Decision: accepted = the method accepts AND B passes.
* A pose B cannot score fails B, and is left out of the threshold fit: no pose, a golden whose edge model cannot be built, or
  a collapsed pose. Collapsed = the absolute determinant of the pose matrix (scaled to m22 = 1) is below 1e-9, so it maps the
  whole test image onto a point or a line and has no inverse to score with. SIFT + RANSAC returns such poses (2x2 part zero);
  in the published calibration runs: 18 of the 1,350 poses (metal nut 2, screw 8, chewing gum 1, fryum 7), all hundreds of
  pixels wrong. The next smallest determinant in any published run is 1.8e-5.

## 5. Arms

1. as published; 2. A only; 3. B only; 4. A then B.

## 6. What is reported

* Per method and part, and pooled: correct, silent wrong, right pose rejected, declined, with 95% intervals over test images.
* For each kind of published wrong pose (near miss, turned, shifted, turned and shifted): how many A made correct, how many B
  rejected, how many stayed silent wrong.
* The cost: published correct poses that A made wrong, and that B rejected.
* Time per pair of A and of B (median, one CPU, one job).
* Every result, whether or not a prediction holds.

## 7. Pilot and predictions

**Pilot.** Before P4-P8 are fixed, A and B are run on the calibration images only. B's pilot numbers come from a split by
image: the threshold is fitted on 5 calibration images and judged on the other 5, then the halves are swapped. The test images
are not used for the pilot. P4-P8 are then set, this file is committed, and only after that are the test images run.

Done on 2026-11-30 (inspalign 0.11.1 for the scoring; `repair/pilot/REPORT.md`). On the held-out halves, A then B moved
LightGlue on DISK from 75% silent wrong and 6% correct to 5% and 37%. A repaired 35 of 36 near misses and spoiled 3 of 130
correct poses, all three on the screw (0.92-0.98 x tau before, 1.03-1.20 after). On the PCB, B alone rejected all 4 shifted
DISK poses (edge score 0.00-0.01), but A moved them onto nearby edges (score 0.06-0.13) and A then B rejected only 1. On the
screw no threshold meets the rule, so B rejects every screw pose.

**Predictions.** Each is judged as written, on the test images. P1-P3 rest on the published results only: on 84 of the 86
VisA near misses the contour method's own pose is right and within 2 x tau of LightGlue on DISK's pose; no correct VisA pose
sits within reach of a wrong contour pose, while on the screw the edge optimum lies 1-3 x tau off on 34% of pairs. P4-P8 rest
on the pilot: its rates per part, weighted by the test set's mix of parts, less a margin. P4, P5 and P7 each held in at least
94% of 4,000 resamples of the calibration images (test images resampled within each part). P6 and P8 have small pools (5 and
14); at the rates seen so far (1 in 4 rejected after A; the screw's 34%) each holds with a chance of about 90%.

* **P1.** A turns at least 80 of LightGlue on DISK's 101 near misses into correct poses.
* **P2 (a sanity check, not a prediction).** A turns at most 2 of LightGlue on DISK's 152 wrong poses beyond 10 x tau into
  correct poses. Each is more than 9 x tau from any right pose and A reaches 2 x tau; more would mean the reach rule is broken.
* **P3.** A makes at most 2% of the published correct poses of the four matchers, pooled, without the screw (11 of 543)
  wrong. Pilot: 0 of 127.
* **P4.** A then B rejects at least 80% of the 202 poses beyond 4 x tau that LightGlue on DISK accepted. Pilot estimate 90%.
* **P5.** A then B keeps at least 90% of the 408 published correct poses of SIFT + RANSAC and LightGlue on SIFT, pooled.
  Pilot estimate 95%; the 14 on the screw are expected to be lost, because B rejects every screw pose.
* **P6.** Of the PCB's 5 shifted LightGlue on DISK poses, B alone rejects at least 4, and A then B rejects at most 2: A moves
  a shifted pose onto the nearby edges, and its edge score rises past the threshold.
* **P7.** With A then B, LightGlue on DISK's silent wrong over all 600 pairs falls from 66% to under 15%, and its correct rate
  at least doubles, from 12% to at least 24%. Pilot estimate 5% and 37%.
* **P8.** On the screw, A makes at least 3 of the 14 published correct poses of the four matchers wrong. Pilot: 3 of 3.

The block below is what `python -m inspalign.repair` reads to judge the predictions; it must match the text above. `of` is the
size of a count's pool on the test images: the report points out a pool of another size, and the pilot judges a count as the
same share of its own pool. The run on the test images is refused while any entry is marked `draft: true`, while the status at
the top says DRAFT, or while this file has changes that are not committed.

```yaml
P1: {min_repaired: 80, of: 101}                         # LightGlue on DISK's near misses (1-2 x tau)
P2: {max_repaired: 2, of: 152}                          # its accepted poses beyond 10 x tau (sanity check)
P3: {max_spoiled_share: 0.02}                           # of the four matchers' correct poses without the screw (543)
P4: {min_rejected_share: 0.80}                          # of LightGlue on DISK's accepted poses beyond 4 x tau (202)
P5: {min_kept_share: 0.90}                              # of SIFT + RANSAC and LightGlue on SIFT correct poses (408)
P6: {min_rejected_B: 4, max_rejected_AB: 2, of: 5}      # the PCB's shifted LightGlue on DISK poses
P7: {max_silent_share: 0.15, min_correct_share: 0.24}   # LightGlue on DISK, all 600 pairs, after A then B
P8: {min_spoiled: 3, of: 14}                            # the screw's correct poses of the four matchers
```

The block below is what `python -m inspalign.repair` reads to judge the predictions; it must match the text above. The run on
the test images is refused while any entry is marked `draft: true`, while the status at the top says DRAFT, or while this file
has changes that are not committed.

```yaml
P1: {min_repaired: 80}                                  # of LightGlue on DISK's 101 near misses
P2: {max_repaired: 2}                                   # of its 152 wrong poses beyond 10 x tau (sanity check)
P3: {max_spoiled_share: 0.02}                           # of the published correct poses of the four matchers
P4: {min_rejected_share: 0.80, draft: true}             # of LightGlue on DISK's accepted poses beyond 4 x tau
P5: {min_kept_share: 0.90, draft: true}                 # of SIFT + RANSAC and LightGlue on SIFT correct poses
P6: {min_rejected: 4, draft: true}                      # of the PCB's 5 shifted LightGlue on DISK poses
P7: {max_silent_share: 0.15, min_correct_share: 0.12, draft: true}   # LightGlue on DISK, pooled, after A then B
```

## 8. Not in scope

Re-running any matcher, new parameters for any method, new parts or images, and choosing goldens. The preview in
`analysis/error_anatomy/REPORT.md` (section 7) shows that 10 calibration images cannot pick a golden reliably.

## 9. Commands

Per part, on your own machine (the images are needed):

```
python -m inspalign.repair score --config configs/parts/pcb.yaml --data data/pcb_calib --run results/pcb_calib --out repair/pcb_calib --set calib
python -m inspalign.repair pilot repair/pcb_calib repair/metal_nut_calib repair/screw_calib repair/chewing_gum_calib repair/fryum_calib --out repair/pilot
```

Then set P4-P8, remove `draft: true`, change the status to "pre-registered", commit, and only then:

```
python -m inspalign.repair score --config configs/parts/pcb.yaml --data data/pcb --run results/pcb --out repair/pcb --set test
python -m inspalign.repair report --test repair/pcb repair/metal_nut repair/screw repair/chewing_gum repair/fryum --calib repair/pcb_calib repair/metal_nut_calib repair/screw_calib repair/chewing_gum_calib repair/fryum_calib --out repair/report
```

## 10. Changes before the run

* 2026-11-30 (0.11.1): collapsed poses (section 4). Scoring the calibration images stopped on metal nut, screw and fryum
  ("Singular matrix"): A and B invert the pose, and a collapsed one has no inverse. They now fail B and stay unchanged under
  A, as poses without a score already did. Found while scoring calibration images; no test image had been scored.
* 2026-11-30, after the pilot (0.11.2; scoring unchanged since 0.11.1). No test image had been scored.
  * P3 leaves out the screw, and the screw gets its own prediction, P8. All 3 correct poses A spoiled in the pilot were on the
    screw, where the edge optimum lies 1-3 x tau off (section 7); with the screw's 14 in its pool, P3 would test the screw
    rather than A.
  * P6 is restated. The draft (B rejects at least 4 of 5) did not say which arm, and the code judged A then B, which rejected
    1 of 4 in the pilot while B alone rejected 4 of 4. The new P6 predicts both. The threshold rule is unchanged: a rule that
    raises the threshold to the lowest right pose would reject all 4, but changes the rule of PROTOCOL.md, section 9.
  * P4, P5 and P7 set from the pilot (section 7). P7's correct rate rises from "no lower than 12%" to "at least 24%".
  * The pilot report judged P1's count (80) against the calibration pool (36) and printed FAILED for 35 of 36. Counts now
    carry the size of their test pool (`of`), and the pilot judges them as shares of it.
