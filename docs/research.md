# Research protocol

## Frozen inputs

Geometry is original generated content. Portraits use ellipses, arcs and randomized landmarks. Ridge fields vary in orientation, curvature and wavelength. A separate acquisition seed controls translation, rotation, brightness and noise. The two channels share a synthetic identity index. Device numbers denote simulator parameters only.

The training revision is [735a4c2](https://github.com/Aneesh495/duet-verify/tree/735a4c2ec1d8b826e2ab654c3e604276e835ff02). Calibration and evaluation ran from [bf49c11](https://github.com/Aneesh495/duet-verify/tree/bf49c11cc1ccb3bfaf81611ff7b7bc267e7770c6). The [experiment record](../src/duet/assets/experiment.json) stores the split, optimizer logs, initial state hashes, model hashes and metric rows. The [lockfile](../uv.lock) pins dependencies. Training used CPython 3.13.11, PyTorch 2.9.1 and four CPU threads on Apple silicon. The six logged fits took about 109 seconds in total, excluding generation and evaluation.

| Partition | Synthetic subjects | Simulator settings | Role |
| --- | ---: | --- | --- |
| Training | 768 | 0, 1 | Paired contrastive learning |
| Calibration | 128 | 2, 3 | Logistic fits and operating points |
| Test | 192 | 4, 5 | Normal, dim, occluded and same-setting probes |

Rebuild in a new destination. The script refuses to overwrite an existing training directory. The shipped weights support replay without retraining. Across systems, floating-point kernels may differ.

```sh
.venv/bin/python -m duet.train work/refit
.venv/bin/python -m duet.experiment work/refit
.venv/bin/duet report
```

## Operating points

Each seed uses separate face and print encoders. Draw 32 distinct identities per step. The symmetric cross-entropy loss compares every first capture against every second capture and vice versa, using cosine logits scaled by 10. The diagonal supplies positives. The optimizer is AdamW with a 0.002 learning rate and 0.01 weight decay.

Fit class-balanced logistic regression for each channel on eligible calibration pairs. The 50:50 trial prior is an experimental convention. For fusion, weight each mapped score by the minimum enrollment and probe quality in that channel. Fit a separate logistic map to the weighted mean. Set each threshold immediately above the first impostor outside the 1% budget. This conservatively handles ties. The resulting bounded score is specific to this synthetic trial design.

For every condition, evaluate both isolated channels and fusion on the same mask. Each identity contributes one genuine trial. Every ordered cross-identity enrollment and probe gives an impostor trial. A rejected endpoint excludes that trial from all three comparisons. Report those counts separately. FAR divides false accepts by evaluated impostors. FRR divides false rejects by evaluated genuine trials. TAR equals one minus FRR. AUC integrates the grouped ROC, and EER interpolates the crossing of FAR and FRR.

Resample identity indices 300 times using seed 341. Use the same indices on both axes of the pair matrix. Repeated copies of one identity retain their original genuine or impostor status. Report the 2.5th and 97.5th percentiles for FAR, FRR and TAR. These intervals condition on the trained models and frozen thresholds. They exclude uncertainty from training and calibration. Ordered impostor trials share endpoints, so their count alone cannot establish reliability at rare operating points.

## Limits and evidence

A clean normal probe produced near-ceiling synthetic performance. Occlusion exposed substantial seed variation. In seed 17 the print TAR fell to 22.28%. The synthetic suite tests the mechanics of enrollment and comparison. The [FEI study](fei.md) covers only controlled, aligned portrait pairs. Demographic fairness, pressure sensing, liveness and presentation-attack detection remain unmeasured.

The operator evidence includes the CLI trace, an independent read of a temporary encrypted record, its post-erasure row count, the installed source hashes and experiment digest. Replay uses an independent functional CNN pass, score arithmetic and rank-based ROC checks. It shares generation and normalization code with the producer. The operator trace is synthetic. The separate research reports contain aggregate measurements only. The SHA-256 manifest provides byte identity. The published tag and workflow link identify the build source.

The operator path limits the vault to 256 profiles and SQLite to 4,096 pages. The camera wait is 10 seconds and the scanner subprocess has a 15-second timeout. Study inputs are capped at 1 GB and 2,048 participants. The experiment holds normalized frames in memory. Pair matrices scale quadratically. For a larger approved corpus, use a separately reviewed sampling plan. Recheck disk capacity before installing Qt and PyTorch.

## Reference scope

- [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html) covers authentication. This project only measures one-to-one similarity.
- [NIST face evaluations](https://pages.nist.gov/frvt/) and [fingerprint research](https://www.nist.gov/programs-projects/fingerprint) provide evaluation context.
- [Apple biometric security](https://support.apple.com/en-afri/guide/security/sec067eb0c9e/web) describes platform-protected matching. The lab uses camera frames and a separate key store.
- [libfprint device operations](https://fprint.freedesktop.org/libfprint-dev/FpDevice.html) and [image operations](https://fprint.freedesktop.org/libfprint-dev/FpImage.html) define the Linux adapter boundary.
- [LUTBIO revision 6](https://data.mendeley.com/datasets/jszw485f8j/6) requires a research access agreement. No access or redistribution rights were obtained.
