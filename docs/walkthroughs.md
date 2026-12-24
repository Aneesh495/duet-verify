# Source walkthroughs

## 1. A consented pair

Start at [the command parser](../src/duet/cli.py). It validates the claim and request before opening the vault. The [desktop](../src/duet/desktop.py) gathers the same fields and clears the consent checkbox after submission. In [Lab.enroll](../src/duet/lab.py), the claim must be unused and the selected sources must agree. The [quality gate](../src/duet/quality.py) evaluates each frame in order. A single rejection discards the pair before storage.

Follow the [CLI test](../tests/test_cli.py) to verify a fresh probe, repeat the enrollment input and change the source. The first operation can match. The repeated probe abstains. A different device fails before capture.

## 2. Key retirement after interruption

Read [Vault.create](../src/duet/vault.py) alongside [the platform adapters](../src/duet/keys.py). A pending row reserves a slot before writing the key. The active transition stores ciphertext. An interrupted write can leave a pending row and a platform key. Startup discovers that row and calls the same retirement path as explicit erasure.

In [the crash tests](../tests/test_storage.py), interrupt immediately after key creation, after marking a row deleting and after key retirement. Each restart must leave no active claim and no remaining key. The separate Keychain test uses a disposable item and checks its absence after deletion.

## 3. From fresh weights to a decision

Begin with [the split](../src/duet/split.py), then check [paired training](../src/duet/train.py). The first and second examples alternate in a batch. The [loss](../src/duet/net.py) treats the matching diagonal as positive in both directions. The [experiment](../src/duet/experiment.py) computes a quality mask for the full cross-product and freezes calibration on a separate partition.

In [calibration](../src/duet/calibration.py), compare the per-channel logistic maps with the independent fusion fit. The [model loader](../src/duet/model.py) checks the report digest and weight hashes before inference. A lineage change invalidates existing profiles. The [paired evaluation](../src/duet/metrics.py) reports denominators and excluded trials for every mode.

## 4. Replaying a captured run

Run `make acceptance verify EVIDENCE=work/walkthrough.json`. Inspect [capture](../src/duet/evidence.py) to find the subprocess transcript and the direct SQLite and AES-GCM read. The [replay](../src/duet/replay.py) independently applies convolution weights, normalizes vectors and recomputes the demo decision. It checks every test condition against regenerated inputs.

Read [the negative controls](../src/duet/evidence.py) and [the evidence tests](../tests/test_evidence.py). The controls update the envelope digest after changing important facts. A wrong score fails the arithmetic replay. A changed device count fails the frozen design check. A successful hash check alone cannot establish either fact.
