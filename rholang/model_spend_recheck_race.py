"""Compare the narrow and full release reads with dispatch off. No provider or publication evidence."""
from contextlib import closing

from . import (model_body, model_repair_race as repair, model_spend_page_race as page,
               model_spend_supersede_worker as worker)
from .model_spend_recheck import MODEL
from .probe import require
from .protocol import check_receipt

# Keep the owner distinct. On this four-slot fixture A wins both questions.
A = repair.A
SLOTS = {name: repair.SLOTS["ModelRepairCold"] for name in ("ModelSpendRecheck", "ModelSpendRecheckHeld")}
READS = (*page.READS, "SpendPrior", "SpendInterrupted", "SpendRecheck")


def fixture(run, keys, scenario):
    require(scenario in SLOTS, "unknown SpendRecheck schedule")
    return repair.seeded(run, keys, "ModelRepairCold", MODEL, releases=2)


class Script(repair.Script):
    def successor(self):
        before = self.read(A)
        offset = len(self.heights)
        with closing(worker.live_start(before, self.checked_reads, capacity=repair.CAPACITY)) as live:
            start = next(live)
            require(start[1] == ["Number", 38] and len(self.heights) - offset == 16, "wrong successor walk")
            won, writer = self.issue(A, start, "ModelStarted")
            request = live.send((writer, won, self.read(A)))
            answer = live.send((200, model_body.response_bytes(model_body.reports(writer)[0])))
        return request["payload"], answer

    def recover(self, original):
        """Let the old reply arrive after the joint peek, before the first page."""
        heights = []
        initial = late = None

        def interleave(commands):
            nonlocal initial, late
            if len(heights) == 1:
                receipt, _ = self.issue(A, original, "LateAnswer")
                late = receipt["details"]
            replies = self.checked_reads(commands)
            if not heights:
                initial = replies[0][0]["details"][1][0]
            return replies

        proof = worker.interrupted(self.run, interleave, heights, capacity=repair.CAPACITY)
        require(len(heights) == 15 and not proof["first"]["late"] and late and late[2] == original[-1],
                "expected the first answer during recovery")
        narrow, _ = self.issue("runner", ["SpendRecheck"], "SpendRecheck")
        current = narrow["details"][1]
        check_receipt({"release": current}, {"release": [self.heights[-1][2], *initial[1:6], late, initial[7]]})
        # Only a measurement control. Neither read reserves the grant.
        full, _ = self.issue("runner", ["SpendInterrupted"], "SpendInterrupted")
        check_receipt({"release": full["details"][1][0]}, {"release": [self.heights[-1][2], *current[1:]]})
        return proof, current

    def run_pair(self, held):
        self.ask()
        refs, report, one, owner = self.release()
        original = ["AnswerModel", *refs, ["Wants", "open_tasks"], model_body.reports(refs[-1])[1]]
        two, answer = self.successor()
        proof, current = self.recover(original)
        first, second = proof["first"], proof["second"]
        require(first["key"] == [refs[2], refs[4]] and first["report"][0] == report
                and proof["decision"][0] == owner and second["key"] == [answer[3], answer[5]]
                and second["status"] == "Unreported" and first["client"] == second["client"] == A
                and first["request_body"] == one.hex() and second["request_body"] == two.hex(),
                "wrong recovered attempts")

        # Exercise both orderings with fixture commands only. No outside action is due.
        missing = ["ReportModel", *answer[1:6], ["NoReply"]]
        if held:
            _, winner = self.issue(A, missing, "ModelReported")
            result, _ = self.issue(A, answer, "LateAnswer")
            command, outcome = ["SpendInterrupted"], "Reported"
        else:
            result, winner = self.issue(A, answer, "Note")
            self.issue(A, missing, "Ignored")
            command, outcome = ["SpendPrior", proof["target"]], "Noted"
        self.issue(A, answer, "Ignored")
        closed, _ = self.issue("runner", ["SpendRecheck"], "SpendRecheck")
        require(closed["details"][1] == [], "successor still open")
        final, _ = self.issue("runner", command, command[0])
        release, _ = final["details"][1]
        phase = release[7]
        require(release[1] == proof["target"] and release[2] == 16 and release[3:7] == current[3:7]
                and phase[:4] == [outcome, *current[7][1:]], "final release or successor changed")
        if held:
            require(phase[4] == winner and phase[6] == result["details"], "missing second late answer")
        else:
            require(phase[4] == result["state"][2][1] and phase[4][-2:] == [winner, ["Ids", ["A", "C", "D"]]]
                    and phase[7:] == [answer[-1], [], []], "wrong repaired result or delivery")
        return dict(heights=self.heights, reads=16, request_bytes=[len(one), len(two)], owner=owner,
                    starts=[refs[4], answer[5]], outcome=outcome, writer=winner)


def exercise(run, seed, batch, scenario):
    def submit(commands):
        return batch([(SLOTS[scenario][actor], command) for actor, command in commands])

    script = Script(run, seed, submit, controller=MODEL, reads=READS)
    return script.run_pair(held=scenario == "ModelSpendRecheckHeld")
