"""Run the ordinary operator commands against a disposable synthetic vault."""

from .domain import Consent, Fault, Mode, Request
from .keys import EphemeralKeys
from .lab import Lab
from .model import GeometryModel
from .synthetic import Geometry
from .vault import Vault


def sensors(sample, condition="normal", subject=17):
    return {
        "face": Geometry("face", subject, sample, condition=condition),
        "print": Geometry("print", subject, sample),
    }


def demo(model=None):
    keys = EphemeralKeys()
    with Vault(keys, clock=lambda: 1800000000).session() as vault:
        lab = Lab(vault, model or GeometryModel())
        consent = Consent("demo", Mode.BOTH, True, evaluate=True, single=True)
        request = Request("demo", Mode.BOTH, True, evaluate=True)
        steps = [
            lab.enroll(consent, sensors(0)),
            lab.verify(request, sensors(1)),
            lab.verify(request, sensors(2, "blank")),
            lab.verify(request, {"face": sensors(3)["face"]}),
            lab.erase("demo"),
        ]
        try:
            lab.verify(request, sensors(4))
        except Fault as error:
            steps.append({"outcome": error.code})
        return {
            "schema": 1,
            "source": "synthetic",
            "model": lab.model.name,
            "steps": steps,
            "remaining_keys": len(keys.keys),
        }
