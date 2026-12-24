from PySide6.QtWidgets import QApplication, QMessageBox

from duet.desktop import Console
from duet.keys import EphemeralKeys
from duet.model import GeometryModel
from duet.vault import Vault


def test_desktop_cycle(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    keys = EphemeralKeys()
    console = Console(Vault(keys, tmp_path), GeometryModel())
    console.show()
    app.processEvents()
    console.claim.setText("preview")
    console.buttons["Enroll"].click()
    assert console.status.text() == "Stopped"
    console.consent.setChecked(True)
    console.buttons["Enroll"].click()
    assert console.status.text() == "Enrolled"
    assert not console.consent.isChecked()
    console.sample.setValue(1)
    console.consent.setChecked(True)
    console.buttons["Verify"].click()
    assert console.status.text() == "Match"
    assert "Threshold" in console.result.text()
    console.condition.setCurrentText("blank")
    console.consent.setChecked(True)
    console.buttons["Verify"].click()
    assert console.status.text() == "Abstain"
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    console.buttons["Erase"].click()
    assert console.status.text() == "Erased"
    assert not keys.keys
    console.consent.setChecked(True)
    console.buttons["Verify"].click()
    assert console.result.text() == "Unknown claim"
    console.source.setCurrentText("offline")
    assert console.files["face"].isVisible()
    console.mode.setCurrentText("face")
    assert not console.files["print"].isVisible()
    console.close()
