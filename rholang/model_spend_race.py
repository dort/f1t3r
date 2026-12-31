"""Unsigned recovery on Spend. One released Ask, then a separate race on fresh input."""
from contextlib import closing

from . import (model_body, model_clients, model_counted, model_encoding_worker, model_flat,
               model_release_spend_worker as worker, model_repair_race as repair, model_window)
from .model_release_spend import MODEL
from .probe import require

A = model_window.A
LAYOUT = {"ModelSpendRelease": "ModelRepairCold", "ModelSpendRace": "ModelRepairRace"}
SLOTS = {name: repair.SLOTS[layout] for name, layout in LAYOUT.items()}
READS = (*repair.READS, "SpendPast")


def fixture(run, keys, scenario):
    # At 34 the first released pair has reached Pause. At 37 both have.
    releases = 1 if scenario == "ModelSpendRelease" else 2
    return repair.seeded(run, keys, LAYOUT[scenario], MODEL, releases=releases)


class Script(repair.Script):
    def walk(self, before, fresh):
        route = worker.fresh_start if fresh else worker.live_start
        return route(before, self.checked_reads, capacity=repair.CAPACITY)

    def cold_start(self, before, *, fresh=True):
        """Give each client only its own observation and a new sequence of verified runner replies."""
        n, reads = (37, 14) if fresh else (35, 15)
        offset = len(self.heights)
        with closing(self.walk(before, fresh)) as live:
            start = next(live)
            require(start[1] == ["Number", n] and len(self.heights) - offset == reads, "wrong cold walk")
            writer, won, after = yield start
            request = live.send((writer, won, after))

            # Only after the win, expand the original Pause writes independently
            # and serialize with the linked reader, outside the cold client's path.
            ref, observed, opened = after["receipt"]["details"]
            fields, _, (tag, number, _) = opened
            context, _ = self.warm(self.run, ref, observed, opened)
            wait = model_flat.restore(model_counted.convert([tag, number, context], expand=True))
            expected = model_encoding_worker.reconstruct(self.run, wait, fields[:3], fields[3])
            require(request == expected, "cold request differs from Pause writes")
            response = yield request
            yield live.send(response)

    def released(self):
        self.ask()
        first, report, _, owner = self.release()
        pin = [13, first[2], first[4]]
        live = self.cold_start(self.read(A), fresh=False)
        command = next(live)
        won, writer = self.issue(A, command, "ModelStarted")
        request = live.send((writer, won, self.read(A)))
        live.close()

        def pinned(head, status):
            history, _ = self.issue("runner", ["ReleaseHistory", pin], "ReleaseHistory")
            _, target, count, _, entry, decision, _, phase = history["details"][1]
            require(target == pin and count == head and entry[1][2] == report and decision[0] == owner
                    and phase[:2] == [status, command[3]] and phase[2][2][1] == writer
                    and phase[3] == [command[2], 2, 2, [command[3], writer], []], "wrong release or debit")
            return phase

        claimed = pinned(13, "Ask")
        _, lost = self.issue(A, ["ReportModel", *command[1:], writer, ["NoReply"]], "ModelReported")
        held = pinned(14, "Reported")
        require(held[1:4] == claimed[1:4] and held[4] == lost, "wrong second hold")
        return dict(target=pin, owner=owner, start=writer, report=lost, reads=15, request_bytes=len(request["payload"]))

    def fresh(self, host):
        asked, _ = self.ask()
        through = asked["state"][2][3]
        index, live, won, writer = model_window.compete(
            through, self.read, host, self.accept, open_client=self.cold_start)
        return self.finish(through, index, live, won, writer)

    def finish(self, through, index, live, won, writer):
        """Confirm the winner, check the closed read and verify the archived scripted answer."""
        winner = model_clients.CLIENTS[index]
        request = live.send((writer, won, self.read(winner)))
        late, _ = self.issue("runner", ["SpendPast"], "SpendPast")
        require(late["details"][1] == [], "closed Ask still available")
        answer = live.send((200, model_body.response_bytes(model_body.reports(writer)[0])))
        live.close()
        noted, note = self.issue(winner, answer, "Note")
        offer = noted["state"][2][1]
        history, _ = self.issue("runner", ["ModelHistory", []], "ModelHistory")
        _, _, head, _, (step, record, delivery, (_, debit)) = history["details"][1]
        require(head == 15 and record[1][2][:2] == [winner, writer] and record[4] == offer
                and offer[-2:] == [note, ["Ids", ["A", "C", "D"]]] and not delivery
                and debit == [offer[2], 1, 2, [step, writer], []], "wrong winner or repaired answer")
        return dict(queue=index + 1, winner=winner, start=writer, through=through, note=note,
                    reads=14, request_bytes=len(request["payload"]))


def exercise(run, seed, batch, scenario):
    def submit(commands):
        return batch([(SLOTS[scenario][role], signal) for role, signal in commands])

    script = Script(run, seed, submit, controller=MODEL, reads=READS)
    result = script.released() if scenario == "ModelSpendRelease" else script.fresh(batch)
    return dict(heights=script.heights, **result)
