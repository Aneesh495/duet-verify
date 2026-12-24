"""Local desktop console. Only quality and score summaries reach the display."""

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .adapters import Offline
from .domain import Consent, Fault, Mode, Request, require
from .keys import platform_keys
from .lab import Lab
from .live import Live, devices
from .model import GeometryModel
from .quality import MIN_QUALITY
from .synthetic import Geometry
from .vault import Vault

STYLE = """
QWidget { color: #1a3445; font-size: 14px; font-family: "Helvetica Neue", "DejaVu Sans"; }
QWidget#sheet { background: #edf2f1; }
QFrame#panel { background: white; border-radius: 14px; }
QLabel#brand { font-weight: 700; font-size: 29px; color: #102d3d; }
QLabel#heading { font-weight: 650; font-size: 19px; }
QLabel#note { color: #46606d; font-size: 13px; }
QLabel#status { background: #102e3d; color: #e9fffa; font-size: 22px;
                 font-weight: 600; padding: 16px; border-radius: 10px; }
QLineEdit, QComboBox, QSpinBox { border: 1px solid #c5d5d9; background: #f8fbfa;
                             border-radius: 6px; padding: 6px; min-height: 22px; }
QComboBox QAbstractItemView { background: white; selection-background-color: #126e70; }
QPushButton { color: #126164; background: #e5f3f0; padding: 10px;
              border: 1px solid #c2dcda; border-radius: 7px; font-weight: 600; }
QPushButton:hover { background: #cae8e3; }
QPushButton#primary { background: #116669; color: white; }
QPushButton#primary:hover { background: #0c5354; }
QPushButton#danger { color: #9a3732; background: #fff2ee; border-color: #eed1c9; }
QProgressBar { text-align: center; background: #e1eae9; border: none; border-radius: 5px;
               min-height: 10px; max-height: 10px; }
QProgressBar::chunk { background: #1b8880; border-radius: 5px; }
"""


def label(text, style="note"):
    widget = QLabel(text)
    widget.setObjectName(style)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    return widget


def panel():
    box = QFrame()
    box.setObjectName("panel")
    layout = QVBoxLayout(box)
    layout.setContentsMargins(22, 20, 22, 20)
    layout.setSpacing(12)
    return box, layout


def number(low, high, value):
    widget = QSpinBox()
    widget.setRange(low, high)
    widget.setValue(value)
    return widget


class ChannelView:
    def __init__(self, title):
        self.widget, layout = panel()
        layout.addWidget(label(title, "heading"))
        self.detail = label("Awaiting capture")
        layout.addWidget(self.detail)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        layout.addWidget(self.bar)
        self.score = label("")
        layout.addWidget(self.score)

    def update(self, quality=None, similarity=None):
        self.bar.setValue(round(quality["grade"] * 100) if quality else 0)
        detail = "Awaiting capture"
        if quality:
            detail = f"Quality {quality['grade']:.2f}   ·   {quality['reason'].replace('_', ' ')}"
        self.detail.setText(detail)
        self.score.setText(f"Cosine similarity {similarity:.3f}" if similarity is not None else "")


class Console(QMainWindow):
    def __init__(self, vault, model):
        super().__init__()
        self.vault, self.model = vault, model
        self.setWindowTitle("Duet Verify")
        self.resize(1030, 790)
        self.setStyleSheet(STYLE)
        sheet = QWidget()
        sheet.setObjectName("sheet")
        self.setCentralWidget(sheet)
        layout = QVBoxLayout(sheet)
        layout.setContentsMargins(26, 24, 26, 24)
        layout.setSpacing(18)
        header = QHBoxLayout()
        header.addWidget(label("Duet Verify", "brand"))
        header.addStretch()
        subtitle = label("One-to-one research   /   Local profiles")
        subtitle.setWordWrap(False)
        header.addWidget(subtitle)
        layout.addLayout(header)
        columns = QHBoxLayout()
        columns.setSpacing(18)
        layout.addLayout(columns)
        control, left = panel()
        columns.addWidget(control, 5)
        left.addWidget(label("Claim and capture", "heading"))
        self.claim = QLineEdit()
        self.claim.setPlaceholderText("Profile alias")
        self.claim.setMaxLength(41)
        self.mode = QComboBox()
        self.mode.addItems(["both", "face", "print"])
        self.source = QComboBox()
        self.source.addItems(["synthetic", "offline", "live"])
        self.subject, self.sample = number(0, 2**31 - 1, 17), number(0, 2**31 - 1, 0)
        self.condition = QComboBox()
        self.condition.addItems(["normal", "blank", "blur", "dim", "occlusion"])
        self.hours = number(1, 720, 24)
        self.form = QFormLayout()
        self.form.setVerticalSpacing(9)
        for caption, widget in (
            ("Claim", self.claim),
            ("Mode", self.mode),
            ("Source", self.source),
            ("Shape ID", self.subject),
            ("Sample", self.sample),
            ("Condition", self.condition),
            ("Retention (hours)", self.hours),
        ):
            self.form.addRow(caption, widget)
        self.devices = {}
        self.files = {}
        for channel in Mode.BOTH.channels:
            selector = QComboBox()
            self.devices[channel] = selector
            self.form.addRow(channel.title() + " device", selector)
            file = QPushButton("Choose image")
            file.clicked.connect(lambda checked=False, name=channel: self.pick(name))
            self.files[channel] = file
            self.form.addRow(channel.title() + " file", file)
        left.addLayout(self.form)
        self.single = QCheckBox("Allow single-channel checks after enrollment")
        self.evaluate = QCheckBox("Include this operation in evaluation")
        self.consent = QCheckBox("Participant consents to this operation")
        self.consent.setStyleSheet("font-weight: 600;")
        self.notice = label(
            "Enrollment stores encrypted templates until expiry or erasure. "
            "Raw images stay in memory. Evaluation is optional."
        )
        left.addWidget(self.notice)
        for field in (self.single, self.evaluate, self.consent):
            left.addWidget(field)
        left.addStretch()
        actions = QHBoxLayout()
        self.buttons = {}
        for command in ("Enroll", "Verify", "Erase"):
            button = QPushButton(command)
            button.setObjectName({"Verify": "primary", "Erase": "danger"}.get(command, ""))
            button.clicked.connect(lambda checked=False, name=command: self.perform(name))
            actions.addWidget(button)
            self.buttons[command] = button
        left.addLayout(actions)
        right = QVBoxLayout()
        right.setSpacing(14)
        columns.addLayout(right, 5)
        self.status = label("Ready", "status")
        self.result = label("Enter a claim and select a capture source.")
        self.policy = label("")
        right.addWidget(self.status)
        right.addWidget(self.result)
        self.views = {
            name: ChannelView(title)
            for name, title in (("face", "Portrait"), ("print", "Fingerprint"))
        }
        for view in self.views.values():
            right.addWidget(view.widget)
        detail, info = panel()
        info.addWidget(label("Decision policy", "heading"))
        info.addWidget(self.policy)
        info.addWidget(
            label(
                f"Minimum quality {MIN_QUALITY:.2f} per requested channel. "
                "Missing or rejected samples stop the comparison."
            )
        )
        right.addWidget(detail)
        right.addStretch()
        self.source.currentTextChanged.connect(self.change_source)
        self.mode.currentTextChanged.connect(self.set_scope)
        for field in (
            self.claim,
            self.subject,
            self.sample,
            self.hours,
            self.condition,
            self.single,
            self.evaluate,
        ):
            signal = (
                field.textChanged
                if isinstance(field, QLineEdit)
                else field.valueChanged
                if isinstance(field, QSpinBox)
                else field.currentTextChanged
                if isinstance(field, QComboBox)
                else field.toggled
            )
            signal.connect(self.reset)
        for selector in self.devices.values():
            selector.currentIndexChanged.connect(self.reset)
        self.change_source()

    def reset(self):
        self.consent.setChecked(False)
        self.status.setText("Ready")
        self.result.setText("Confirm consent before enrollment or verification.")
        for view in self.views.values():
            view.update()

    def set_scope(self):
        mode = Mode(self.mode.currentText())
        source = self.source.currentText()
        for name in Mode.BOTH.channels:
            self.form.setRowVisible(
                self.devices[name], source != "synthetic" and name in mode.channels
            )
            self.form.setRowVisible(self.files[name], source == "offline" and name in mode.channels)
        self.single.setVisible(mode == Mode.BOTH)
        if mode != Mode.BOTH:
            self.single.setChecked(False)
        self.reset()

    def change_source(self):
        source = self.source.currentText()
        for widget in (self.subject, self.sample, self.condition):
            self.form.setRowVisible(widget, source == "synthetic")
        listing = devices() if source == "live" else {}
        for channel, selector in self.devices.items():
            selector.clear()
            if source == "offline":
                selector.setEditable(True)
                selector.setEditText("")
                selector.lineEdit().setPlaceholderText("Enter device ID")
                selector.lineEdit().textChanged.connect(self.reset)
            else:
                selector.setEditable(False)
                selector.addItem("Select device", None)
                for identifier, name in listing.get(channel, {}).items():
                    selector.addItem(name, identifier)
            self.files[channel].setText("Choose image")
            self.files[channel].setProperty("path", None)
        self.policy.setText(
            "Synthetic calibration, seed 17. Scores describe shapes only."
            if source == "synthetic"
            else "Uncalibrated source. Report cosine similarity and abstain."
        )
        self.set_scope()

    def pick(self, name):
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose a consented capture", "", "Images (*.png *.jpg *.pgm)"
        )
        if path:
            self.files[name].setProperty("path", path)
            self.files[name].setText("Image selected")
            self.reset()

    def sensors(self, mode):
        source = self.source.currentText()
        result = {}
        for name in mode.channels:
            selector = self.devices[name]
            if source == "synthetic":
                result[name] = Geometry(
                    name,
                    self.subject.value(),
                    self.sample.value(),
                    condition=self.condition.currentText(),
                )
            elif source == "live" and selector.currentData():
                result[name] = Live(name, selector.currentData())
            elif source == "offline":
                path = self.files[name].property("path")
                if path:
                    result[name] = Offline(name, selector.currentText(), path)
        return result

    def perform(self, command):
        claim, mode = self.claim.text(), Mode(self.mode.currentText())
        accepted, evaluate = self.consent.isChecked(), self.evaluate.isChecked()
        self.reset()
        if (
            command == "Erase"
            and QMessageBox.question(
                self,
                "Revoke consent",
                f"Erase profile {claim} and retire its key?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        self.centralWidget().setEnabled(False)
        try:
            if command != "Erase":
                require(accepted, "consent_required")
            with self.vault.session() as vault:
                lab = Lab(vault, self.model)
                if command == "Enroll":
                    consent = Consent(
                        claim, mode, accepted, self.hours.value(), evaluate, self.single.isChecked()
                    )
                    result = lab.enroll(consent, self.sensors(mode))
                elif command == "Verify":
                    result = lab.verify(
                        Request(claim, mode, accepted, evaluate), self.sensors(mode)
                    )
                else:
                    result = lab.erase(claim)
            self.show_result(result)
        except Fault as error:
            self.status.setText("Stopped")
            self.result.setText(error.code.replace("_", " ").capitalize())
        except (OSError, ValueError, RuntimeError) as error:
            self.status.setText("Stopped")
            self.result.setText("Operation failed: " + type(error).__name__)
        finally:
            self.centralWidget().setEnabled(True)

    def show_result(self, result):
        self.status.setText(result["outcome"].capitalize())
        detail = result.get("reason", "").replace("_", " ").capitalize()
        if "expires" in result:
            detail = "Expires " + datetime.fromtimestamp(result["expires"]).strftime(
                "%d %b %Y %H:%M"
            )
        if "score" in result:
            detail = f"Score {result['score']:.3f}   ·   Threshold {result['threshold']:.3f}"
        if result["outcome"] == "erased":
            detail = "Profile removed and key retired."
        self.result.setText(detail)
        for name, view in self.views.items():
            view.update(
                result.get("quality", {}).get(name), result.get("similarities", {}).get(name)
            )


def start(app, root):
    window = Console(Vault(platform_keys(), root), GeometryModel())
    window.show()
    app.exec()
    return {"outcome": "closed"}
