"""Serial ReleaseRefusal reads after a buffered turn. No dispatch or external responses."""
import json

from . import (model_claim, model_flat, model_fresh_outcome, model_fresh_release_worker as worker,
               model_outage, model_release_refusal, model_serial, model_transcript_worker, model_window)
from .probe import require


A = model_window.A
MODEL = model_release_refusal.ReleaseRefusal(A, model_window.MODEL.cutoff)
READS = ("ModelClaim", "ReleaseHistory")


def fixture(run, keys):
    return model_serial.fixture(run, keys, MODEL, (
        '["ModelClaim", buffer, pause]', '["ModelClaim", target]',
        '["ReleaseHistory", []]', '["ReleaseHistory", target]',
    ))


def exercise(run, seed, batch, outcome):
    script = model_serial.Script(run, seed, batch, MODEL, READS)
    issue = script.issue

    def question():
        counter = model_flat.pack(script.state[0][2][1])
        _, event = issue("agent", ["Event", counter, script.repair, "query-send"], "Hear")
        _, step = issue("agent", ["Step"], "Ask")
        return event, step

    def finish(confirm):
        issue("owner", confirm, "Recorded")
        prompt, _ = issue("agent", ["Step"], "Ask")
        _, pause = issue("helper", ["Answer", prompt["effect"][1], ["Rests"]], "Pause")
        return pause

    # The buffer belongs to the first delivery hold. The Pause used
    # for discovery must be the one after the second confirmation.
    _, held, confirm = script.hold(1, *question())
    _, buffer = issue("agent", ["Buffer", held, "query-send"], "Buffered")
    finish(confirm)
    issue("agent", ["Resume", [held, buffer, "query-send"]], "Hear")
    _, asked = issue("agent", ["Step"], "Ask")
    _, _, confirm = script.hold(2, buffer, asked)
    pause = finish(confirm)

    event, step = question()
    start, first, after = script.claim()
    reply, read = issue("runner", ["ModelClaim", buffer, pause], "ModelClaim")
    match reply["details"][1]:
        case ["Unreported", _, _, _, [_, 1, 2, [discovered, _], []], _]:
            grant = model_claim.recover(reply, run, read, discovered)
        case _:
            raise ValueError("missing first grant")
    require(grant["key"] == [step, start] and grant["event"] == event and grant["spent"] == 1
            and grant["request_body"] == first["payload"].hex(), "wrong first grant")
    report = model_flat.report(receipt=after["receipt"], read=after["read"], run=run, client=A,
                               request=first, status=None, data=None)
    _, lost = issue(A, report, "ModelReported")
    reply, read = issue("runner", ["ModelClaim", []], "ModelClaim")
    match reply["details"][1]:
        case ["Held", _, _, ["Recorded", _, _, _, [discovered, _, _, _]], _]:
            hold, *_, late, _ = model_fresh_outcome.recorded(reply, run, read, discovered)
        case _:
            raise ValueError("missing first hold")
    require(hold["key"] == grant["key"] and hold["writer"] == lost and late is None
            and hold["request_body"] == grant["request_body"], "different first hold")

    command = ["SupersedeModel", ["Number", hold["number"]], hold["event"], hold["key"][0],
               hold["repair"], hold["key"][1], hold["writer"], "owner"]
    _, owner = issue("owner", command, "Superseded")

    def observe(target):
        reply, read = issue("runner", ["ReleaseHistory", target], "ReleaseHistory")
        old, decision, late, phase = worker.released(reply, run, read, target)
        require(old["key"] == grant["key"] and old["request_body"] == grant["request_body"]
                and decision[0] == owner and not late, "unrelated release")
        _, current, proposal = worker.successor(run, read, old, decision, phase, reply["details"][1][0])
        require(bool(proposal) == (target == "Released"), "unexpected wake authority")
        return current, proposal

    _, wake = observe("Released")
    _, resumed = issue("agent", wake, "Ask")
    require(observe("Ask") == (None, []), "wake spent the second unit")
    winner, second, after = script.claim()
    key = [resumed, winner]

    def verify(target):
        current, _ = observe(target)
        require(current["key"] == key and current["request_body"] == second["payload"].hex(),
                "different second grant")
        return current

    verify("Ask")
    if outcome == "Noted":
        data = json.dumps(model_transcript_worker.response(winner)).encode()
        answer = model_flat.answer(receipt=after["receipt"], run=run, read=after["read"], client=A,
                                   status=200, data=data)
        noted, note = issue(A, answer, "Note")
        offer = noted["state"][2][1]
        found = verify("Noted")
        require(found["answer"] == note and found["value"] == ["Ids", ["A", "C"]]
                and found["status"] == ["Offered"], "unexpected successor Note")
        _, send = issue("helper", ["Start", offer], "Started")
        _, hold = issue("owner", ["Unknown", offer, send], "Held")
        require(verify("Noted")["status"] == ["Held", send, hold], "missing delivery hold")
        _, decision = issue("owner", ["Confirm", hold, [["Accepted", run, offer, send]]], "Recorded")
        _, following = issue("agent", ["Step"], "Ask")
        found = verify("Noted")
        require(found["status"] == ["OwnerConfirmed", send, hold, decision]
                and found["following"][2] == following and found["destination"] == "Unknown",
                "missing confirmation or following Step")
    else:
        require(outcome in ("Reported", "Refused"), "unknown successor report")
        status, data = (402, bytes.fromhex(model_outage.REFUSED[2])) if outcome == "Refused" else (None, None)
        report = model_flat.report(receipt=after["receipt"], read=after["read"], run=run, client=A,
                                   request=second, status=status, data=data)
        _, writer = issue(A, report, "ModelReported")
        found = verify([] if status else "NoReply")
        require(found["report"] == writer, "missing second report")
    return dict(heights=script.heights, grants=[grant["key"], key], owner=owner, outcome=outcome,
                request_bytes=[len(first["payload"]), len(second["payload"])])
