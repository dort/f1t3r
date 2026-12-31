"""Two timings of the same unsigned SpendPage walk. No outside dispatch."""
from contextlib import closing

from . import model_repair_race as repair, model_spend_page as page, model_spend_race as spend, model_window
from .probe import require

MODEL = page.MODEL
SLOTS = {name: model_window.SLOTS for name in ("ModelSpendPageRace", "ModelSpendPageStop")}
READS = (*spend.READS, "SpendPage")


def fixture(run, keys, scenario):
    require(scenario in SLOTS, "unknown SpendPage schedule")
    return repair.seeded(run, keys, "ModelRepairRace", MODEL, releases=2)


class Script(spend.Script):
    def walk(self, before, fresh):
        return page.live_start(before, self.checked_reads, capacity=repair.CAPACITY, fresh=fresh)

    def staggered(self):
        """Let A settle between B's first and second guarded lookups."""
        asked, _ = self.ask()
        through = asked["state"][2][3]
        live, start, before = model_window.prepare_clients(through, self.read, self.cold_start)
        grant = None
        reads = 0

        def interleave(commands):
            nonlocal grant, reads
            (_, command), = commands
            # The earlier release occupies two archive slots on one Pause.
            match reads, command:
                case 0, ["SpendPast"]:
                    pass
                case 1, ["SpendPage", pin, ["RepairPage", ["Checkpoint", 12, *_], [12, *_]]] if pin == start[1:]:
                    pass
                case 2, ["SpendPage", pin, ["RepairPage", ["Checkpoint", 11, *_], [10, *_]]] if pin == start[1:]:
                    grant = self.issue(model_window.A, start, "ModelStarted")
                case _:
                    raise ValueError("unexpected guarded walk")
            result = self.checked_reads(commands)
            reads += 1
            return result

        with closing(live), closing(page.live_start(before, interleave, capacity=repair.CAPACITY, fresh=True)) as rival:
            try:
                next(rival)
            except page.EmptyPage:
                require(grant is not None and reads == 3, "page stopped before the grant")
            else:
                raise ValueError("B reached Start after A won")
            # The empty reply only stops B. A still needs both its own settled
            # Start receipt and a fresh confirmation before building its request.
            return dict(self.finish(through, 0, live, *grant), loser_reads=reads)


def exercise(run, seed, batch, scenario):
    def submit(commands):
        return batch([(SLOTS[scenario][role], signal) for role, signal in commands])

    script = Script(run, seed, submit, controller=MODEL, reads=READS)
    result = script.fresh(batch) if scenario == "ModelSpendPageRace" else script.staggered()
    return dict(heights=script.heights, **result)
