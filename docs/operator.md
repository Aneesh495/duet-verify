# Operator workflow

Use a pseudonymous claim and a private vault outside the checkout. The default vault is `~/.duet-verify`. Put `--vault PATH` before the subcommand to select a different vault. The directory must belong to the current user and allow only owner access. On macOS, keys use the login Keychain. Linux requires an unlocked Secret Service collection.

## Synthetic profile

Each operation uses the same [lab core](../src/duet/lab.py). The example fixes two-channel enrollment and allows an explicit single-channel request. Changing the request never grants additional enrollment permission.

```sh
.venv/bin/duet enroll sample17 --source synthetic --subject 17 --sample 0 --consent --allow-single
.venv/bin/duet audit sample17
.venv/bin/duet verify sample17 --source synthetic --subject 17 --sample 1 --consent
.venv/bin/duet verify sample17 --mode face --source synthetic --subject 17 --sample 2 --consent
.venv/bin/duet verify sample17 --source synthetic --subject 17 --sample 3 --condition blank --consent
.venv/bin/duet erase sample17
.venv/bin/duet verify sample17 --source synthetic --subject 17 --sample 4 --consent
```

Expect a match for the first pair, an abstention for the blank sample and `unknown_claim` after erasure. Exit 0 means the command executed, including a possible nonmatch. Exit 2 reports an error. Exit 3 means an abstention or enrollment rejection.

## Capture and retention

The person must consent to the current operation. Confirm the capture channel, device, retention hours and evaluation choice before pressing Enroll or Verify. The default retention is 24 hours. The range is 1 to 720 hours. The desktop clears consent when inputs change and after every operation. Revocation erases the entire profile, its key and its evaluation counters. An expired profile is retired on the next vault session. There is no background worker.

For a local offline portrait, use the same device label for enrollment and a different consented probe from that device. The label is an operator declaration. It cannot establish the physical origin of a file.

```sh
.venv/bin/duet enroll portrait --mode face --source offline --face-device labcam --face-file a.png --consent
.venv/bin/duet verify portrait --mode face --source offline --face-device labcam --face-file b.png --consent
.venv/bin/duet erase portrait
```

Offline files remain under operator control. Duet reads PNG, JPEG and PGM images. It applies EXIF orientation and expects a centered subject. Verification displays cosine similarity and abstains on uncalibrated sources. The software never writes a copy of the original input to the vault.

For macOS camera permissions and inert tests, follow the [camera runbook](camera.md). `duet devices` enumerates Qt cameras and Linux libfprint imaging devices. Pass the exact returned ID in `--face-device` or `--print-device` with `--source live`. The desktop offers equivalent selectors. The camera captures a single frame, subject to OS permission. The scanner path requires libfprint 2 and a device advertising image capture. A match-on-device sensor cannot supply images to this adapter. No Apple biometric APIs are wired.

## Linux integration coverage

The [platform probe](../tools/linux_probe.py) runs in a disposable D-Bus session on Ubuntu 24.04. It creates a private GNOME Keyring, enrolls synthetic geometry, verifies from another CLI process, erases the profile and checks that the key is gone. The [hosted check](https://github.com/Aneesh495/duet-verify/actions/runs/51673399255) also enumerated libfprint and compared the pixels returned from its virtual imaging driver against an [upstream public-domain fixture](https://gitlab.freedesktop.org/libfprint/libfprint/-/tree/v1.94.7/examples/prints).

The original geometry fixture failed the driver’s minutiae check. The test uses the upstream sample for transport coverage. No physical fingerprint device was attached to the runner. A successful virtual test establishes the image contract only.

## Failure and recovery

| Result | Operator action |
| --- | --- |
| `consent_required`, `scope_denied` | Review the participant's chosen scope before retrying. |
| `low_quality`, `missing_modality` | Review the quality reason, center the subject and reacquire every requested channel. |
| `duplicate_input` | Acquire a new probe. The enrollment sample is rejected. |
| `device_changed`, `lineage_changed` | Review the device or model change and obtain fresh enrollment consent. |
| `busy` | Wait for the other vault operation to finish. |
| `key_store_locked`, `key_read_failed` | Restore access to the original platform store and retry. |
| `clock_rollback` | Correct the local clock before reopening the vault. |
| `integrity_failure`, `key_missing` | Stop comparisons and inspect the original vault and key store. |
| `unknown_claim` | Check the alias, expiry and revocation state. |

After interruption, reopen the original vault to finish pending retirement. Deleting the SQLite file manually can orphan platform keys. Never copy an active vault between OS users. Key retirement does not remove external backups, the source files or previously exported summaries.

## Evaluation

Enrollment and each verification must both opt in through `--evaluate`. The lab stores only encrypted counters. Use `duet summary` with 10 to 256 explicit, distinct aliases from one device configuration, mode and model. Every profile must have contributed a trial. Each nonempty outcome cell requires five profiles. The resulting JSON contains aggregate counts only. Avoid overlapping exports that would permit differencing.
