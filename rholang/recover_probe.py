"""Recover MM2 learning after every draft, decision and use from one fresh Inspect."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import compare_worker, learn, learn_probe, learn_worker, mm2
from .probe import require


def disposable(observation):
    """No worker process or working directory survives until submission."""
    with TemporaryDirectory() as tmp:
        for module in (learn_worker, mm2):
            shutil.copyfile(module.__file__, Path(tmp) / Path(module.__file__).name)
        result = subprocess.run([sys.executable, "-IBS", "learn_worker.py"], cwd=tmp, env={},
                                input=json.dumps(observation), text=True, capture_output=True,
                                check=True, timeout=10)
        return json.loads(result.stdout)


def comparison(job, *, replay, discard):
    """Lose the first report before any decision. Replay needs no child processes."""
    if replay:
        result = compare_worker.compare(**job)
        return None if discard else result
    with TemporaryDirectory() as tmp:
        child = subprocess.run([sys.executable, "-IBS", str(Path(compare_worker.__file__).resolve())],
                               cwd=tmp, env={}, input=json.dumps(job), text=True, check=True,
                               stdout=subprocess.DEVNULL if discard else subprocess.PIPE, timeout=30)
        return None if discard else json.loads(child.stdout)


def repeat_comparison(issue, run, ticket, ledger, view, read_id, replay):
    reads = []

    def job(receipt, deploy):
        pages = ledger.pages(size=1)
        reads.append(dict(observation=deploy, pages=[
            dict(offset=p["offset"], count=len(p["rows"]), total=p["total"]) for p in pages]))
        return dict(run=run, ticket=ticket, receipt=receipt, deploy=deploy, pages=pages)

    comparison(job(view, read_id), replay=replay, discard=True)
    fresh, deploy = issue("agent", ["Inspect"])
    require(deploy != read_id, "reused comparison observation")
    result = comparison(job(fresh, deploy), replay=replay, discard=False)
    require((result["run"], result["ticket"], result["observation"]) == (run, ticket, deploy),
            "unrelated comparison report")
    return result, reads


def exercise(issue, choice, check_program=None, *, replay=False, compare_run=None):
    """The coordinator owns the test signers, ledger, audit and trials. It never supplies old drafts."""
    require(choice in learn.MODES, "unknown owner choice")
    ledger = learn_probe.Ledger()
    issue("owner", None)
    learn_probe.turn(issue, ledger, ["A", "Active", "Now"], "first")
    learn_probe.turn(issue, ledger, ["B", "Waiting", "Later"], "second")
    records, drafts = [], []
    lessons = []
    # One separating row per unsuccessful attempt plus proposal, comparison and use.
    limit = len(learn.TARGETS) * (len(learn.CASES) + 3) + 1
    for _ in range(limit):
        view, read_id = issue("agent", ["Inspect"])
        require(view["kind"] == "Observed" and view["details"][0] == read_id, "missing fresh observation")
        facts, active, progress = view["state"]
        action = learn_worker.plan(view) if replay else disposable(view)
        records.append(dict(observation=read_id, action=action[0]))
        if action[0] == "Propose":
            _, parent, goal, text = action
            base = learn.program(active)
            program = mm2.compile_program(text)
            require(program[:len(base)] == base, "worker did not recover the active program")
            if check_program:
                check_program(program)
            result, ticket = issue("agent", ["Propose", parent, goal, program[len(base):]])
            require(result["kind"] in ("Revise", "Reviewed"), "controller declined the proposal")
            require(result["state"][:2] == [facts, active], "a draft changed the working agent")
            drafts.append(dict(source=text, proposal=ticket, verdict=result["kind"], report=result["details"]))
            if result["kind"] == "Revise":
                before = len(progress[1]) if progress else 0
                require(len(result["state"][2][1]) == before + 1, "no new counterexample")
        elif action[0] == "Compare":
            require(len(progress) == 3 and progress[0] == action[1], "wrong review ticket")
            lesson = dict(goal=progress[1], drafts=drafts)
            if compare_run is None:
                lesson["copies"] = learn_probe.trials(view["state"], ledger)
            else:
                result, reads = repeat_comparison(issue, compare_run, action[1], ledger, view, read_id, replay)
                lesson.update(copies=result["copies"], ticket=action[1], ledger_reads=reads)
                records.append(dict(observation=result["observation"], action="RepeatComparison"))
            decision, _ = issue("owner", ["Decide", progress[0], choice])
            require(decision["kind"] == ("Kept" if choice == "Keep" else "Adopted"), "decision failed")
            lessons.append(lesson)
            drafts = []
            if choice == "Keep":
                require(decision["state"] == [facts, active, []], "decline changed the agent")
                return dict(choice=choice, observations_used=records, lessons=lessons, installed="")
        elif action[0] == "Use":
            _, goal, prediction = action
            require(progress == ["Practice", goal] and active[-1][1] == goal, "wrong practice goal")
            expected = ledger.answer(goal)
            require(prediction == expected, "recovered MM2 disagrees with the service")
            _, outcome = learn_probe.turn(issue, ledger, goal, goal)
            require(outcome["result"] == expected and outcome["evidence"] == expected
                    and outcome["invoked"] == (choice != "Replace"), "selected rule did not run as expected")
            lessons[-1].update(outcome=expected, external_query=outcome["invoked"])
        elif action[0] == "Complete":
            require(len(active) == len(learn.TARGETS) and not progress, "incomplete controller")
            require(action[1] == mm2.source(learn.program(active)), "wrong recovered source")
            require(all("outcome" in lesson for lesson in lessons), "missing practice result")
            return dict(choice=choice, observations_used=records, lessons=lessons, installed=action[1])
        else:
            raise ValueError("unknown worker action")
    raise ValueError("exhausted the bounded lesson")


if __name__ == "__main__":
    learn_probe.main(protocol="recover")
