# Follow-up: can a refinement step and an independent check repair the accepted wrong poses?

Status: **pre-registered.** Written on 2026-11-05; the pilot on the calibration images ran on 2026-11-30 and P4-P8
were set from it; revised on 2026-12-07 after a review (sections 7 and 10). The commit that sets this status comes before any
test image is scored. Later changes go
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
  and none 30 px off: the effective reach is about 2 x tau to 4 x tau, because the start level is a whole pyramid level and
  the sub-pixel fit after the tracking is not bounded. In the pilot, 21 accepted calibration poses of the four matchers that
  started 2.0-3.8 x tau off ended within tau. During the tracking the scale may move within 0.5-2, a sanity bound; the
  contour method's own +/-15% limits its search, not A.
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

1. as published; 2. A only; 3. B only; 4. A then B; 5. B then A (added on 2026-12-07, reported without a prediction): B
decides on the original pose, and A refines only the poses B passed, so a pose B rejects keeps its original error.

A is also run on contour matching's own poses, for completeness; there the tracking's scale bound (0.5-2) is wider than the
contour search's own +/-15%, and B is its own score (section 4).

## 6. What is reported

* Per method and part, and pooled: correct, silent wrong, right pose rejected, declined, with 95% intervals over test images;
  and per arm the share of wrong among the accepted poses (the rule's 5% applies to the four matchers pooled per part, so
  one matcher's share can be higher).
* For each kind of LightGlue on DISK's accepted wrong poses (near miss, turned, shifted, turned and shifted): how many A made
  right and B kept, A made right and B rejected, stayed wrong and B rejected, stayed wrong and passed (silent wrong). The
  four add up to the poses of that kind.
* The cost: published correct poses that A made wrong, and that B rejected.
* B's thresholds, with the lowest right and the highest wrong calibration score, and the wrong poses that pass because the
  threshold sits below every right pose.
* Time per pair of building the edge model, of A and of B (median, one CPU thread, one job).
* Every result, whether or not a prediction holds.

## 7. Pilot and predictions

**Pilot.** Before P4-P8 are fixed, A and B are run on the calibration images only. B's pilot numbers come from a split by
image: the threshold is fitted on 5 calibration images and judged on the other 5, then the halves are swapped. The test images
are not used for the pilot. P4-P8 are then set, this file is committed, and only after that are the test images run.

Done on 2026-11-30 (inspalign 0.11.1 for the scoring; `repair/pilot/REPORT.md`). On the held-out halves, A then B moved
LightGlue on DISK from 75% silent wrong and 6% correct to 5% and 37% of pairs; among the poses it accepted, 8 of 63 (13%)
were still wrong. B then A gave 0.7% and 6.7%: B rejects the near misses before A can repair them. A repaired 35 of 36 near
misses and spoiled 3 of 130 correct poses, all three on the screw (0.92-0.98 x tau before, 1.03-1.20 after).

On the PCB, B alone rejected all 4 shifted DISK poses (edge score 0.00-0.01). After A, two things work against B. A moved
three of them onto nearby edges (score 0.06-0.13). And A repaired so many near misses that the 5% rule lowers the PCB's
threshold from 0.213 (B alone) to 0.077 (after A), though every right pose after A scores 0.222 or more. In the pilot's split,
the threshold fitted on one half (58 right, 2 wrong) fell to 0.004, below almost every pose, and A then B rejected only 1 of
the 4. At the threshold the test run uses (0.077) A then B rejects 3 of the 4 and lets 1 through (in-sample). The same rule
puts fryum's threshold after A at its lowest wrong pose (0.063; 72 right, 3 wrong). On the screw no threshold meets the rule,
for two reasons: before A, wrong poses outscored all 3 right ones (highest wrong 0.434, highest right 0.400); after A, none of
its calibration poses was right. So B rejects every screw pose.

**Predictions.** Each is judged as written, on the test images. P1-P3 rest on the published results only: on 84 of the 86
VisA near misses the contour method's own pose is right and within 2 x tau of LightGlue on DISK's pose; no correct VisA pose
sits within reach of a wrong contour pose, while on the screw the edge optimum lies 1-3 x tau off on 34% of pairs. P4-P8 rest
on the pilot: its rates per part, weighted by the test set's mix of parts, less a margin. In 4,000 resamples of the
calibration images (test images resampled within each part), P4 held in 3,998, P5 in 3,758 (94%) and P7 in all 4,000
(`analysis/pilot_margins.py`). P6 and P8 have small pools (5 and 14). P8 holds with a chance of about 90% at the screw's
34%. P6's second half holds with a chance of about 75%, if A lets about 1 in 4 shifted poses through at the test run's
threshold, as on the calibration images.

* **P1.** A turns at least 80 of LightGlue on DISK's 101 near misses into correct poses.
* **P2 (a sanity check, not a prediction).** A turns at most 2 of LightGlue on DISK's 152 wrong poses beyond 10 x tau into
  correct poses. Each is more than 9 x tau from any right pose and A reaches 2 x tau; more would mean the reach rule is broken.
* **P3.** A makes at most 2% of the published correct poses of the four matchers, pooled, without the screw (11 of 543)
  wrong. Pilot: 0 of 127.
* **P4.** A then B rejects at least 80% of the 202 poses beyond 4 x tau that LightGlue on DISK accepted. Pilot estimate 90%.
* **P5.** A then B keeps at least 90% of the 408 published correct poses of SIFT + RANSAC and LightGlue on SIFT, pooled.
  Pilot estimate 95%; the 14 on the screw are expected to be lost, because B rejects every screw pose.
* **P6.** Of the PCB's 5 shifted LightGlue on DISK poses, B alone rejects at least 4, and A then B lets at least 1 of those
  through: A lifts a shifted pose's edge score and lowers the threshold it is judged against.
* **P7.** With A then B, LightGlue on DISK's silent wrong over all 600 pairs falls from 66% to under 15%, and its correct rate
  at least doubles, from 12% to at least 24%. Pilot estimate 5% and 37%.
* **P8.** On the screw, A makes at least 3 of the 14 published correct poses of the four matchers wrong. Pilot: 3 of 3.

The block below is what `python -m inspalign.repair` reads to judge the predictions; it must match the text above. `of` is the
size of a count's pool on the test images: the report points out a pool of another size, and the pilot judges a count as the
same share of its own pool. The run on the test images is refused while any entry is marked `draft: true`, while the status at
the top says DRAFT, while this file has more or fewer than one such block, or while it has changes that are not committed.

```yaml
P1: {min_repaired: 80, of: 101}                         # LightGlue on DISK's near misses (1-2 x tau)
P2: {max_repaired: 2, of: 152}                          # its accepted poses beyond 10 x tau (sanity check)
P3: {max_spoiled_share: 0.02}                           # of the four matchers' correct poses without the screw (543)
P4: {min_rejected_share: 0.80}                          # of LightGlue on DISK's accepted poses beyond 4 x tau (202)
P5: {min_kept_share: 0.90}                              # of SIFT + RANSAC and LightGlue on SIFT correct poses (408)
P6: {min_rejected_B: 4, min_let_through_by_A: 1, of: 5} # the PCB's shifted LightGlue on DISK poses
P7: {max_silent_share: 0.15, min_correct_share: 0.24}   # LightGlue on DISK, all 600 pairs, after A then B
P8: {min_spoiled: 3, of: 14}                            # the screw's correct poses of the four matchers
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
* 2026-12-07, after a review (0.11.3; scoring unchanged since 0.11.1). No test image had been scored.
  * A second predictions block, the stale 0.11.0 draft with `draft: true`, sat below the final one: merge commit 90efd27 left
    it there. The code read only the first block, so the run would have used the final values, but a reader saw two. It is
    removed, and the plan is now refused unless it has exactly one block. No prediction changed with this.
  * P6, second half, restated. "A then B rejects at most 2 of 5" rested on the pilot's 1 of 4, which came from a threshold
    fitted on 5 images (58 right, 2 wrong) that fell to 0.004 (section 7). At the threshold the test run uses (0.077) A then
    B rejects 3 of the 4, so the old bound bet on an artefact of the split. The new half predicts the mechanism: of the
    shifted poses B alone rejects, A then B lets at least 1 through (1 of 4 at the test run's threshold, in-sample).
  * B then A added as a fifth arm, reported without a prediction (section 5).
  * Reported in addition, with no rule changed: per arm, the share of wrong among the accepted poses; per threshold, the
    lowest right and the highest wrong calibration score, and the wrong poses passed below every right pose; in the pilot,
    the thresholds fitted on each half, and the predictions measured again with the test run's thresholds (in-sample). The
    threshold rule stays that of PROTOCOL.md, section 9, with the budget pooled over the four matchers per part.
  * Time: the reports now also give the median time to build the edge model (31 ms per pose in the pilot, against 8.5 ms
    for A and 0.06 ms for B), which section 6's time of A and B depends on. `score` now runs OpenCV on one thread
    (`cv2_threads` in the part configs), as the evaluation does; the calibration images were scored without it. On the
    demo data the scores with one and with several threads are identical, so only the times differ.
  * Report fixes: the table of what A then B did to each kind of wrong pose counted a pose A made right and B rejected
    twice; its columns are now disjoint and add up to the poses. A part without a threshold no longer depends on a missing
    value comparing false. The 95% intervals now cover all four outcomes per method and part and pooled (section 6);
    before, only pooled correct and silent wrong.
  * Sections 3 and 5: the effective reach of A in the pilot, its scale bound, and that A also runs on contour matching.
* 2026-12-08 (0.11.4): `analysis/pilot_margins.py` added. It reproduces from published files the resampling and the odds
  quoted in section 7 (P4 3,998 of 4,000 resamples, P5 3,758, P7 all 4,000; P6's second half 76%, P8 91%); before, they came
  from a script that was not in the repository. Section 7 said P4, P5 and P7 "each held in at least 94%"; P5's share is
  93.95%, so section 7 now gives the counts. No prediction changed. No test image had been scored.
