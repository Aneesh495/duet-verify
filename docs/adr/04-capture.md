# Bind the selected source and device

An adapter declares a source before capture and returns the same source on the frame. Device changes block verification. Camera and libfprint sensors acquire one frame per call.

## Tradeoff

Automatic device fallback would mix the acquisition conditions of different sensors. Explicit selection permits device-specific evaluation and makes hardware replacement require fresh consent.

## Check

The camera discovery path enumerated two cameras on macOS. Scanner coverage uses a bounded binary frame contract and still needs hardware.

[adapters.py](../../src/duet/adapters.py) · [live.py](../../src/duet/live.py) · [Diagram source](../diagrams/04-capture.dot)

![Bind the selected source and device](../diagrams/04-capture.svg)
