# Optical print study

This private research experiment uses the [2D and 3D Fingerprint Dataset v1.0](https://zenodo.org/records/10432121), by Jiankun Hu and Wei Zhou. The [dataset record](https://doi.org/10.5061/dryad.612jm649q) describes 150 volunteers and one optical acquisition system. The source does not identify individual hardware serials. This study measures one acquisition condition. The archives, images and trained weights remain private. Only aggregate counts and checkpoint hashes are published.

The [print loader](../src/duet/unsw.py) checks the original 614,529,117-byte archive and the authors' license PDF by SHA-256. It selects finger 3, impressions 1 and 2. A fixed 320-pixel central crop and the mapping `floor(3*x/4)+10` accommodate the optical scanner's bright background. The first twenty inspected identities stay in the training set. Quality rejection occurs before training or scoring. Each participant appears in exactly one partition.

The [original run](https://github.com/Aneesh495/duet-verify/tree/dda8db722f98ec1910ffa5fb38ca06196d0e444e) used 48 training, 51 calibration and 51 test participants. One training pair failed the quality gate. Calibration used 49 genuine trials and 2,352 impostor comparisons. Each threshold admitted 23 calibration impostors. The test retained 50 genuine pairs and 2,500 impostor comparisons. It excluded one genuine trial and 50 impostor trials.

| Model | Genuine accepts | False accepts | FAR | EER | AUC |
| --- | ---: | ---: | ---: | ---: | ---: |
| Seed 17 | 16/50 | 15/2,500 | 0.60% | 24.00% | 0.8482 |
| Seed 67 | 18/50 | 28/2,500 | 1.12% | 26.00% | 0.8081 |
| Seed 149 | 16/50 | 32/2,500 | 1.28% | 31.20% | 0.7719 |
| Pixel cosine | 16/50 | 21/2,500 | 0.84% | 28.72% | 0.8034 |

The first models rejected most genuine probes at the chosen operating point. The learned encoders gained at most two accepts over the pixel baseline. The [trial counts, thresholds and bootstrap intervals](evidence/unsw-print.json) show substantial uncertainty. A calibration target of 1% does not guarantee a 1% test FAR.

## Expanded training

The [second run](https://github.com/Aneesh495/duet-verify/tree/7093f4c63fc4d861af259d76b5cefd7f606454ca) used the same 48 training participants and all ten fingers from each. Each finger was treated as a distinct training identity. Of 480 training pairs, 436 passed quality. Calibration and test trials remained identical to the original run. This exploratory comparison reused the original test split after the initial evaluation.

| Seed | Genuine accepts | False accepts | FAR | EER | AUC |
| --- | ---: | ---: | ---: | ---: | ---: |
| 17 | 16/50 | 23/2,500 | 0.92% | 30.16% | 0.8003 |
| 67 | 16/50 | 25/2,500 | 1.00% | 22.00% | 0.8577 |
| 149 | 17/50 | 24/2,500 | 0.96% | 22.00% | 0.8397 |

More finger identities improved EER for two seeds. The mean genuine acceptance rate at the chosen operating point fell from 33.33% to 32.67%. The [expanded report](evidence/unsw-expanded.json) records the three new fits, each with 360 optimizer steps. The study has no evidence of generalization to other sensors.

## Reproduction

Use 7-Zip 26.03 and the original `2D_Database.7z` and `2D_and_3D_Fingerprint_Database_License.pdf` under the research agreement. Save the PDF locally as `license.pdf`. The experiment decompresses selected frames in memory. The original run uses 92,483,400 bytes of decoded BMP files. The expanded run uses more memory. A fresh directory is required for each run.

```sh
.venv/bin/python -m duet.unsw train /private/unsw /private/print-run
.venv/bin/python -m duet.unsw verify /private/unsw /private/print-run
.venv/bin/python -m duet.unsw train /private/unsw /private/expanded --expanded
.venv/bin/python -m duet.unsw verify /private/unsw /private/expanded --expanded
```

## Source references

The archive license names the following works. Its text refers to a fourth item without providing a fourth bibliographic entry.

1. W. Zhou, J. Hu, S. Wang, I. Petersen and M. Bennamoun. Performance evaluation of a large 3D fingerprint database. Electronics Letters 50, 1060–1061, 2014.
2. W. Zhou, J. Hu, I. Petersen, S. Wang and M. Bennamoun. Performance evaluation of 2D to 3D fingerprint recognition. CISP, 1736–1741, 2013.
3. W. Zhou, J. Hu, I. Petersen, S. Wang and M. Bennamoun. A Benchmark 3D Fingerprint Database. FSKD, 2014.
