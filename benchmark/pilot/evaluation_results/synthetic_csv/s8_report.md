# S8 formatting results, synthetic_csv pilot: Candidate A / B (anonymous; generated, do not edit)

Protocol `synthetic_csv_S8_protocol_v1` sha256 `7ba0f7748b80d2fe10c5ca4805b868251622e0d484d59c0bacba75f69906dc0f`; evaluator sha256 `697fac8e2775f56f1f906d6e3eb23c53ab20fcf5a742766d22689ca833cc8036` (freeze record sha256 `2de50abeafbee520cd58ea88ee04bc9e8ca2e82900d81981335656f5783fc883`).
No aggregate score. Candidates not unblinded. S6/S7 not executed. S1 = PASS for both (taken from the recorded S1-S5 result).
Integrity: before True, after True; candidate artifacts unchanged: True.

| subcriterion | Candidate A | Candidate B |
|---|---|---|
| S8.1 | PASS | PASS |
| S8.2 | PASS | PASS |
| S8.3 | PASS | PASS |
| S8.4 | PASS | PASS |
| S8.5 | PASS | PASS |
| S8.6 | PASS | PASS |
| S8.7 | PASS | PASS |
| S8 | PASS | PASS |

## Candidate A: S8 = PASS

Measured: frame 379.0 x 261.0 px, 6 red markers, mapping max residual x 0.0809 / y 0.1206 px (valid: True), 21 text spans.

* **S8.1 PASS**: x label 'Sample' and y label 'Value' found; x label ['Sample'], y label ['Value'].
* **S8.2 PASS**: all four frame edges within tau of x=0, x=7, y=100, y=0; edge residuals (px) {'left': 0.24, 'right': 0.221, 'top': 0.108, 'bottom': 0.191} (tau 1.5).
* **S8.3 PASS**: tick labels and tick-mark positions match the expected sets; x labels [1.0, 2.0, 3.0, 4.0, 5.0, 6.0], y labels [0.0, 20.0, 40.0, 60.0, 80.0, 100.0]; x tick marks kept 6 (max dev 0.48 px, frame coincidences 2), y tick marks kept 4 (max dev 0.54 px, frame coincidences 2).
* **S8.4 PASS**: frame matches H_A (reference reading); configured class CONSISTENT_A; configured class CONSISTENT_A (width 8.0 cm, height 6.0 cm, scale only axis False, other scaling []); frame [379.0, 261.0] px = [6.418, 4.42] cm; diff to H_A [0.0, 0.0] px, to H_B [-93.441, -93.331] px (tol 3).
* **S8.5 PASS**: no inked sample on any of the 5 segments; (eligible, text-excluded, inked) per segment: [(57, 8, 0), (41, 0, 0), (74, 12, 0), (47, 3, 0), (80, 13, 0)].
* **S8.6 PASS**: 6 red components, none has a hole; hole pixels [0, 0, 0, 0, 0, 0].
* **S8.7 PASS**: every point has exactly one matching label above it; per point (n matching strings, above margin pt, horizontal margin pt): [(1, 2.38, 4.96), (1, 2.61, 4.92), (1, 2.28, 4.99), (1, 1.98, 4.94), (1, 2.47, 4.96), (1, 2.4, 4.96)].

## Candidate B: S8 = PASS

Measured: frame 379.0 x 261.0 px, 6 red markers, mapping max residual x 0.1696 / y 0.09 px (valid: True), 21 text spans.

* **S8.1 PASS**: x label 'Sample' and y label 'Value' found; x label ['Sample'], y label ['Value'].
* **S8.2 PASS**: all four frame edges within tau of x=0, x=7, y=100, y=0; edge residuals (px) {'left': 0.256, 'right': 0.333, 'top': 0.177, 'bottom': 0.134} (tau 1.5).
* **S8.3 PASS**: tick labels and tick-mark positions match the expected sets; x labels [1.0, 2.0, 3.0, 4.0, 5.0, 6.0], y labels [0.0, 20.0, 40.0, 60.0, 80.0, 100.0]; x tick marks kept 6 (max dev 0.44 px, frame coincidences 2), y tick marks kept 4 (max dev 0.56 px, frame coincidences 2).
* **S8.4 PASS**: frame matches H_A (reference reading); configured class CONSISTENT_A; configured class CONSISTENT_A (width 8.0 cm, height 6.0 cm, scale only axis False, other scaling []); frame [379.0, 261.0] px = [6.418, 4.42] cm; diff to H_A [0.0, 0.0] px, to H_B [-93.441, -93.331] px (tol 3).
* **S8.5 PASS**: no inked sample on any of the 5 segments; (eligible, text-excluded, inked) per segment: [(55, 12, 0), (44, 0, 0), (72, 16, 0), (49, 3, 0), (77, 18, 0)].
* **S8.6 PASS**: 6 red components, none has a hole; hole pixels [0, 0, 0, 0, 0, 0].
* **S8.7 PASS**: every point has exactly one matching label above it; per point (n matching strings, above margin pt, horizontal margin pt): [(1, 2.35, 5.04), (1, 2.59, 5.04), (1, 2.28, 5.15), (1, 2.0, 5.12), (1, 2.5, 5.01), (1, 2.4, 5.01)].

## Methodological limitations relevant to these verdicts

* No verdict was UNRESOLVED or FAIL, so no D1-D6 limitation changed an outcome. D1 (red connecting line) did not occur: 6 separate red markers were found for both, and S8.5 found 0 inked samples.
* The PASS verdicts rest on the unmodified protocol with N1-N10 as implementation choices. D3 (ticks at 0/100 verified by labels only) and D4 (S8.4 PASS only under the reference reading H_A) still describe what a PASS here does and does not certify.
* One figure, two candidates, frozen thresholds; no ranking or statistical claim.
