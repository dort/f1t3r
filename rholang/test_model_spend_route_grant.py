"""Start 47 leaves the Resume writer in the journal and the winner in the live debit."""
import base64
from contextlib import closing
from copy import deepcopy
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.gslt.check_row_evidence import compare_actions
from experiments.gslt.task_changes import encode
from . import (check_replies, helpers, model_allowance, model_body, model_encoding_worker, model_flat,
               model_spend_route as routed, model_spend_route_grant as grant)
from .model_repair_race import CAPACITY
from .test_activation_race import RUN
from .test_model_past_repair import issue
from .test_model_past_worker import linked
from .test_model_release_spend import A, B, start
from .test_model_return import broken_relay_evidence
from .test_model_spend_return import fresh_recovery
from .test_model_spend_route import tagged
from .test_model_spend_route_input import InputFixture, Reads as Original
from .test_model_spend_route_pair import replace
from .test_query_start import CHECKOUT


class Reads(Original):
    model = grant.MODEL


def evidence(prior, response, page, command, writer, journal, ref, view, proof, handlers, arrival):
    """Compare the script and handler logs with the first receipt and the worker's result."""
    symbols = {}

    def atom(value):
        return "Empty" if value == [] else symbols.setdefault(encode(value), f"x{len(symbols)}")

    def reservation(kind, row):
        win, (_, number), event, step, (repair, recipe, route), who, when = row
        return kind, str(number), event, step, win, atom([repair, recipe]), route, who, str(when)

    saved, (status, height, count, previous, debit, frozen), trail, (sealed, (at, pos, head, old, slot)) = view
    (_, through, (who, win, when), _), _, (_, (_, n), (_, _, (_, event, step), (_, cursor))) = frozen
    past, item = proof["next"], proof["grant"]
    name, (_, number), source, ask, (repair, recipe, route) = ref.command
    facts = [
        ("Won45", atom(prior.grant), atom([prior.step, prior.grant[0]]), atom(prior.request["payload"].hex())),
        ("Answer45", atom(model_body.response_bytes(response).hex())),
        ("Pause46", atom(page), atom(page[0])),
        ("Sealed", str(at), str(pos), str(head), atom(old), atom([old[3], old[0]]),
         atom(model_body.response_bytes(slot[1][3][0]).hex()), atom(sealed), atom(sealed[0])),
        (past["status"], str(past["observed"]), str(past["number"]), atom(past["key"]),
         atom(past["request_body"]), atom(past["client_response"]["body"]), atom(past["checkpoint"])),
        ("Ask", str(ref.number), ref.full[2][1], ref.step, atom(ref.cursor), str(ref.fields[1]), atom(ref.full)),
        (name, str(number), source, ask, atom([repair, recipe]), route, ref.client),
        reservation("ModelStarted", ref.grant), reservation("Reserved", saved),
        (status, str(height), str(count), atom(previous), atom(trail)),
        ("Debit", debit[0], str(debit[1]), str(debit[2]), *debit[3]),
        ("Frozen", str(n), event, step, atom(cursor), str(through), who, win, str(when), atom(frozen)),
        ("Prepared", route, ref.request["request_id"], atom(ref.live), atom(ref.request["payload"].hex())),
        ("Rebuilt", str(item["observed"]), item["status"], str(item["number"]), atom(item["previous"]),
         item["event"], atom(item["buffer"]), *item["key"], item["client"], str(item["started"]),
         str(item["through"]), atom([item["repair"], item["recipe"]]), item["model_route"], atom(item["context"]),
         atom(item["request_body"]), str(item["spent"]), str(item["cap"]), item["destination"]),
    ]
    if journal:
        hold, original, text = command[1]
        facts.extend([("Buffer", original, hold, text), ("Resume", original, hold, writer, atom(journal))])
        if trail:
            facts.append(("Journal", trail[0][1], trail[1][4][1], atom(trail)))
    else:
        facts.append(("Event", str(command[1][1]), writer, command[3]))
    for target, handler in handlers.items():
        facts.append(("Handler", target, str(handler.served), "Received" if arrival and target == route else "Empty"))
    if arrival:
        facts.append(("Arrival", route, arrival["request_deploy_id"], atom(base64.b64decode(arrival["body"]).hex()),
                      str(arrival["status"])))
    return facts, ("Arrival" if arrival else "NoArrivalYet", command[0], writer, route, ref.step)


class GrantFixture(InputFixture):
    model = grant.MODEL
    pages = Reads

    def reference47(self, asked, client, at):
        return self.reference_grant(asked, client, at, number=47, height=21187)

    def reference_grant(self, asked, client, at, *, number, height):
        ref = self.written(asked, step=f"ask{number}", height=height, at=height)
        ref.client = client
        ref.command = tagged(start(asked), routed.ROUTES[client])
        kind, won, effect, details = issue(self.model, asked, client, ref.command, f"s{number}", at)
        self.assertEqual((kind, effect), ("ModelStarted", ["Quiet"]))
        ref.grant = model_flat.pack(details)
        ref.live = self.observe(won, client, f"check{number}", at)["receipt"]["details"][2]
        fields, base, wait = ref.live
        self.assertEqual([fields[:2] + [[], fields[3]], base, wait], ref.query)
        ref.request = model_encoding_worker.reconstruct(RUN, linked([*wait[:2], ref.full]), fields[:3], fields[3])
        return won, ref

    def grant_prefix47(self, state):
        # Reconstruct the prefix using only the later state.
        # A new outcome at 21 sealed the helper for 45 at 20.
        index, slots = state[4:6]
        previous, (_, record, _, (_, debit)) = model_allowance.lookup(index, slots, [])
        if record[0] == "ModelReport":
            frozen = record[1]
        else:
            _, fields, base, context, offer, _, _ = record
            frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
        fields, _, (_, number, (_, _, question, rows)) = frozen
        _, (_, _, helper, _) = model_allowance.lookup(index, slots, [20, *previous])
        self.assertEqual((index[0], index[3], helper[0]), (21, debit, "helper"))
        prefix = [20, previous, dict(index[2], Send=helper), debit]
        facts = ["State", ["NoTurn"], ["At", ["Next", number]], ["Past", rows], ["Model", number]]
        return [facts, state[1], ["ModelJob", question, *fields], state[3], prefix, *state[5:]]


class GrantTests(GrantFixture):
    def walk(self, state, at=21188, *, later=None, gap=1, edit=None, capacity=CAPACITY):
        reads = Reads(state, at, edit, later=later, gap=gap)
        return reads, grant.recover(RUN, reads, [], capacity=capacity)

    def test_five_requests_against_the_input_script_and_delayed_first_arrival(self):
        cases, controls = [], []
        for who, encoding, client in product((A, B), (0, 1), (A, B)):
            at = 21188 if client == A else 21192
            route = routed.ROUTES[client]
            sibling = None
            for writer in ("event47", "resume47", "alternate47"):
                queued = writer != "event47"
                (_, _, asked), script = self.turns(queued, who=who, encoding=encoding, writer=writer)
                old, earlier, page, command, _, events = script
                prior = self.original(old, earlier, who)
                won, ref = self.reference47(asked, client, at)
                journal = [command[1], [*events, ["Pause", "pause46", 21185],
                           ["Hear", writer, 21186], ["Ask", "ask47", 21187]], []] if queued else []
                reads, proof = fresh_recovery(won, dict(capacity=CAPACITY), pages=Reads,
                                              recover=grant.recover, height=at)
                self.assertEqual((reads.commands[0], len(reads.commands)), (["RouteGrant"], 22))
                view = reads.views[0]
                saved, claim, trail, seal = view
                self.assertEqual([saved, claim, seal], self.view(won, ["RouteNext"], at))
                self.assertEqual(claim[5], ref.live)
                self.assertEqual((saved, trail, proof["grant"]["buffer"]), (ref.grant, journal, journal))
                self.assertEqual(proof["next"]["request_body"], prior.request["payload"].hex())
                self.assertEqual((proof["grant"]["context"], len(ref.full[3])), (ref.full, 79))
                self.assertEqual(proof["grant"]["request_body"], ref.request["payload"].hex())
                self.assertEqual(len(ref.request["payload"]), 25651 if queued else 25650)
                self.assertEqual(set(proof), {"first", "second", "current", "next", "grant"})
                self.assertTrue({"client_response", "delivery", "report"}.isdisjoint(proof["grant"]))
                for item in proof.values():
                    self.assertIsNone(item["provider"])
                    self.assertEqual(item["destination"], "Unknown")
                    self.assertTrue({"command", "relay", "offer"}.isdisjoint(item))
                for actor in (A, B):
                    self.apply(won, actor, tagged(start(asked), routed.ROUTES[actor]), "again", at + 5, "Ignored")
                args = prior, model_body.reports("s45")[encoding], page, command, writer, journal, ref
                handlers = {r: helpers.provider_handler(CHECKOUT) for r in routed.ROUTES.values()}
                with TemporaryDirectory() as root, closing(helpers.send_request(**ref.request)) as wire:
                    cases.append(evidence(*args, view, proof, handlers, None))
                    # Each alternative is valid on its own. Only the actual
                    # ModelStarted receipt and prepared request rule it out.
                    peer = B if client == A else A
                    for role, when, win in ((peer, 21192, "s47"), (client, at + 1, "s47"),
                                            (client, at, "other47")):
                        alternative = tagged(start(asked), routed.ROUTES[role])
                        rival = self.apply(asked, role, alternative, win, when, "ModelStarted")
                        other, result = self.walk(rival, when)
                        self.assertNotEqual(result["grant"]["request_body"], proof["grant"]["request_body"])
                        controls.append((evidence(*args, other.views[0], result, handlers, None)[0], None))
                    if queued:
                        missing = deepcopy(won)
                        missing[7] = []
                        other, result = self.walk(missing, at)
                        self.assertEqual(result["grant"]["buffer"], [])
                        controls.append((evidence(*args, other.views[0], result, handlers, None)[0], None))
                        if sibling:
                            other_view, other_proof = sibling
                            changed = deepcopy(other_view)
                            changed[2][1][4][1] = writer
                            self.assertEqual(changed, view)
                            controls.append((evidence(*args, other_view, other_proof, handlers, None)[0], None))
                        sibling = view, proof
                    log = Path(root) / route
                    body = model_body.response_bytes(model_body.reports("s47")[encoding])
                    self.assertEqual(helpers.finish_exchange(handlers[route], log, wire, body), (200, body))
                    row, = helpers.read(log)
                    self.assertEqual(base64.b64decode(row["body"]), ref.request["payload"])
                    self.assertEqual(self.walk(won, at)[1], proof)
                    cases.append(evidence(*args, view, proof, handlers, row))
        self.assertEqual((len(cases), len(controls)), (48, 96))
        swap = {"East1": "West1", "West1": "East1"}
        for facts, _ in cases:
            controls.extend(broken_relay_evidence(facts))
            controls.append(([tuple(swap.get(x, x) for x in fact) for fact in facts], None))
        self.assertEqual(len(controls), 6024)
        if os.getenv("MORK_BIN"):
            counts = compare_actions(Path(os.environ["MORK_BIN"]), "model_spend_route_grant.mm2", cases + controls)
            self.assertEqual(counts, dict(NoArrivalYet=24, Arrival=24, withheld=len(controls)))

    def test_delayed_answers_on_either_side_of_the_grant(self):
        for queued, client in product((False, True), (A, B)):
            (_, _, asked), _ = self.turns(queued)
            won, held, *_ = self.later(asked, client=client, started=21192)
            _, original = self.walk(won, 21192)
            older = self.paths["Buffer", B, 1].answer
            late40 = self.apply(won, B, older, "late40", 21196, "LateAnswer")
            self.assertEqual(late40[7], won[7])
            self.assertEqual(self.view(late40, ["RouteGrant"], 21196), self.view(won, ["RouteGrant"], 21196))
            _, updated = self.walk(late40, 21196)
            self.assertEqual(updated["first"]["late"][:2], ["late40", 21196])
            self.assertEqual(updated["grant"], dict(original["grant"], observed=21196))

            answer = ["AnswerModel", *start(asked)[1:], "s47", ["Wants", "open_tasks"], model_body.reports("s47")[1]]
            late47 = self.apply(held, client, answer, "late47", 21194, "LateAnswer")
            self.assertEqual(late47[7], won[7])
            self.assertEqual(self.view(late47, ["RouteGrant"], 21194), [])
            reads, result = self.walk(won, 21192, later=late47)
            self.assertEqual(reads.views[reads.commands.index(["RouteChange"])][0], "Held")
            self.assertEqual(result["grant"], original["grant"])

    def test_what_survives_if_the_first_grant_receipt_is_lost(self):
        # The test can inspect the private slots. The replacement worker
        # receives only RouteChange, which omits the journal for this input.
        for who, encoding, client in product((A, B), (0, 1), (A, B)):
            twins = {}
            for writer in ("event47", "resume47", "alternate47"):
                queued = writer != "event47"
                (_, _, asked), _ = self.turns(queued, who=who, encoding=encoding, writer=writer)
                won, held, offered, claimed = self.later(asked, client=client, started=21192)
                command = ["AnswerModel", *start(asked)[1:], "s47", ["Wants", "open_tasks"], model_body.reports("s47")[1]]
                late = self.apply(held, client, command, "late47", 21194, "LateAnswer")
                original = self.view(won, ["RouteGrant"], 21196)
                for phase, state in (("report", held), ("late", late), ("offer", offered), ("helper", claimed)):
                    self.assertEqual(self.view(state, ["RouteGrant"], 21196), [])
                    changed = self.view(state, ["RouteChange"], 21196)
                    self.assertTrue(changed)
                    self.assertEqual(state[7], won[7])
                    if queued:
                        if phase in twins:
                            same, journal = twins[phase]
                            self.assertEqual(changed, same)
                            self.assertNotEqual(state[7], journal)
                        twins[phase] = changed, state[7]

                    copy = self.grant_prefix47(state)
                    self.assertEqual(self.view(copy, ["RouteGrant"], 21196), original)
                    copy[4][2]["Send"] = []
                    self.assertEqual(self.view(copy, ["RouteGrant"], 21196), [])

    def test_keep_the_first_grant_when_the_head_changes_in_every_gap(self):
        for queued, client in product((False, True), (A, B)):
            (_, _, asked), _ = self.turns(queued)
            # At the last gap, the previous read is at 21212. Only
            # the original Start was visible to the worker at 21192.
            won, held, offered, claimed = self.later(asked, client=client, started=21192, outcome_at=21212)
            local, paused = self.finish47(claimed, buffer=not queued)
            _, baseline = self.walk(won, 21192)
            for later, phase in ((held, "Held"), (offered, "Offered"), (claimed, "Helper"),
                                 (local, "Step"), (paused, "Rest")):
                for gap in range(1, 22):
                    with self.subTest(queued=queued, client=client, phase=phase, gap=gap):
                        reads, proof = self.walk(won, 21192, later=later, gap=gap)
                        self.assertEqual(len(reads.commands), 22 + (gap <= 3) + (gap == 3))
                        self.assertEqual(reads.commands.count(["RouteChange"]), int(gap <= 3))
                        if gap <= 3:
                            self.assertEqual(reads.views[reads.commands.index(["RouteChange"])][0], phase)
                        self.assertEqual(proof["grant"], baseline["grant"])
                        for key in ("first", "second", "current", "next"):
                            self.assertEqual(proof[key]["request_body"], baseline[key]["request_body"])

    def test_outcome_must_keep_the_observed_start_and_explain_the_change_in_time(self):
        (_, heard, asked), _ = self.turns(True)
        won, *_ = self.later(asked, started=21192)
        # Each branch is individually reachable. A different first
        # observation would be needed to accept any of these five.
        for other, opts in (
            (asked, dict(winner="other47")),
            (asked, dict(client=B)),
            (asked, dict(started=21191)),
            (self.apply(heard, "agent", ["Step"], "otherStep", 21187, "Ask"), {}),
            (self.apply(heard, "agent", ["Step"], "ask47", 21188, "Ask"), {}),
        ):
            start_at = opts.pop("started", 21192)
            other_win, held, offered, claimed = self.later(other, started=start_at, outcome_at=21194, **opts)
            self.walk(other_win, 21192)
            for state in (held, offered, claimed, *self.finish47(claimed, buffer=False)):
                with self.assertRaises(ValueError):
                    self.walk(won, 21192, later=state)
        # A head of 20 at 21194 bounds the outcome separately from
        # Start. The change can occur later in that same height.
        for at in (21193, 21194):
            _, held, offered, claimed = self.later(asked, started=21192, outcome_at=at)
            for state in (held, offered, *self.finish47(claimed, buffer=False)):
                if at == 21194:
                    self.walk(won, 21192, later=state, gap=3)
                else:
                    with self.assertRaisesRegex(ValueError, "outcome predates"):
                        self.walk(won, 21192, later=state, gap=3)

    def test_only_a_live_first_debit_can_replay_the_open_step(self):
        for queued in (False, True):
            (paused, heard, asked), _ = self.turns(queued)
            won, held, offered, claimed = self.later(asked)
            for state in (paused, heard, asked, held, offered, claimed, *self.finish47(claimed, buffer=not queued)):
                self.assertEqual(self.view(state, ["RouteGrant"], 21218), [])
            original = deepcopy(won)
            for actor in (A, B, "agent", "owner", "helper"):
                self.assertEqual(issue(self.model, won, actor, ["RouteGrant"], "read", 21188),
                                 ("Ignored", won, ["Quiet"], []))
            self.assertEqual(self.view(won, ["RouteGrant"], 21187), [])
            self.assertEqual(won[6], [])
            self.assertEqual(won[7], asked[7])
            self.assertEqual(self.view(won, ["RouteGrant"], 21188)[2], won[7] if queued else [])
            for path in ((5, 20), (5, "routes", 20), (8, ("note45", "send45")), (9, 17)):
                broken = deepcopy(won)
                data = broken
                for key in path[:-1]:
                    data = data[key]
                del data[path[-1]]
                self.assertIsNone(issue(self.model, broken, "runner", ["RouteGrant"], "read", 21188))
            for path, value in (
                ((1, 1), "different"), ((2, 3), 21193), ((2, 4, 0), B), ((2, 5), "Spaced1"),
                ((4, 1, 0), "ask47"), ((4, 2, "Route", 4, 2), "West1"), ((4, 2, "Route", 6), 21187),
                ((4, 3, 1), 2), ((4, 3, 3, 1), "other"), ((6,), asked[6]),
                ((7, 1, 3, 1), "pause44" if queued else "pause46"),
                ((7, 1, 5, 1), "ask43" if queued else "ask47"),
            ):
                broken = deepcopy(won)
                replace(broken, path, value)
                with self.subTest(queued=queued, path=path):
                    self.assertEqual(self.view(broken, ["RouteGrant"], 21188), [])
            peer, *_ = self.later(asked, client=B, started=21192)
            early = deepcopy(peer)
            early[2][4][2] = early[4][2]["Route"][6] = 21191
            self.assertEqual(self.view(early, ["RouteGrant"], 21192), [])
            self.assertEqual(won, original)

    def test_refuse_changed_receipts_and_stop_at_every_missing_reply(self):
        (_, _, asked), _ = self.turns(True)
        won, _, offered, _ = self.later(asked, outcome_at=21192)
        for keys, value in (
            ((0, 0), "s45"), ((0, 1, 1), 45), ((0, 2), "resume47"), ((0, 4, 2), "West1"),
            ((0, 6), 21187), ((1, 1), 21189), ((1, 2), 21), ((1, 3, 0), "other"),
            ((1, 4, 1), 2), ((1, 4, 2), True), ((1, 4, 3, 1), "s45"),
            ((1, 5, 0, 2, 0), B), ((1, 5, 0, 1), 21192), ((1, 5, 0, 2, 2), 21189),
            ((1, 5, 2, 2, 3, 1, 3), "pause44"), ((2, 0, 1), "event47"), ((2, 1, 2, 1), "s47"),
            ((2, 1, 4, 1), "peek-21188"), ((2, 1, 4, 1), "ask43"), ((2, 1, 4, 2), 21188),
            ((2, 1, 5, 1), "s47"), ((2, 1, 5, 2), 21188), ((3, 1, 2), 21), ((3, 1, 3, 0), "other"),
        ):
            def edit(command, reply):
                if command == ["RouteGrant"]:
                    replace(reply["details"][1], keys, value)

            with self.subTest(keys=keys), self.assertRaises(ValueError):
                self.walk(won, edit=edit)
        for limit in (True, 25650):
            with self.assertRaises(ValueError):
                self.walk(won, capacity=limit)
        self.walk(won, capacity=25651)
        for stop in range(24):
            reads = Reads(won, 21188, later=offered, gap=3)

            def batch(commands):
                if len(reads.commands) == stop:
                    raise TimeoutError
                return reads(commands)

            with self.assertRaises(TimeoutError):
                grant.recover(RUN, batch, [], capacity=CAPACITY)
            self.assertEqual(len(reads.commands), stop)

    def test_rendered_guards_require_the_joint_peek_and_only_the_private_projection(self):
        check_replies.check(self.source.replace('reply!({"run":', 'reply!({"height": height, "run":'))
        for anchor, edits in (
            ('["RouteGrant"]]', (('actor == "runner"', 'actor == "helper"'), ("@journal <<-", "@journal <-"),
                                 ("@index <<-", "@index <-"), ("height, *result", "0, *result"))),
            ("contract routeGrant(", (
                ('route == "East1"', 'route == "West1"'), ("at > through", "true"),
                ("through < 4", "through < 0"), ("at > height", "false"), ("input, 1, 2", "input, 2, 2"),
                ("readClaim!(facts", "readClaim!([]"), ("lookupNote!(index, []", "lookupNote!(index, [1]"),
                ("journal.nth(1)", "[]"), ("through - 4), [", "through - 3), ["),
                ("index.nth(2), spent", "index.nth(2), index.nth(3)"), ("origin == base", "true"),
                ("question == wait", "true"), ("claim, trail, seal", "claim, [], seal"))),
        ):
            offset = self.source.index(anchor)
            for old, new in edits:
                changed = self.source[:offset] + self.source[offset:].replace(old, new, 1)
                self.assertNotEqual(changed, self.source)
                with self.subTest(old=old), self.assertRaises(ValueError):
                    check_replies.check(changed)
