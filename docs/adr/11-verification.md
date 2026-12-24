# Replay decisive outcomes

Bind the transcript to hashes of installed source and inputs. Recompute the forward pass with functional convolution, scores with separate arithmetic and the reported trial counts from regenerated samples.

## Tradeoff

Hashing alone detects accidental edits. A producer could recompute hashes after changing a result. The replay shares the synthetic generator and normalization code, so defects there can affect both paths.

## Check

Eight modified records with valid new hashes cover consent, deletion, score, quality, absence, devices, lineage and step counts.

[evidence.py](../../src/duet/evidence.py) · [replay.py](../../src/duet/replay.py) · [Diagram source](../diagrams/11-verification.dot)

![Replay decisive outcomes](../diagrams/11-verification.svg)
