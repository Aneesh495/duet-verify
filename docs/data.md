# Data contracts

## Profile and frame

[Consent](../src/duet/domain.py) is a versioned local declaration. The encrypted record includes the claim, creation and expiry times, selected mode, optional single-channel permission, evaluation choice, source and device bindings, model identity, quality summaries, 64-value embeddings, normalized input digests and outcome counts. The digests prevent replay of the enrollment capture. Raw retention is always false.

The [vault](../src/duet/vault.py) stores the slot digest, random key handle, expiry, state and authenticated ciphertext. Its metadata records schema 1, OS user, vault namespace and last observed time. The platform key store contains a distinct 32-byte key per profile. The encryption boundary assumes a trusted local account and process. Alias digests, expiry, file size and timing remain observable.

An adapter returns a two-dimensional uint8 frame with channel, source, device, optional quarter-turn rotation and optional normalized print pressure. Each side must be between 64 and 4096 pixels. The offline limit is 8 MiB per file. The [quality gate](../src/duet/quality.py) reports brightness, contrast, sharpness, textured coverage, noise and pressure. Missing pressure remains unknown.

## Approved research manifest

Use a separate, access-controlled study directory. Approval must cover the actual data revision, training, evaluation and each participant's current consent. The manifest records the operator's attestations. Independent review must verify the underlying permissions and withdrawals. Keep approval records outside the repository.

Schema 1 contains `schema`, `rights` and `subjects`. The rights object requires `source` equal to `approved_research`, nonempty `license`, `revision` and `approval` strings, true `training`, `evaluation` and `withdrawals_checked` flags and a boolean `share_weights`. A false sharing flag keeps the checkpoints private. This entry point has no publishing capability.

Each row contains a unique pseudonymous `id`, a `split` of `train`, `calibration` or `test`, true `consent`, boolean `self_reported`, an `attributes` object and two arrays named `face` and `print`. Each array contains exactly two captures in enrollment and probe order. Use the same finger for both prints. Each capture has a basename `file`, an original file `sha256` and a physical `device` token. Use only lowercase .png, .jpg or .pgm suffixes. Subject and device tokens allow ASCII letters, digits, underscores and hyphens. Duplicate bytes, duplicate normalized pixels and devices shared across partitions are rejected.

Attributes may include `lighting`, `occlusion`, `enrollment_age`, `acquisition` and `skin_tone`. Use only self-reported values with documented consent. Omit unknown labels. An empty object can use `self_reported=false`. Strata with fewer than 50 eligible subjects are suppressed. Report small or missing groups as open. A cohort floor alone does not establish fairness.

Use at least 32 training, 46 calibration and 46 test identities after quality screening. The cap is 2,048 participants and 1 GB of input image bytes. Reserve a new private destination and pass the independently reviewed manifest digest. The program checks it before reading images.

```sh
.venv/bin/duet study /private/study/manifest.json REVIEWED_SHA256 /private/study/run-01
```

The [study runner](../src/duet/study.py) writes a frozen plan before fitting and stages results in a private temporary directory. It produces six safetensors files and a private study report containing aggregate metrics, device counts, provenance, model digests, per-seed optimizer steps and calibration. It does not import the operator vault. Validate permissions again before distributing any derived weights or summaries.
