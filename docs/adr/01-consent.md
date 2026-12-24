# Authorize before acquisition

A claim names one profile. Consent must be true for the specific operation. Enrollment fixes permitted channels, expiry and evaluation scope. Verification checks these before the first sensor read.

## Tradeoff

A global permission would let a later request expand scope. Per-operation consent requires another action from the operator and makes a revoked profile unusable immediately.

## Check

A capture spy fails if it gets called during a denied enrollment, a duplicate claim or a scope violation.

[domain.py](../../src/duet/domain.py) · [lab.py](../../src/duet/lab.py) · [Diagram source](../diagrams/01-consent.dot)

![Authorize before acquisition](../diagrams/01-consent.svg)
