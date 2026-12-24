# Limit evaluation to explicit opt-in

Each verification needs both enrollment and request permission before counters change. Summary export needs at least ten claims under one source and model. Nonempty outcome cells require five contributing profiles.

## Tradeoff

Retaining individual comparison histories would expose the linked sequence of decisions. Aggregate counts reduce that exposure. Overlapping releases may still permit inference, so review cohorts before sharing.

## Check

Tests exercise evaluation denial, small cohorts and removal after erasure. Study strata require at least 50 eligible participants.

[lab.py](../../src/duet/lab.py) · [study.py](../../src/duet/study.py) · [Diagram source](../diagrams/10-export.dot)

![Limit evaluation to explicit opt-in](../diagrams/10-export.svg)
