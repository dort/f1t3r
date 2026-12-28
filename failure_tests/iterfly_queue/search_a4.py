"""Ask 4: what a replacement may do from Inspect after the winning submitter disappears."""
from dataclasses import replace
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from rholang import turns, turn_worker, helpers
from rholang.effects import Held
RUN = "ab" * 16

s0 = turns.State()
ready, _ = s0.predict("agent", s0.call("Hear", body="open_tasks"), "offer")
start = ready.call("Start", ref="offer", body="model")
for order in (("q1", "q2"), ("q2", "q1")):
    st = ready; kinds = []
    for d in order:
        st, k = st.predict("helper", start, d); kinds.append(k)
    print("two Starts", order, "->", kinds, "recorded claim", st.model_start)
won, _ = ready.predict("helper", start, "q1")
view = won.receipt(RUN, "Observed", "inspect1")

def outcome(v, root):
    try: return ("proposal", turn_worker.propose(v, root))
    except Held as e: return ("held", str(e))

def exits(state):
    """Every command of the reference that changes the state from here."""
    out = []
    refs = ["", state.request, state.model_start, state.action, state.send_start, "lost"]
    for role, op in product(("agent", "helper", "owner"), ("Hear", "Queue", "AddD", "Rollback", "Start", "Unknown", "Answer", "Finish")):
        for target, ref, claim, body in product(turns.packages(), refs, refs, ("", "model", "send.0", "open_tasks", "SUCCESS")):
            nxt, kind = state.predict(role, state.call(op, target=target, ref=ref, claim=claim, body=body), "new")
            if kind != "Ignored": out.append((role, op, kind, nxt.phase))
    return sorted(set(out))

with TemporaryDirectory() as tmp:
    root = Path(tmp)
    print("replacement, Start settled, no outcome record:", outcome(view, root))
    print("exits from waiting:", exits(won))
    held, k = won.predict("owner", won.call("Unknown", ref=won.request, claim=won.model_start, body="model"), "u")
    hv = held.receipt(RUN, "Observed", "inspect2")
    print("after owner Unknown:", k, held.phase, "| replacement:", outcome(hv, root))
    print("exits from model-held:", exits(held))
    # a second Start by the replacement, or an Answer naming the losing claim
    print("replacement Start again:", held.predict("helper", start, "q3")[1], "| Answer with losing claim:",
          won.predict("helper", won.call("Answer", ref="offer", claim="q2", body="open_tasks"), "a")[1])
    # the controller itself does not ask for evidence
    print("controller accepts Answer built from Inspect alone:",
          held.predict("helper", held.call("Answer", ref=held.request, claim=held.model_start, body="open_tasks"), "a")[1])
    # does the absence of a record ever release the offer? repeat the read many times
    print("100 further reads all hold:", all(outcome(held.receipt(RUN, "Observed", f"r{i}"), root)[0] == "held" for i in range(100)))

# double dispatch: the same Started reply handed to two processes
sr = turns.State(phase="send-ready", request="r", model_start="m", action="s", ids=["A"])
before = sr.receipt(RUN, "Observed", "before")
after = replace(sr, phase="sending", send_start="winner")
grant, later = after.receipt(RUN, "Started", "winner"), after.receipt(RUN, "Observed", "after")
def go(root):
    ch = Mock(); ch.recv.return_value = (grant, later)
    try:
        turn_worker.worker(ch, before, root, None, None)
        first = ch.send.call_args_list[0][0][0]
        return "dispatched" if first[0] == "proposal" else f"held: {first[1]}"
    except Held as e: return "held: " + str(e)
    except ValueError as e: return "refused: " + str(e)
with TemporaryDirectory() as a, TemporaryDirectory() as b:
    print("same Started reply, shared outcome directory:", go(Path(a)), "/", go(Path(a)),
          "| deliveries", len(helpers.read(Path(a) / "0-inbox.jsonl")))
with TemporaryDirectory() as a, TemporaryDirectory() as b:
    print("same Started reply, separate directories:", go(Path(a)), "/", go(Path(b)),
          "| deliveries", len(helpers.read(Path(a) / "0-inbox.jsonl")) + len(helpers.read(Path(b) / "0-inbox.jsonl")))
with TemporaryDirectory() as a:
    lost = replace(sr, phase="sending", send_start="winner").receipt(RUN, "Ignored", "loser")
    ch = Mock(); ch.recv.return_value = (lost, later)
    try: turn_worker.worker(ch, before, Path(a), None, None); print("loser dispatched")
    except ValueError as e: print("loser's own reply (Ignored):", e, "| deliveries", int((Path(a) / "0-inbox.jsonl").exists()))

# both processes read the offer before either writes: the check for an existing record is not locked
import threading
with TemporaryDirectory() as a:
    gate = threading.Barrier(2); res = []
    def racer():
        ch = Mock(); ch.recv.side_effect = lambda: (gate.wait(), (grant, later))[1]
        try: turn_worker.worker(ch, before, Path(a), None, None); res.append("dispatched")
        except Held as e: res.append("held: " + str(e))
    ts = [threading.Thread(target=racer) for _ in range(2)]
    [t.start() for t in ts]; [t.join() for t in ts]
    print("same reply, shared directory, both past the first check:", res, "| deliveries", len(helpers.read(Path(a) / "0-inbox.jsonl")))
