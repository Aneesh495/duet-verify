# Duet Verify

A local research lab for one-to-one face and fingerprint comparisons. The operator explicitly claims one profile. The first slice exercises consent, quality rejection, missing input and key retirement with generated shapes and a pooled pixel baseline.

Run `uv sync --locked`, then `uv run duet demo` and `uv run pytest`. The demo uses an in-memory vault and synthetic images. The scores have no biometric interpretation.
