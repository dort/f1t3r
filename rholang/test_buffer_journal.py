"""Compare the two rendered Buffer trackers with the outer controller, including bypasses."""
import ast
import json
import re
import unittest

from . import check_replies, evidence, model_buffered_turn as turn, model_flat, model_repair_race
from . import model_spend_route_after as latest, model_spend_route_asked_race as script
from .probe import require
from .test_activation_race import RUN
from .test_model_past_repair import issue


class Inventory(check_replies.Processes):
    """Collect command results at the six-field sends, including indirect resolutions."""
    def __init__(self, source):
        super().__init__(source)
        self.results = set()
        self.direct = set()

    def check_values(self, channel, args, *, delivery):
        super().check_values(channel, args, delivery=delivery)
        if channel == "reply":
            # Reads and the separate delivery Start reply without entering the tracker.
            tag, = re.findall(r'"kind":("[^"]+"|kind)', args[0])
            if tag != "kind":
                self.direct.add(json.loads(tag))
        if channel == "putResolution":
            self.results.add(json.loads(args[2]))
        elif channel not in self.signatures and len(args) == 6:
            if args[0] == "kind":
                require(self.name in ("bufferStep", "packageStep", "putResolution"), "unknown forwarded kind")
            elif args[0] == "step.nth(0)":
                require(self.name == "taskStep", "unknown rewrite result")
                self.results.add("Note")  # invokeTask completes the tool wait.
            else:
                self.results.add(json.loads(args[0]))


def bind(pattern, value, env):
    match pattern:
        case ast.Constant(value=literal):
            return value == literal
        case ast.Name(id=name):
            if name != "_":
                require(name not in env, "repeated tracker binder")
                env[name] = value
            return True
        case ast.List(elts=items):
            if not isinstance(value, list):
                return False
            if items and isinstance(items[-1], ast.Starred):
                *items, tail = items
                if len(value) < len(items) or not bind(tail.value, value[len(items):], env):
                    return False
                value = value[:len(items)]
            return len(items) == len(value) and all(bind(p, x, env) for p, x in zip(items, value))
    raise ValueError(ast.dump(pattern))


def read(node, env):
    """Only the ground operations and guards used by the trackers and replay checks."""
    match node:
        case ast.Constant(value=value):
            return value
        case ast.Name(id=name):
            return env[name]
        case ast.List(elts=items):
            return [read(item, env) for item in items]
        case ast.Call(func=ast.Attribute(value=obj, attr="nth"), args=[index], keywords=[]):
            return read(obj, env)[read(index, env)]
        case ast.Call(func=ast.Attribute(value=obj, attr="length"), args=[], keywords=[]):
            return len(read(obj, env))
        case ast.Call(func=ast.Attribute(value=obj, attr="slice"), args=[start, end], keywords=[]):
            return read(obj, env)[read(start, env):read(end, env)]
        case ast.Call(func=ast.Attribute(value=obj, attr="set"), args=[key, value], keywords=[]):
            return {**read(obj, env), read(key, env): read(value, env)}
        case ast.Call(func=ast.Attribute(value=obj, attr="contains"), args=[key], keywords=[]):
            return read(key, env) in read(obj, env)
        case ast.UnaryOp(op=ast.Not(), operand=value):
            return not read(value, env)
        case ast.BinOp(left=a, op=ast.Add(), right=b):
            return read(a, env) + read(b, env)
        case ast.BinOp(left=a, op=ast.Sub(), right=b):
            return read(a, env) - read(b, env)
        case ast.Compare(left=a, ops=[op], comparators=[b]):
            left, right = read(a, env), read(b, env)
            if isinstance(op, ast.Eq):
                return left == right
            if isinstance(op, ast.NotEq):
                return left != right
            if isinstance(op, ast.Lt):
                return left < right
            if isinstance(op, ast.Gt):
                return left > right
        case ast.BoolOp(op=ast.Or(), values=values):
            return any(read(v, env) for v in values)
        case ast.BoolOp(op=ast.And(), values=values):
            return all(read(v, env) for v in values)
    raise ValueError(ast.dump(node))


class Trackers(check_replies.Processes):
    """Parse match, if and single sends only. No process scheduling or node semantics."""
    def __init__(self, source):
        super().__init__(source)
        self.contracts = {}
        for name in ("trackBuffer", "trackFollowing"):
            self.pos, = (i + 2 for i, token in enumerate(self.tokens)
                         if token == "contract" and self.tokens[i + 1] == name)
            self.take("(")
            *params, out = self.arguments(")")
            require(out == "out", "unexpected tracker continuation")
            self.take("=")
            self.contracts[name] = ([p.removeprefix("@") for p in params], self.action())
            self.take("|")

    def expression(self, *stops):
        start = self.pos
        self.until(stops)
        text = " ".join(self.tokens[start:self.pos])
        text = text.replace("= =", "==").replace("+ +", "+").replace(". . .", ", *")
        return ast.parse(text, mode="eval").body

    def action(self, output="out"):
        token = self.take()
        if token == "{":
            body = self.action(output)
            self.take("}")
            return body
        if token == "match":
            term = self.expression("{")
            self.take("{")
            arms = []
            while self.tokens[self.pos] != "}":
                pattern = self.expression("=>")
                self.take("=>")
                arms.append((pattern, self.action(output)))
            self.take("}")
            return token, term, arms
        if token == "if":
            guard = self.expression("{")
            yes = self.action(output)
            self.take("else")
            return token, guard, (yes, self.action(output))
        require(token in (output, "trackBuffer"), "unexpected tracker send")
        self.take("!")
        self.take("(")
        args = [self.expression(",", ")")]
        while self.take() == ",":
            if self.tokens[self.pos] == "*":
                require(token == "trackBuffer", "unexpected continuation")
                self.take("*")
                self.take("out")
                self.take(")")
                return token, args, None
            args.append(self.expression(",", ")"))
        require(token == output and len(args) == 1, "unexpected tracker reply")
        return "out", args[0], None

    def run(self, name, *args):
        params, action = self.contracts[name]
        return self.evaluate(action, dict(zip(params, args, strict=True)))

    def evaluate(self, action, env):
        """Evaluate a parsed match with the supplied enclosing bindings."""
        while True:
            tag, term, branches = action
            if tag == "match":
                value = read(term, env)
                for pattern, arm in branches:
                    local = env.copy()
                    if bind(pattern, value, local):
                        action, env = arm, local
                        break
                else:
                    raise ValueError("unmatched tracker input")
            elif tag == "if":
                action = branches[0 if read(term, env) else 1]
            elif tag == "out":
                return read(term, env)
            else:
                return self.run(tag, *(read(n, env) for n in term))


# A value here is the precondition missing at every unfinished prefix.
UNREACHABLE = {
    "Buffered": "needs a bare Held job, already wrapped at row one",
    "Held": "needs a Started delivery",
    "Started": "needs an open offer, and delivery Start bypasses the tracker",
    "Added": "needs Rest with no job",
    "Restored": "the only Rest is waiting for Resume",
    "Proposed": "needs a Lesson",
    "Revise": "needs a Testing job",
    "Compared": "needs a Testing job",
    "Reported": "needs a Publication",
    "Adopted": "needs a pending comparison at Rest",
    "Kept": "closes a pending comparison at Rest even though the base stays fixed",
    "ModelStarted": "the routed Ask completes row six before Start",
    "ModelReported": "needs a claimed ModelJob",
    "Superseded": "needs a live NoReply job",
}
UNCHANGED = {"Ignored", "Recalled", "LateAnswer"}
ADVANCES = {1: {"Recorded"}, 2: {"Ask"}, 3: {"Pause", "Note"}, 4: {"Hear"},
            5: {"Ask"}, 6: {"Note", "Pause"}}


class Commands(script.Prefix):
    """Save one actual command of each kind from the lessons and the released turns."""
    def issue(self, actor, signal, expected):
        if expected == "Adopted":
            keep = [*signal[:-1], "Keep"]
            kind, after, _, _ = issue(self.controller, self.state, actor, keep, "kept", 1500)
            require(kind == "Kept" and after[2] == [] and self.state[2], "Keep did not close the job")
            self.examples[kind] = actor, keep
        result = super().issue(actor, signal, expected)
        if expected == "ModelStarted":
            signal = [*signal[:4], self.verdicts[-1][4]]
        if expected != "QueryAttempt":
            self.examples[expected] = actor, signal
        return result


class JournalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = latest.MODEL
        keys = script.SLOTS["ModelSpendRouteAsked"]
        cls.source = cls.model.install(RUN, model_repair_race.role_keys(evidence.KEYS, keys), preferred=script.A)
        cls.tracker = Trackers(cls.source)
        # The host copy and the latest descendant must still exercise the same trackers.
        source, seed = model_repair_race.initial_copy(RUN, evidence.KEYS, keys, script.MODEL)
        for name in ("trackBuffer", "trackFollowing"):
            anchor = "contract " + name + "("
            if source.split(anchor)[1].split("contract ")[0] != cls.source.split(anchor)[1].split("contract ")[0]:
                raise AssertionError(f"different {name} on the host copy")
        prefix = Commands(RUN, seed, controller=cls.model)
        prefix.examples = {}
        cls.hold, offer, send = prefix.hold_41()
        cls.confirm = ["Confirm", cls.hold, [["Accepted", RUN, offer, send]]]
        cls.held = prefix.state
        cls.examples = dict(prefix.examples, Buffered=("agent", ["Buffer", cls.hold, "query-send"]),
                            Recalled=("owner", next(iter(cls.held[3].values()))[0]),
                            LateAnswer=(script.A, script.late_command(cls.held)),
                            Ignored=("helper", ["Step"]), Recorded=("owner", cls.confirm),
                            Restored=("owner", ["Rollback", cls.held[1][1]]),
                            Added=("agent", ["AddD", cls.held[1][1]]))

    def compare(self, state, role, command, writer, at):
        kind, after, _, details = issue(self.model, state, role, command, writer, at)
        # entry feeds the tracker before sealPast replaces the rows and details.
        facts = after[0]
        if kind == "Pause":
            facts = [*facts[:3], ["Past", details[1]], facts[4]]
            details = []
        actual = self.tracker.run("trackFollowing", *model_flat.pack([state[7], kind, writer, at, details, facts]))
        self.assertEqual(actual, model_flat.pack(after[7]), (role, command[0], kind))
        if kind in UNCHANGED:
            self.assertEqual(after[:3], state[:3])
            self.assertEqual(after[7], state[7])
        else:
            self.assertNotEqual(after[:3], state[:3])
        return kind, after

    def test_earlier_fallback_loses_the_first_row(self):
        arm = '["LateAnswer", _] => out!(prior)'
        self.assertEqual(self.source.count(arm), 1)
        earlier = Trackers(self.source.replace(arm, ""))
        _, state = self.compare(self.held, "agent", ["Buffer", self.hold, "query-send"], "buffer", 1600)
        role, command = self.examples["LateAnswer"]
        kind, after, _, details = issue(self.model, state, role, command, "late", 1601)
        args = model_flat.pack([state[7], kind, "late", 1601, details, after[0]])
        self.assertEqual(earlier.run("trackFollowing", *args), [])
        self.assertEqual(self.tracker.run("trackFollowing", *args), model_flat.pack(state[7]))

    def test_every_result_at_every_unfinished_length(self):
        inventory = Inventory(self.source)
        inventory.check()
        covered = UNCHANGED.union(*ADVANCES.values())
        self.assertEqual(inventory.results, covered | UNREACHABLE.keys())
        self.assertEqual(inventory.results, self.examples.keys())
        self.assertEqual(inventory.direct, set("""
            Started Ignored Observed Refreshed BufferedTurn DeliveryStatus ModelClaim ReleaseHistory
            PastPage PastPair RepairPage RepairLink RepairHead RepairClaim RepairHold RepairRelease RepairReturn
            ModelHistory ModelTranscript QueryAttempt Decision SpendPage SpendRoute SpendOutcome SpendPrior
            SpendRecheck SpendInterrupted SpendPast RoutePair RouteHistory RouteFresh RouteClaim RouteOffer
            RouteHold RouteDecision RouteRestart RouteNote RoutePaused RouteHeard RouteAsked RouteStarted
            RouteOutcome RouteAfter
        """.split()))
        for event in turn.EVENTS:
            saved = [self.hold, "buffer", event]
            kind, state = self.compare(self.held, "agent", ["Buffer", self.hold, event], "buffer", 1600)
            self.assertEqual(kind, "Buffered")
            for length, expected in enumerate(turn.path(event)[1:], 1):
                with self.subTest(event=event, length=length):
                    self.assertEqual(len(state[7][1]), length)
                    number = ["Number", 42 if length < 4 else 43]
                    commands = dict(self.examples, Hear=("agent", ["Resume", saved]), Ask=("agent", ["Step"]),
                                    Note=("helper", ["Answer", number, ["Wants", "open_tasks"]]),
                                    Pause=("helper", ["Answer", number, ["Rests"]]))
                    allowed = UNCHANGED | ADVANCES[length]
                    following = None
                    seen = set()
                    for label, (role, command) in commands.items():
                        kind, after = self.compare(state, role, command, f"trial-{length}-{label}", 1600 + length)
                        seen.add(kind)
                        fallback = "Recalled" if label == "Adopted" else "Ignored"
                        self.assertEqual(kind, label if label in allowed else fallback, label)
                        if kind == expected:
                            following = after
                        elif kind in ADVANCES[length]:
                            self.assertEqual(after[7], [])  # local Note instead of Pause, or the converse
                    self.assertEqual(seen, allowed)
                    for signal in (["Inspect"], ["DeliveryStatus", []]):
                        _, same, _, _ = issue(self.model, state, "runner", signal, "peek", 1600 + length)
                        self.assertEqual(same, state)
                    self.assertIsNotNone(following)
                    state = following
            self.assertEqual([row[0] for row in state[7][1]], list(turn.path(event)))
