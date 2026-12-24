# macOS camera runbook

The local launcher provides a camera usage description in its app bundle. It uses the current Python environment, so build it after bootstrap. It is ad-hoc signed for local use. The operator must grant macOS permission before using the built-in camera.

```sh
.venv/bin/python tools/macos.py
launcher='work/Duet Verify.app/Contents/MacOS/Duet Verify'
"$launcher" devices
"$launcher" camera-test --face-device DEVICE_ID --permission-only
"$launcher" camera-test --face-device DEVICE_ID --transport-only
```

Point the camera at an inert test target with no people in view. The next command inspects one frame and runs the encoder only after the quality gate passes. It creates no profile and writes no image.

```sh
"$launcher" camera-test --face-device DEVICE_ID --inert-target
```

Use `open 'work/Duet Verify.app'` for the desktop. The app waits 1.2 seconds for exposure to settle before accepting a valid frame, with a ten-second camera deadline. A missing usage description returns `camera_usage_description_missing`. Denied and pending permissions have separate status codes.

## Observed capture

The [capture revision](https://github.com/Aneesh495/duet-verify/tree/e56f7d646070c8abdc8660576c4c1fe5533a65a7) was exercised on an Apple silicon Mac with the built-in FaceTime HD Camera and an operator-confirmed inert target. The first immediate frame failed exposure. With the settling delay, the camera delivered a 1552 × 1552 frame that passed quality and encoding.

Two independent CLI captures enrolled and compared the target in a temporary Keychain-backed vault. Both scored 1.0 on the quality gate. The cosine similarity was 0.99648. The lab returned `uncalibrated_source` with exit 3. Erasure succeeded and the next attempt returned `unknown_claim` with exit 2. The [capture summary](evidence/camera.json) omits the device identifier, alias, pixels and embedding.

The test exercises real frame delivery and profile lifecycle with an object. There is no evidence of live participant accuracy, sensor interoperability or fingerprint hardware capture.
