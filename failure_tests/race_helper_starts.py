"""Two helper Starts naming one offer, sent through two validators at the same moment, on the combined
controller rholang/turns.rho. Asked for by Codex on 2026-12-27. Dispatch is off: no model is asked and
nothing is sent; the script plays the agent, the two helpers and the owner with the test keys.

One round, on a new installation:
    Hear (agent)                         -> Offered; the offer is this deploy's ID
    Start model, twice (helper, q1 + q2)  -> one Started, one Ignored
    Inspect (helper)                     -> modelStart names the winner's deploy ID
    Answer, claiming the winner (helper) -> Selected; the action is this deploy's ID
    Start send.0, twice (helper, q1 + q2) -> one Started, one Ignored
    Inspect (helper)                     -> sendStart names the winner's deploy ID
    Finish, claiming the winner (helper) -> Finished
    Answer claiming the loser's Start is tried before the right one and must be Ignored.

Every deploy is read on the three validators and the observer by the host of the activation race
(activation_race_host.image), with its journal of prepared and accepted IDs. Each receipt is compared with
the reference machine in rholang/turns.py. The script stops at the first difference and keeps everything.

For every reply the script checks, before it reads the receipt: the reply's queue is the queue asked; its
deploy ID is the one ID the journal holds for that batch and queue, both as prepared and as accepted; all four
readers name that deploy ID, the digest of the term that was sent, the signer of the role, one block and one
receipt; a block no earlier batch settled in; a deploy ID no earlier
submission had; and the exact installation receipt. The journal is read in
order (prepared, then accepted, for the role) and must name exactly the round's batches, as must a saved trace. (After Codex's reviews of 2026-12-27: without these, exchanged replies changed the credited queue, and
a wrong term digest, a reader naming another deploy and a missing accepted line passed.)

Usage, from the repository root, with the test shard healthy:
    python3 -B failure_tests/race_helper_starts.py DIRECTORY [--if-checkout ../if]
    python3 -B failure_tests/race_helper_starts.py --verify DIRECTORY     (a saved round, offline)
"""
import argparse
import json
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "failure_tests"))
from activation_race_host import READERS, image, lifecycle  # noqa: E402
from experiments.gslt.task_changes import encode  # noqa: E402
from rholang.bound import ROLES, URI  # noqa: E402
from rholang.deploy import digest  # noqa: E402
from rholang.turns import Call, State, install  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--if-checkout", type=Path, default=ROOT.parent / "if")
    parser.add_argument("--verify", action="store_true", help="check a saved round against its journal and terms")
    arguments = parser.parse_args()
    directory, checkout = arguments.directory.resolve(), arguments.if_checkout.resolve()
    batches = [0]
    if arguments.verify:
        saved = json.loads((directory / "result.json").read_text())
        lines = [json.loads(line) for line in (directory / "trace.jsonl").read_text().splitlines()]
        run, since = saved["run"], saved["started"]
        keys = {line["role"]: line["views"]["observer"]["signer"] for line in lines}
        assert set(keys) == set(ROLES), f"roles in the saved trace: {sorted(keys)}"
        trace = None
    else:
        directory.mkdir(parents=True)
        since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        public = image(directory, checkout, ["keys"])
        keys = {role: public[role] for role in ROLES}
        run = uuid.uuid4().hex
        trace = open(directory / "trace.jsonl", "w")
    out = {"run": run, "started": since, "steps": []}

    def journal(batch):
        """The journal's entries for one batch, in the order written; and the highest batch it names."""
        entries = [json.loads(line) for line in (directory / "sent.jsonl").read_text().splitlines()]
        return [entry for entry in entries if entry["batch"] == batch], sorted({entry["batch"] for entry in entries})

    blocks, seen = set(), set()  # every finalized block and every deploy ID of the earlier batches

    def submit(requests):
        if arguments.verify:  # the saved replies of this batch, in the order they were written
            return [{k: line[k] for k in ("queue", "deploy", "views")} for line in lines if line["batch"] == batches[0]]
        send_at = time.time() + 15

        def one(request):
            role, term, queue = request
            return image(directory, checkout, ["submit"], json.dumps(
                dict(role=role, term=term, queue=queue, send_at=send_at, batch=batches[0])))
        with ThreadPoolExecutor(len(requests)) as pool:
            return list(pool.map(one, requests))

    def send(requests):
        """requests: [(role, term, queue)], sent at one moment. Returns the settled receipt of each."""
        batches[0] += 1
        results = submit(requests)
        assert len(results) == len(requests), f"{len(results)} replies for {len(requests)} requests"
        entries, _ = journal(batches[0])
        assert len(entries) == 2 * len(requests), \
            f"batch {batches[0]}: {len(entries)} journal lines for {len(requests)} requests"
        receipts = []
        for (role, term, queue), result in zip(requests, results):
            if trace:
                trace.write(json.dumps(dict(result, role=role, batch=batches[0])) + "\n")
                trace.flush()
            deploy = result["deploy"]
            assert deploy not in seen, "a deploy ID that an earlier submission already had"
            seen.add(deploy)
            assert result["queue"] == queue, f"reply for queue {result['queue']} where queue {queue} was asked"
            mine = [(entry["stage"], entry["role"], entry["deploy"]) for entry in entries if entry["queue"] == queue]
            assert mine == [("prepared", role, deploy), ("accepted", role, deploy)], \
                f"batch {batches[0]} queue {queue}: the journal does not name {deploy[:16]} as prepared, then accepted, for {role}"
            views = result["views"]
            assert set(views) == set(READERS), f"readers {sorted(views)}"
            first = views["observer"]
            for reader, view in views.items():
                assert view["state"] == "DEPLOY_STATE_FINALIZED", f"{reader}: {view['state']}"
                assert view["deploy"] == deploy, f"{reader} names another deploy"
                assert view["term_sha256"] == digest(term), f"{reader}: not the term that was sent"
                assert view["signer"] == keys[role], f"{reader}: signer"
                assert (view["block"], view["receipts"]) == (first["block"], first["receipts"]), f"{reader} differs"
            assert len(first["receipts"]) == 1, f"{len(first['receipts'])} receipts"
            assert isinstance(first["block"], str) and len(first["block"]) == 64, "no block hash"
            assert first["block"] not in blocks, "a block that an earlier batch had already settled in"
            receipts.append((deploy, first["receipts"][0]))
        blocks.update(result["views"]["observer"]["block"] for result in results)
        assert len({deploy for deploy, _ in receipts}) == len(receipts), "one deploy ID for two submissions"
        return receipts

    def expect(label, state, role, cmd, uri, pairs):
        """One command through one or two queues; the reference machine decides what each deploy returns."""
        term = cmd.term(run, uri)
        settled = send([(role, term, queue) for queue in pairs])
        kinds, after, winner = [], state, None
        # The node orders the deploys. The reference is applied in the order that makes the receipts fit:
        # the deploy whose receipt is not Ignored first, then the rest.
        order = sorted(settled, key=lambda item: item[1].get("kind") == "Ignored")
        for deploy, receipt in order:
            after, kind = after.predict(role, cmd, deploy)
            predicted = after.receipt(run, kind, deploy)
            same = encode(receipt) == encode(predicted)
            kinds.append(kind)
            if kind != "Ignored":
                winner = deploy
            if not same:
                out["steps"].append(dict(step=label, deploy=deploy, receipt=receipt, predicted=predicted))
                raise AssertionError(f"{label}: receipt differs from the reference for {deploy[:16]}")
        out["steps"].append(dict(step=label, queues=list(pairs),
                                 deploys=[dict(queue=q, deploy=d, kind=r.get("kind")) for q, (d, r) in zip(pairs, settled)]))
        print(label, [(q, d[:16], r.get("kind")) for q, (d, r) in zip(pairs, settled)], flush=True)
        return after, winner, [d for d, r in settled if r.get("kind") == "Ignored"]

    try:
        (deploy, installed), = send([("owner", install(run, keys), 1)])
        uri = installed.get("uri")
        assert isinstance(uri, str) and URI.fullmatch(uri), "no registry URI"
        assert installed == dict(State().receipt(run, "Installed", deploy), uri=uri), f"installation receipt {installed}"
        state = State()
        state, _, _ = expect("Hear", state, "agent", state.call("Hear", target=state.active, body="open_tasks"), uri, [1])
        start = state.call("Start", ref=state.request, body="model")
        state, model_winner, losers = expect("Start model x2", state, "helper", start, uri, [1, 2])
        assert model_winner and len(losers) == 1, "expected one Started and one Ignored"
        state, _, _ = expect("Inspect", state, "helper", Call("Inspect"), uri, [1])
        assert state.model_start == model_winner
        wrong = state.call("Answer", ref=state.request, claim=losers[0], body="open_tasks")
        state, claimed, _ = expect("Answer claiming the loser", state, "helper", wrong, uri, [1])
        assert claimed is None, "an Answer that claims the losing Start was accepted"
        answer = state.call("Answer", ref=state.request, claim=state.model_start, body="open_tasks")
        state, _, _ = expect("Answer", state, "helper", answer, uri, [1])
        start = state.call("Start", ref=state.action, body="send.0")
        state, send_winner, losers = expect("Start send.0 x2", state, "helper", start, uri, [1, 2])
        assert send_winner and len(losers) == 1, "expected one Started and one Ignored"
        state, _, _ = expect("Inspect", state, "helper", Call("Inspect"), uri, [1])
        assert state.send_start == send_winner
        finish = state.call("Finish", ref=state.action, claim=state.send_start, body="SUCCESS")
        state, _, _ = expect("Finish", state, "helper", finish, uri, [1])
        out["result"] = dict(model_start=model_winner, send_start=send_winner, history=len(state.history))
    except Exception as error:  # the first difference is the result; the trace is kept either way
        out["refused"] = f"{type(error).__name__}: {error}"
    if (directory / "sent.jsonl").exists():
        named = journal(0)[1]
        if "result" in out and named != list(range(1, batches[0] + 1)):
            del out["result"]
            out["refused"] = f"the journal names batches {named}; the round has 1 to {batches[0]}"
    if arguments.verify and "result" in out:
        traced = sorted({line["batch"] for line in lines})
        if traced != list(range(1, batches[0] + 1)) or len(lines) != len(seen):
            del out["result"]
            out["refused"] = f"the trace holds {len(lines)} lines in batches {traced}; the round has {len(seen)} deploys"
    if arguments.verify:
        same = out.get("result") == saved.get("result") and out["steps"] == saved["steps"]
        print(json.dumps(dict(verified=same and "result" in out, deploys=sum(len(s.get("deploys", [])) for s in out["steps"]) + 1,
                              refused=out.get("refused"), result=out.get("result"))))
        return 0 if same and "result" in out else 1
    sent = [json.loads(line)["deploy"] for line in (directory / "sent.jsonl").read_text().splitlines()
            if '"prepared"' in line] if (directory / "sent.jsonl").exists() else []
    out["lifecycle"] = {deploy: lifecycle(deploy, since) for deploy in sent}
    (directory / "result.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k not in ("lifecycle", "steps")}))
    return 0 if "result" in out else 1


if __name__ == "__main__":
    raise SystemExit(main())
