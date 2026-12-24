# Train independent metric encoders

Use four convolution blocks and a 64-dimensional unit vector head. Fit separate face and print weights with symmetric paired cross-entropy. Each mini-batch contains 32 distinct subjects.

## Tradeoff

A shared feature extractor can tie the two channels to one set of texture statistics. Independent models double training work and allow per-channel ablation. Each seed starts from fresh weights.

## Check

Six optimizer logs contain initialization hashes and 360 observed updates per fit. The pairing test checks that aligned features beat shuffled pairs.

[net.py](../../src/duet/net.py) · [train.py](../../src/duet/train.py) · [Diagram source](../diagrams/07-encoder.dot)

![Train independent metric encoders](../diagrams/07-encoder.svg)
