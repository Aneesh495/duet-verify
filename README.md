# Duet Verify

Duet Verify is a desktop and command-line research lab for one-to-one face and fingerprint comparisons. An operator chooses a local profile, confirms consent, and selects a capture source. A comparison can match, return a nonmatch, or abstain. The lab has no account access, surveillance or identity search.

The operator model trains on generated portraits and ridge fields. Its calibrated decisions apply to those shapes. The separate research studies train from scratch on real face and print images. Offline and live inputs can produce cosine similarities with an explicit `uncalibrated_source` abstention. No volunteer captures enter training.

![Consent and acquisition](docs/diagrams/01-consent.svg)

## Quick start

Use CPython 3.13.11 and uv 0.12.17. The locked environments target Apple silicon macOS and Linux x86-64. The synthetic demo runs in memory and requires no sensor or key store.

```sh
git clone https://github.com/Aneesh495/duet-verify.git
cd duet-verify
make bootstrap
make demo
make test
make acceptance
make verify
```

The demo enrolls a pair, compares a fresh sample, rejects a blank portrait, abstains on a missing print, erases the profile, then checks that the claim is gone. The verifier independently recomputes scores, trial counts, ROC statistics and bootstrap intervals. It rejects eight altered transcripts even when their hashes have been refreshed. Use a new evidence path for each run, for example `make acceptance verify EVIDENCE=work/second.json`.

On Ubuntu 24.04, install the [Qt runtime libraries](.github/workflows/release.yml) before running the tests or the desktop. Launch the desktop with `make desktop`. For the synthetic workflow, use an alias, shape ID 17 and sample 0. Confirm consent and enroll. Change to sample 1, confirm consent again and verify. Erase the profile from the same screen. The desktop displays quality and similarity only. Raw images stay in memory.

## Results

The two CNNs use distinct random initializations, 64-dimensional normalized embeddings and a contrastive objective. Three seeds per channel ran for 360 optimizer steps each. The experiment froze disjoint synthetic subject and simulator-device groups before fitting. The independent calibration partition selected a 1% impostor budget for each mode.

For normal probes, 184 of 192 genuine pairs passed quality. All three modes accepted those 184 pairs in every run. Held-out false-accept rates ranged from 0.73% to 1.26%. The accepted-trial rates exclude the eight abstentions.

Occluded probes produced a wider range of outcomes. Each cell below gives true accept followed by false accept on the same paired trial population.

| Seed | Face | Print | Quality-weighted fusion |
| --- | --- | --- | --- |
| 17 | 49.46% / 0.65% | 22.28% / 0.72% | 59.24% / 0.43% |
| 67 | 58.15% / 0.96% | 71.20% / 0.56% | 82.61% / 0.60% |
| 149 | 51.09% / 1.04% | 46.74% / 0.41% | 73.91% / 0.67% |

Fusion improved true accepts for these generated occlusions. The isolated print model in seed 67 had a lower false-accept rate than fusion. The target is shared at calibration time. Test rates are free to vary. The [full experiment](src/duet/assets/experiment.json) includes counts, abstentions, AUC, EER and 95% bootstrap intervals.

## Guides

- [FEI face study](docs/fei.md), [optical print study](docs/unsw.md) and [macOS camera testing](docs/camera.md)
- [Operator workflow and recovery](docs/operator.md)
- [Data contracts and approved studies](docs/data.md)
- [Research protocol, reproducibility and limits](docs/research.md)
- [Four source walkthroughs](docs/walkthroughs.md)
- [Architecture decisions and diagrams](docs/architecture.md)
- [Release scope](docs/preview.md)

## Acceptance status

| Gate | Evidence | Open work |
| --- | --- | --- |
| G01 | Consent tests, encrypted restart, macOS Keychain and Linux Secret Service retirement, interrupted deletion | Participant audit |
| G02 | Six synthetic fits and real single-channel face and print studies | Device-disjoint splits and a paired corpus |
| G03 | Generated lighting, occlusion and simulator settings | Real acquisition, enrollment age, skin tone and cross-device cohorts |
| G04 | Paired comparison, explicit single-channel permission, missing and poor input | Real paired performance |
| G05 | Cross-slot rejection, keyed erasure, summary restrictions and replay controls | Independent audit with approved study inputs |
| G06 | Offline ingest, live Mac camera lifecycle with an inert target, virtual libfprint image capture | Fingerprint hardware, participant testing and rights-cleared real checkpoints |

The project is a prerelease. The flagship source and history requirements remain open.
