"""Unsigned MM2 measurements. Keep all nine role arms, even on the four-slot host."""
import json

from . import (mm2, model_body, model_clients, model_counted, model_flat,
               model_past_pair, model_past_repair, model_past_repair_worker, model_past_worker,
               model_release_race, model_sends, model_serial, model_window, task_model)
from .probe import require
from .protocol import check_receipt


class RepairSends(model_past_repair.Repair, model_sends.Sends):
    """Use the repair's runner routes on the sealed-send storage variant."""


A, B = model_clients.CLIENTS
MODEL = RepairSends(A, model_past_repair.MODEL.cutoff)
SLOTS = {
    "ModelRepairTurn": model_serial.SLOTS,
    "ModelRepairRace": model_window.SLOTS,
    "ModelRepairCold": {"agent": "agent", "owner": "owner", "runner": "runner", A: "helper"},
}
READS = (*model_past_pair.READS, "RepairPage", "RepairRelease")
CAPACITY = 131072


def identities(keys, scenario):
    return role_keys(keys, SLOTS[scenario])


def role_keys(keys, slots):
    require(set(keys) == set(slots.values()), "wrong host slots")
    # A host signer never acquires a second role. Reserve distinct, unused
    # fixture literals for the arms the script will not exercise.
    unused = iter(k for k in model_clients.KEYS.values() if k not in keys.values())
    return {name: keys[slots[name]] if name in slots else next(unused) for name in model_clients.KEYS}


def fixture(run, keys, scenario):
    return seeded(run, keys, scenario, MODEL, releases=0 if scenario == "ModelRepairCold" else None)


def initial_copy(run, keys, slots, controller):
    source = controller.install(run, role_keys(keys, slots), preferred=A)
    require(source.count('"uri": uri') == 1, "unexpected installation receipt")
    source = source.replace('"uri": uri', '"uri": uri' + model_window.slot_field(keys))
    # The branch checker requires the empty archive and genesis store.
    # Check the controller before substituting either synthetic prefix.
    source, seed = model_serial.seeded_copy(source, run, model_release_race.MODEL)
    return source, [*seed, {}, {}]


def seeded(run, keys, layout, controller, *, releases):
    """Optionally cross the second lesson and finish zero or more released turns."""
    source, seed = initial_copy(run, keys, SLOTS[layout], controller)
    if releases is not None:
        prefix = Script(run, seed, None, controller=controller)
        prefix.turns(release=True)
        prefix.lesson()
        prefix.turn()
        for _ in range(releases):
            prefix.turn(release=True)
        seed = prefix.state
        source = checkpoint(source, seed, releases)
    return source, seed


def checkpoint(source, state, releases=0):
    """Render the private cells exactly as Pause, writeNote and Confirm store them."""
    facts, _, job, _, index, _, _, _, confirmations, pages = state
    require(index[0] == 10 + 2 * releases and len(pages) == 11 + releases
            and len(confirmations) == 9 + releases and not job
            and model_flat.pack(facts[2]) == ["At", ["Number", 31 + 3 * releases]], "wrong repair prefix")

    return write_checkpoint(source, state)


def write_checkpoint(source, state):
    """Use immutable positions for Notes, sealed sends and any routed grants."""
    facts, store, job, decisions, index, slots, steps, trail, confirmations, pages = state

    def literal(value):
        return json.dumps(model_flat.pack(value), separators=(",", ":"))

    fields = (facts, store, job, [decisions, trail, steps])
    writes = ["  cell!(" + ", ".join(map(literal, fields)) + ") |", f"  archive!({literal(index)}) |"]
    for i in range(1, index[0] + 1):
        writes.append(f"  @[*notes, [{i}]]!({literal(slots[i])}) |")
        if "routes" in slots:
            writes.append(f'  @[*routes, [{i}]]!({literal(slots["routes"][i])}) |')
        if i < index[0]:
            writes.append(f'  @[*sends, {i}]!({literal(slots["sends"][i])}) |')
    for (note, winner), row in confirmations.items():
        writes.append(f"  @[*confirmations, {literal(note)}, {literal(winner)}]!({literal(row)}) |")
    for i, page in pages.items():
        writes.append(f"  @[*pages, {i}]!({literal(page)}) |")
    initial, = (line for line in source.splitlines() if line.startswith("  cell!("))
    archive = "  archive!([0, [], {}, []]) |"
    require(source.count(archive) == 1, "unexpected empty archive")
    return source.replace(archive, "").replace(initial, "\n".join(writes))


class Script(model_serial.Script):
    def __init__(self, run, seed, batch, *, controller=None, reads=READS):
        super().__init__(run, seed, batch, MODEL if controller is None else controller, reads)

    def accept(self, actor, signal, result, expected):
        receipt, writer = result
        self.verify(actor, signal, receipt, writer, expected)
        return {k: v for k, v in receipt.items() if k != "height"}, writer

    def issue(self, actor, signal, expected):
        if self.batch is not None:
            result, = self.batch([(actor, signal)])
            return self.accept(actor, signal, result, expected)
        # Deterministic offline prefix, with unmistakable fixture writers.
        at = 1100 + len(self.heights)
        writer = f"seed-{at:0135d}"
        kind, self.state, effect, details = self.controller.transition(
            self.state, actor, model_counted.convert(signal, expand=True), writer,
            run=self.run, height=at, preferred=A)
        require(kind == expected, f"unexpected seed transition {kind} for {expected}")
        self.heights.append([writer, kind, at])
        reply = dict(kind=kind, run=self.run, effect=effect, details=details)
        if kind != "QueryAttempt":
            reply.update(state=self.state[:3])
        return model_flat.pack(reply), writer

    def read(self, client):
        reply, ref = self.issue(client, ["QueryAttempt"], "QueryAttempt")
        return dict(receipt=reply, run=self.run, read=ref, client=client, records=[])

    def ask(self, event="query-send"):
        n = model_flat.pack(self.state[0][2][1])
        self.issue("agent", ["Event", n, self.state[1][1], event], "Hear")
        return self.issue("agent", ["Step"], "Ask")

    def warm(self, run, read, observed, opened):
        # Use only the installation and the original Pause writes. The
        # replacement later receives neither this cache nor either key.
        *context, rows = opened[2][2]
        while rows[-1][0] == "Checkpoint":
            cursor, page = model_flat.pack(self.state[-1][rows[-1][1]])
            check_receipt({"cursor": cursor}, {"cursor": rows[-1]})
            rows = rows[:-1] + page
        return [*context, rows], observed

    def grant(self):
        live = model_past_worker.checked_start(self.read(A), self.warm, clients=(A,), capacity=CAPACITY)
        start = next(live)
        won, writer = self.issue(A, start, "ModelStarted")
        request = live.send((writer, won, self.read(A)))
        return live, [*start[1:], writer], request["payload"]

    def missing(self):
        live, refs, body = self.grant()
        live.close()
        _, report = self.issue(A, ["ReportModel", *refs, ["NoReply"]], "ModelReported")
        return refs, report, body

    def release(self):
        refs, report, body = self.missing()
        n, event, step, (repair, _), start = refs
        _, owner = self.issue("owner", ["SupersedeModel", n, event, step, repair, start, report, "owner"], "Superseded")
        self.issue("agent", ["ResumeModel", event, step, start, report, owner], "Ask")
        return refs, report, body, owner

    def turn(self, *, release=False):
        self.ask()
        if release:
            self.release()
        live, refs, _ = self.grant()
        answer = live.send((200, model_body.response_bytes(model_body.reports(refs[-1])[0])))
        live.close()
        noted, _ = self.issue(A, answer, "Note")
        offer = noted["state"][2][1]
        _, send = self.issue("helper", ["Start", offer], "Started")
        _, hold = self.issue("owner", ["Unknown", offer, send], "Held")
        self.issue("owner", ["Confirm", hold, [["Accepted", self.run, offer, send]]], "Recorded")
        prompt, _ = self.issue("agent", ["Step"], "Ask")
        self.issue("helper", ["Answer", prompt["effect"][1], ["Rests"]], "Pause")
        return offer[-1]

    def turns(self, *, release=False):
        for i in range(8):
            require(self.turn(release=release and i == 0) == ["Ids", ["A", "C"]], "wrong repair result")

    def lesson(self):
        self.issue("agent", ["AddD", self.repair], "Added")
        self.issue("owner", ["Rollback", self.repair], "Restored")
        question, _ = self.ask("query")
        self.issue("helper", ["Answer", question["effect"][1], ["Wants", "open_tasks"]], "Note")
        rest, _ = self.issue("agent", ["Step"], "Ask")
        self.issue("helper", ["Answer", rest["effect"][1], ["Rests"]], "Pause")
        question, _ = self.ask("include-waiting")
        for kind in ("Revise", "Compared"):
            tag, number, context = question["effect"]
            proposal = task_model.propose([tag, number[1], context], flat=True)
            proposal[1] = number
            draft = proposal[2][3]
            draft[3] = mm2.compile_program(draft[3])
            _, ticket = self.issue("helper", proposal, "Proposed")
            self.issue("runner", ["Check", ticket], kind)
            question, _ = self.issue("agent", ["Step"], "Ask")
        self.issue("helper", ["Answer", question["effect"][1], ["Rests"]], "Pause")
        _, base, comparison, reports = self.state[2]
        for actor in ("one", "two"):
            ready = ["Ready", base, *comparison[1:3], reports[actor][1], comparison[4], self.state[1][2]]
            self.issue(actor, ready, "Reported")
        self.issue("owner", ["Decide", *comparison[1:3], "Replace"], "Adopted")

    def race(self, host):
        asked, _ = self.ask()
        through = asked["state"][2][3]
        index, live, won, writer = model_window.compete(through, self.read, host, self.accept)
        winner = model_clients.CLIENTS[index]
        confirmed = self.read(winner)
        request = live.send((writer, won, confirmed))
        live.close()
        data = model_body.response_bytes(model_body.reports(writer)[0])
        answer = model_flat.answer(receipt=confirmed["receipt"], run=self.run, read=confirmed["read"],
                                   client=winner, status=200, data=data)
        _, note = self.issue(winner, answer, "Note")
        reply, read = self.issue("runner", ["ModelHistory", []], "ModelHistory")
        proof = model_flat.recover(receipt=reply, run=self.run, read=read, target=[])
        require(proof["key"][1] == writer and proof["client"] == winner and proof["spent"] == 1
                and proof["note"] == note and proof["value"] == ["Ids", ["A", "C"]]
                and proof["request_body"] == request["payload"].hex(), "wrong winning grant")
        return dict(queue=index + 1, winner=winner, start=writer, through=through, note=note)

    def checked_reads(self, commands):
        (actor, command), = commands
        require(actor == "runner" and command[0] in self.reads, "expected a runner read")
        result, = self.batch(commands)
        self.verify(actor, command, *result, command[0])
        return [result]

    def cold(self):
        self.ask()
        first, report, one, owner = self.release()
        second, lost, two = self.missing()
        reads = []

        proof = model_past_repair_worker.released(self.run, self.checked_reads, reads, capacity=CAPACITY)
        require(proof["status"] == "Reported" and proof["head"] == 12 and proof["decision"][0] == owner
                and len(reads) == 13, "incomplete cold recovery")
        for name, refs, writer, body in (("first", first, report, one), ("second", second, lost, two)):
            item = proof[name]
            require(item["key"] == [refs[2], refs[4]] and item["report"][0] == writer
                    and item["request_body"] == body.hex() and item["provider"] is None, "wrong cold request")
        return dict(owner=owner, reads=len(reads), request_bytes=[len(one), len(two)])


def exercise(run, seed, batch, scenario):
    def submit(commands):
        return batch([(SLOTS[scenario][role], signal) for role, signal in commands])

    script = Script(run, seed, submit)
    if scenario == "ModelRepairRace":
        result = script.race(batch)
    elif scenario == "ModelRepairCold":
        result = script.cold()
    else:
        script.turns()
        result = dict(turns=len(script.state[-1]))
    return dict(heights=script.heights, **result)
