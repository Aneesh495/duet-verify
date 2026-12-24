# Duet Verify VERSION_TAG

Source commit `SOURCE_SHA`. This prerelease ships a Python wheel with six original synthetic CNN checkpoints, a frozen experiment, and a replayable operator trace. Use the lockfile from the tagged source for the exact environment.

```sh
git clone --branch VERSION_TAG https://github.com/Aneesh495/duet-verify.git
cd duet-verify
make bootstrap
make demo
make test
make acceptance
make verify
```

The demo enrolls an inert pair, scores an independent sample, abstains on low quality and missing input, removes the profile, then confirms the claim is gone. The verifier independently recomputes 36 operating points and rejects eight semantic changes with refreshed hashes.

**Scope**. Three seeds per encoder and 360 optimizer steps per fit. The 1% false-accept target is fitted on synthetic calibration trials. The normal test split contains 192 generated subjects, including eight rejected genuine trials. The scores describe geometry. Offline and live sources return similarities with an uncalibrated abstention.

**New research evidence**. Three independent FEI face fits and the Hu and Zhou optical print experiments used separate participant-level splits. Real data and weights remain private. See the aggregate reports for genuine and impostor denominators, rejected trials and identity bootstrap intervals. A live FaceTime HD Camera test used an inert target, confirmed encryption and erasure, and abstained on the uncalibrated source. The operator wheel uses synthetic weights.

**Linux platform checks**. GNOME Keyring retained the key across CLI processes. Erasure retired the key and a subsequent verification returned `unknown_claim`. The virtual libfprint imaging driver delivered a pixel-identical upstream test fixture. The platform result is scoped to the isolated Ubuntu runner.

**Open gates**. Device-disjoint real evaluation, paired participant data, demographic analysis, fingerprint hardware, approved real checkpoint redistribution and the flagship source and history thresholds remain open. Hardware, consent and failure tests cover only the documented configurations. The release has no authentication or presentation-attack claims.
