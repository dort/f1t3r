"""Ask 5: a Hear before each review completes. Reference controller plus the fixture's slot book."""
import json
from rholang import gslt, evidence, learn, recover
from rholang.test_trial_collection import TrialFixture
from rholang.test_activation_race import RUN, URI
from rholang.activation_race import OPEN

fx = TrialFixture(); fx.batch = 2; n = [0]
def send(role, signal):
    n[0] += 1
    return fx.reply(dict(role=role, term=gslt.Call(signal).term(RUN, URI)), f"{n[0]:0128x}")

def turn(i):
    assert send("agent", ["Event", f"note.{i}"])["kind"] == "Hear"
    ask = send("agent", ["Step"]); assert ask["kind"] == "Ask"
    assert send("helper", ["Answer", ask["effect"][1], ["Rests"]])["kind"] == "Pause"

def loop(rounds, trials_before_hear, report=False):
    turns = lost = reviews = done = 0
    for i in range(rounds):
        r = send("agent", ["Propose", "genesis", "Open", OPEN]); assert r["kind"] == "Reviewed", r["kind"]
        ticket = r["state"][2][0]; reviews += 1
        for mode in learn.MODES[:trials_before_hear]:
            assert send("runner", ["Trial", ticket, mode])["kind"] in ("Stored", "Complete")
        held = len(fx.slots)
        turn(i); turns += 1
        after = send("runner", ["Trials"])["details"][1]
        late = send("runner", ["Trial", ticket, "Replace"])["kind"]
        dec = send("owner", ["Decide", ticket, "Replace"])["kind"]
        lost += held
        assert after == [] and fx.slots == {} and late == "Ignored" and dec == "Ignored"
        done += len(fx.state[1])
    return dict(rounds=rounds, turns_completed=turns, reviews_opened=reviews, rules_adopted=done,
                trials_finished_then_discarded=lost, per_review=trials_before_hear)
for k in (1, 2, 3):
    print(loop(25, k))
print("commands used:", n[0], "| final progress", fx.state[2], "| active", fx.state[1])

# what survives one Hear, by stage of the review (evidence.transition)
facts = gslt.initial()
rev = evidence.transition([facts, [], []], "agent", ["Propose", "genesis", "Open", OPEN], "t1")[1]
record = [evidence.BUILD, evidence.SUITE, OPEN, [], learn.query(facts, OPEN, "Open"), evidence.counts(13, 6)]
k, compared, *_ = evidence.transition(rev, "runner", ["Report", rev, record], "rep")
k2, auth, *_ = evidence.transition(compared, "owner", ["Decide", "t1", "Replace", "rep", OPEN], "dec")
for name, st in (("Reviewed", rev), (k, compared), (k2, auth)):
    kind, after, *_ = evidence.transition(st, "agent", ["Event", "x"], "h")
    print(f"Hear at {name}: {kind}, progress afterwards {after[2]}")
learning = evidence.transition([facts, [], []], "agent", ["Propose", "genesis", "Open", OPEN[:1]], "p")
kind, after, *_ = evidence.transition(learning[1], "agent", ["Event", "x"], "h")
print(f"Hear while Learning ({learning[0]}): {kind}, progress afterwards {after[2]}")
k, adopted, *_ = evidence.transition(auth, "runner", ["Activate", "dec", evidence.BUILD, []], "act")
kind, after, *_ = evidence.transition(adopted, "agent", ["Event", "x"], "h")
print(f"Hear after {k}: {kind}, active rules kept {len(after[1])}, progress {after[2]}")
