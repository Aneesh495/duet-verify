# FEI aligned face study

The [FEI Face Database](https://fei.edu.br/~cet/facedatabase.html) provides aligned pairs for research. The source grants research use and prohibits distributing the database. Only aggregate results are published. Keep archives, weights and participant records private.

The [study code](../src/duet/fei.py) checks the two archive hashes and all 400 image names before decoding. It freezes a participant split with seed 271. Each identity contributes one aligned pair. The 96 training, 52 calibration and 52 test participants are disjoint. The archive lacks hardware IDs, so device counts and cross-device comparisons remain open. No demographic attributes are inferred.

## Results

Three scratch face encoders used 360 AdamW updates each. The pixel baseline uses normalized image cosine. Each mode uses an independent balanced logistic fit and a 1% calibration impostor budget. Every threshold accepted 26 of 2,652 calibration impostors. No test samples failed quality screening.

| Model | True accepts | False accepts | FAR | EER | AUC |
| --- | ---: | ---: | ---: | ---: | ---: |
| Seed 17 | 51/52 | 31/2,652 | 1.17% | 1.92% | 0.9949 |
| Seed 67 | 51/52 | 28/2,652 | 1.06% | 1.13% | 0.9998 |
| Seed 149 | 51/52 | 26/2,652 | 0.98% | 1.58% | 0.9995 |
| Pixel cosine | 50/52 | 36/2,652 | 1.36% | 3.85% | 0.9938 |

The learned models each accepted one additional genuine pair compared with pixel cosine. The 95% identity-bootstrap interval for their true-accept rate was 94.23% to 100%. The 52 test participants and shared endpoints limit precision. The [aggregate report](evidence/fei-face.json) records every seed, threshold, trial count, interval and checkpoint digest.

## Reproduction

Use the original [study revision](https://github.com/Aneesh495/duet-verify/tree/7d281770e7430313f3cf9a021db28a80ca80392f). Obtain the two manually aligned archives directly from FEI under its research terms. Keep them outside the checkout. Supply a new private results directory. The second command reloads weights and recomputes the metrics without fitting.

```sh
.venv/bin/python -m duet.fei train /private/fei /private/fei-results
.venv/bin/python -m duet.fei verify /private/fei /private/fei-results
```

The shipped operator model still uses synthetic weights. The FEI study covers manually aligned portraits in a controlled setting and supplies no live camera calibration.
