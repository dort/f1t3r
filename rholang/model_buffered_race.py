"""Serial Following fixture for the four-slot race host. No external dispatch."""

from . import model_flat, model_following, model_serial, model_window
from .probe import require

MODEL = model_following.Following(model_window.A, model_window.MODEL.cutoff)
READS = ("DeliveryStatus", "BufferedTurn")


def fixture(run, keys):
    return model_serial.fixture(run, keys, MODEL, ('["BufferedTurn", target, expected]', '["DeliveryStatus", target]'))


def exercise(run, seed, batch):
    script = model_serial.Script(run, seed, batch, MODEL, READS)
    issue = script.issue
    _, event = issue("agent", ["Event", model_flat.pack(seed[0][2][1]), seed[1][1], "query-send"], "Hear")
    _, first = issue("agent", ["Step"], "Ask")
    old, held, confirm = script.hold(1, event, first)
    _, buffer = issue("agent", ["Buffer", held, "query-send"], "Buffered")
    issue("owner", confirm, "Recorded")
    prompt, _ = issue("agent", ["Step"], "Ask")
    issue("helper", ["Answer", prompt["effect"][1], ["Rests"]], "Pause")
    issue("agent", ["Resume", [held, buffer, "query-send"]], "Hear")
    _, second = issue("agent", ["Step"], "Ask")
    new, _, confirm = script.hold(2, buffer, second)
    _, decision = issue("owner", confirm, "Recorded")
    _, following = issue("agent", ["Step"], "Ask")
    step_height = script.heights[-1][2]

    status, _ = issue("runner", ["DeliveryStatus", new], "DeliveryStatus")
    right, _ = issue("runner", ["BufferedTurn", old, buffer], "BufferedTurn")
    wrong, _ = issue("runner", ["BufferedTurn", old, event], "BufferedTurn")
    phase = status["details"][1][-1]
    trail = right["details"][1][1]
    require(phase[0] == "OwnerConfirmed" and phase[-1] == decision
            and trail[2] == ["Ask", *phase[1:], following, step_height]
            and wrong["details"][1] == ["Displaced", old, event, buffer], "missing buffered evidence")
    return dict(heights=script.heights, targets=[old, new], buffer=buffer, following=following)
