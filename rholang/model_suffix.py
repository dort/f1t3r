"""Read the live MM2 claim and prefix together, or explain the released turn."""
from pathlib import Path

from . import check_replies, model_allowance, model_capture, model_clients
from .probe import require


class Suffix(model_capture.Capture):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text().replace("LIMIT", str(self.controller.limit))
        query = "confirmModel!(actor, facts, store, job, decisions, index, height, *result)"
        for old, new in (
            ("confirmModel, readDebit,", "confirmModel, readProgress, readDebit,"),
            (query, query.replace("confirmModel!", "readProgress!")),
            ("  contract entry(", layer + "\n  contract entry("),
        ):
            require(source.count(old) == 1, f"unexpected capture copy near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        result = super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner" or result[0] != "QueryAttempt":
            return result

        facts, store, job, _, (_, head, evidence, budget), _ = state
        record = result[3][2]
        if job[:1] == ["Released"]:
            _, event, ask, start, report, decision = job
            record = []
            match evidence.get(start), budget:
                case ["Superseded", [owner, at, command], _, _], [input_id, 2, cap, grant, _]:
                    if (decision == owner and at <= height and event == input_id and head == grant == [ask, start]
                            and cap == self.controller.limit and command == [
                                "SupersedeModel", command[1], event, ask, store[1], start, report, "owner"]
                            and facts == ["State", ["Turn", ["Rest"]], ["At", ["Next", command[1]]],
                                         facts[3], ["Ready"]]):
                        record = [job, 2, cap, "Exhausted" if cap == 2 else "UnitLeft"]
        elif record[:1] == ["SharedContext"]:
            start = record[1][0][2][1]
            if ("Prefix", start) in evidence:
                record = ["Partial", record, evidence["Prefix", start]]
        return "QueryAttempt", state, ["Quiet"], [deploy, height, record]


class WithUnit(Suffix):
    """Same read with a third unit already present at installation."""
    controller = model_allowance.Allowance(3)


if __name__ == "__main__":
    print(Suffix("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
