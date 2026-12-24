# Gate quality before inference

Rotate, center crop and resize to 64 pixels. Reject weak contrast, clipping, low center coverage, blur and excessive noise. Apply pressure bounds only if a print sensor supplies pressure.

## Tradeoff

Ridge and portrait texture differ. A single noise threshold would reject many valid simulated ridges. The proxies require a centered input and cannot certify the presence of a face or finger.

## Check

Blank, blurred and out-of-bounds inputs must abstain. The normal test split contains eight rejected genuine pairs.

[quality.py](../../src/duet/quality.py) · [synthetic.py](../../src/duet/synthetic.py) · [Diagram source](../diagrams/05-quality.dot)

![Gate quality before inference](../diagrams/05-quality.svg)
