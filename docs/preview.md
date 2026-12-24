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

**Open gates**. Real consented training, participant-level demographic analysis, native live camera and fingerprint captures, approved checkpoint redistribution, and the flagship source and history thresholds remain open. Hardware, consent and failure tests cover only the documented configurations. The release has no authentication or presentation-attack claims.
