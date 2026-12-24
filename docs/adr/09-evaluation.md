# Compare identical trial populations

Keep trials where both channels pass for each of the three comparisons. Count all ordered impostor pairs and one genuine pair per participant. Record excluded trials and resample identities with replacement.

## Tradeoff

Independent trial bootstraps underestimate dependence from repeatedly using the same people. Identity resampling needs both matrix axes. Conditional error rates must be read alongside abstention counts.

## Check

The replay computes ROC area by rank counts and recomputes 300 bootstrap draws per operating point.

[experiment.py](../../src/duet/experiment.py) · [metrics.py](../../src/duet/metrics.py) · [Diagram source](../diagrams/09-evaluation.dot)

![Compare identical trial populations](../diagrams/09-evaluation.svg)
