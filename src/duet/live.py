"""Enumerating devices never starts a capture. A child process bounds driver waits."""

import hashlib
import json
import struct
import subprocess
import sys

import numpy as np

from .domain import Fault, Frame, Source, require


def call_reader(device=None):
    require(sys.platform == "linux", "reader_unavailable")
    cmd = [sys.executable, "-I", "-m", "duet.reader"]
    if device:
        cmd.append(device)
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=15, check=True)
    except subprocess.TimeoutExpired as exc:
        raise Fault("capture_timeout") from exc
    except (OSError, subprocess.CalledProcessError) as exc:
        raise Fault("reader_unavailable") from exc
    if device:
        return result.stdout
    return json.loads(result.stdout)


def cameras():
    from PySide6.QtMultimedia import QMediaDevices

    return {hashlib.sha256(bytes(cam.id())).hexdigest(): cam for cam in QMediaDevices.videoInputs()}


def devices():
    listing = {"face": {key: cam.description() for key, cam in cameras().items()}, "print": {}}
    if sys.platform == "linux":
        try:
            listing["print"] = call_reader()
        except Fault as exc:
            listing["print_error"] = exc.code
    return listing


def camera_permission():
    from PySide6.QtCore import QCameraPermission, QCoreApplication, QEventLoop, QTimer, Qt

    if sys.platform != "darwin":
        return
    app = QCoreApplication.instance()
    require(app is not None, "camera_unavailable")
    permission = QCameraPermission()
    status = app.checkPermission(permission)
    if status == Qt.PermissionStatus.Undetermined:
        from Foundation import NSBundle

        require(
            NSBundle.mainBundle().objectForInfoDictionaryKey_("NSCameraUsageDescription"),
            "camera_usage_description_missing",
        )

        class PermissionLoop(QEventLoop):
            def resolved(self, response):
                self.quit()

        loop = PermissionLoop()
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(loop.quit)
        timer.start(20000)
        app.requestPermission(permission, loop, loop.resolved)
        if app.checkPermission(permission) == Qt.PermissionStatus.Undetermined:
            loop.exec()
        timer.stop()
        status = app.checkPermission(permission)
    require(status != Qt.PermissionStatus.Undetermined, "camera_permission_pending")
    require(status == Qt.PermissionStatus.Granted, "camera_permission_denied")


def frame_pixels(frame):
    from PySide6.QtGui import QImage

    require(frame.isValid(), "invalid_frame")
    image = frame.toImage().convertToFormat(QImage.Format.Format_Grayscale8)
    require(
        not image.isNull()
        and 64 <= min(image.width(), image.height())
        and max(image.width(), image.height()) <= 4096,
        "invalid_frame",
    )
    pixels = np.frombuffer(image.constBits(), dtype=np.uint8).reshape(
        image.height(), image.bytesPerLine()
    )[:, : image.width()]
    return pixels.copy()


def take_photo(identifier, *, transport_only=False):
    from PySide6.QtCore import QElapsedTimer, QEventLoop, QTimer
    from PySide6.QtMultimedia import QCamera, QMediaCaptureSession, QVideoSink

    inputs = cameras()
    require(identifier in inputs, "device_changed")
    camera_permission()
    camera = QCamera(inputs[identifier])
    session = QMediaCaptureSession()
    sink = QVideoSink()
    session.setCamera(camera)
    session.setVideoSink(sink)
    loop = QEventLoop()
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(loop.quit)
    output = []
    settling = QElapsedTimer()

    def receive(frame):
        if output or not frame.isValid() or settling.elapsed() < 1200:
            return
        try:
            if transport_only:
                size = frame.size()
                require(
                    64
                    <= min(size.width(), size.height())
                    <= max(size.width(), size.height())
                    <= 4096,
                    "invalid_frame",
                )
                output.append((size.height(), size.width()))
            else:
                output.append(frame_pixels(frame))
        except Fault:
            return
        loop.quit()

    sink.videoFrameChanged.connect(receive)
    camera.errorOccurred.connect(loop.quit)
    try:
        timer.start(10000)
        settling.start()
        camera.start()
        if not output:
            loop.exec()
        require(output, "capture_timeout" if not timer.isActive() else "camera_unavailable")
        require(identifier in cameras(), "device_changed")
        return output[0]
    finally:
        timer.stop()
        camera.stop()
        sink.videoFrameChanged.disconnect(receive)
        session.setCamera(None)
        session.setVideoSink(None)


def decode_reader(raw):
    require(len(raw) >= 8, "invalid_scan")
    width, height = struct.unpack(">II", raw[:8])
    require(
        64 <= min(width, height) <= max(width, height) <= 4096 and len(raw) == width * height + 8,
        "invalid_scan",
    )
    return np.frombuffer(raw, dtype=np.uint8, offset=8).reshape(height, width)


class Live:
    def __init__(self, channel, identifier):
        self.source = Source(channel, identifier, "live")

    def capture(self):
        self.source.check()
        identifier = self.source.device
        if self.source.channel == "face":
            return Frame(self.source, take_photo(identifier))
        return Frame(self.source, decode_reader(call_reader(identifier)))
