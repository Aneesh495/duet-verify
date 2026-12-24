# Freeze subject and device partitions

The synthetic partition plan is written before training. Approved studies require a separately reviewed manifest digest, explicit rights, unique identities, nonoverlapping devices and unique sample digests.

## Tradeoff

Independent random image splits would leak participant and capture information. A disjoint device partition makes the measured population smaller and requires enough devices for each stage.

## Check

Tests reject repeated IDs, reused bytes and shared device identifiers. The synthetic experiment uses two simulator settings per partition.

[split.py](../../src/duet/split.py) · [corpus.py](../../src/duet/corpus.py) · [Diagram source](../diagrams/06-split.dot)

![Freeze subject and device partitions](../diagrams/06-split.svg)
