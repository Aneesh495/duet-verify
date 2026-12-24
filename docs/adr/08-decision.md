# Calibrate and threshold each mode

Fit class-balanced logistic maps on calibration subjects. Use the smaller grade of enrollment and probe as the weight for each channel. Fit a separate map for the fused value.

## Tradeoff

A fixed cosine threshold would treat unlike channels as comparable. Independent fits have a synthetic trial prior and depend on input quality. The lab abstains when a real source has no calibration.

## Check

The verifier recomputes the fusion score and the threshold at the calibration impostor budget. Each packaged weight is pinned to the report.

[calibration.py](../../src/duet/calibration.py) · [model.py](../../src/duet/model.py) · [Diagram source](../diagrams/08-decision.dot)

![Calibrate and threshold each mode](../diagrams/08-decision.svg)
