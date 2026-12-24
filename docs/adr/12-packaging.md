# Stage a tagged preview

A tagged workflow builds the wheel, installs it outside the repository, captures a transcript and verifies it. A separate write-enabled job stages assets as a draft.

## Tradeoff

Publishing directly from a working checkout can ship untracked dependencies. A draft permits inspection before publication. The manifest identifies bytes and the tag identifies the source.

## Check

The operator compares hosted hashes and reruns the installed wheel before accepting a preview. Stable publication requires the full campaign.

[evidence.py](../../src/duet/evidence.py) · [cli.py](../../src/duet/cli.py) · [Diagram source](../diagrams/12-packaging.dot)

![Stage a tagged preview](../diagrams/12-packaging.svg)
