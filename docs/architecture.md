# Architecture and research decisions

- [Authorize before acquisition](adr/01-consent.md) · [Diagram](diagrams/01-consent.svg) · [Source](diagrams/01-consent.dot)
- [Keep keys outside the database](adr/02-vault.md) · [Diagram](diagrams/02-vault.svg) · [Source](diagrams/02-vault.dot)
- [Journal pending writes and deletion](adr/03-recovery.md) · [Diagram](diagrams/03-recovery.svg) · [Source](diagrams/03-recovery.dot)
- [Bind the selected source and device](adr/04-capture.md) · [Diagram](diagrams/04-capture.svg) · [Source](diagrams/04-capture.dot)
- [Gate quality before inference](adr/05-quality.md) · [Diagram](diagrams/05-quality.svg) · [Source](diagrams/05-quality.dot)
- [Freeze subject and device partitions](adr/06-split.md) · [Diagram](diagrams/06-split.svg) · [Source](diagrams/06-split.dot)
- [Train independent metric encoders](adr/07-encoder.md) · [Diagram](diagrams/07-encoder.svg) · [Source](diagrams/07-encoder.dot)
- [Calibrate and threshold each mode](adr/08-decision.md) · [Diagram](diagrams/08-decision.svg) · [Source](diagrams/08-decision.dot)
- [Compare identical trial populations](adr/09-evaluation.md) · [Diagram](diagrams/09-evaluation.svg) · [Source](diagrams/09-evaluation.dot)
- [Limit evaluation to explicit opt-in](adr/10-export.md) · [Diagram](diagrams/10-export.svg) · [Source](diagrams/10-export.dot)
- [Replay decisive outcomes](adr/11-verification.md) · [Diagram](diagrams/11-verification.svg) · [Source](diagrams/11-verification.dot)
- [Stage a tagged preview](adr/12-packaging.md) · [Diagram](diagrams/12-packaging.svg) · [Source](diagrams/12-packaging.dot)

Render each diagram with Graphviz 16.1.0 from the repository root.

```sh
for file in docs/diagrams/*.dot; do
  dot -Tsvg "$file" -o "${file%.dot}.svg"
done
```
