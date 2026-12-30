"""Exercise a full release lookup and a continuation across a new Note. Dispatch stays off."""
from . import model_flat, model_fresh_release, model_serial, model_window
from .probe import require
from .protocol import check_receipt

A = model_window.A
MODEL = model_fresh_release.FreshRelease(A, model_window.MODEL.cutoff)
READS = ("ModelHistory", "ReleaseHistory")


def fixture(run, keys, *, recorded=False):
    install = MODEL.install
    if recorded:
        from .model_recorded import Recorded
        install = Recorded(A, MODEL.cutoff).install
    return model_serial.fixture(run, keys, MODEL, (
        '["ModelHistory", target]',
        '["ReleaseHistory", "Before", anchor]',
        '["ReleaseHistory", "Continue", minimum, cursor]',
    ), install=install)


def exercise(run, seed, batch):
    # Check both installations against the original suffix-based table.
    script = model_serial.Script(run, seed, batch, MODEL, READS)
    issue = script.issue

    def question():
        n = model_flat.pack(script.state[0][2][1])
        _, event = issue("agent", ["Event", n, script.repair, "query-send"], "Hear")
        _, step = issue("agent", ["Step"], "Ask")
        return event, step

    # A simulated loss and one exact owner decision. No 402 is needed,
    # so this script does not assume any minimum interval between blocks.
    event, step = question()
    start, request, after = script.claim()
    report = model_flat.report(receipt=after["receipt"], read=after["read"], run=run, client=A,
                               request=request, status=None, data=None)
    _, missing = issue(A, report, "ModelReported")
    command = ["SupersedeModel", report[1], event, step, script.repair, start, missing, "owner"]
    _, owner = issue("owner", command, "Superseded")
    _, wake = issue("agent", ["ResumeModel", event, step, start, missing, owner], "Ask")
    original = [1, step, start]
    successor, _, confirm = script.hold(2, event, wake)

    def finish(statement):
        issue("owner", statement, "Recorded")
        prompt, _ = issue("agent", ["Step"], "Ask")
        issue("helper", ["Answer", prompt["effect"][1], ["Rests"]], "Pause")

    def before(target):
        reply, read = issue("runner", ["ModelHistory", []], "ModelHistory")
        head = model_flat.recover(receipt=reply, read=read, run=run, target=[])
        pin = [head["position"], *head["key"]]
        require(pin == target, "unexpected model head")
        page, _ = issue("runner", ["ReleaseHistory", "Before", pin], "ReleaseHistory")
        return page["details"][1]

    # The Note at 7, four intervening deliveries and the released pair
    # use seven private lookups. At 8 the fifth intervening delivery
    # fills the page. Append one more Note before following the cursor.
    finish(confirm)
    for position in range(3, 8):
        target, _, confirm = script.hold(position, *question())
        finish(confirm)
    tag, path, pair = before(target)
    require(tag == "Via" and [row[0][0] for row in path] == [6, 5, 4, 3]
            and pair[1] == original and pair[2] == 7 and pair[5][0] == owner
            and pair[7][0] == "Archived" and pair[7][1] == wake and pair[7][2][2][1] == successor[2],
            "missing original release")
    eighth, _, confirm = script.hold(8, *question())
    finish(confirm)
    tag, _, count, path = before(eighth)
    require(tag == "TooFar" and count == 8 and [row[0][0] for row in path] == [7, 6, 5, 4, 3],
            "unexpected page boundary")
    cursor = path[-1][0]
    _, _, confirm = script.hold(9, *question())
    finish(confirm)
    reply, _ = issue("runner", ["ReleaseHistory", "Continue", count, cursor], "ReleaseHistory")
    found = reply["details"][1]
    require(found and found[2] == 9, "missing continuation after append")
    # The clock and count can advance. Neither historical attempt can change.
    check_receipt({"pair": found}, {"pair": [found[0], original, 9, *pair[3:]]})
    return dict(heights=script.heights, targets=[original, successor], owner=owner, cursor=cursor)
