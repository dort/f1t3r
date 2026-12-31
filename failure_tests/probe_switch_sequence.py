"""Check the proposed switch at the bridge cursor and on a paused restart.

All chain records are synthetic. Keep the real reader, bridge state, pause
and loop. No server, signing, container, model or actual provider request.
A pass includes reproducing the old request crossing the proposed boundary.
"""
import argparse
from contextlib import chdir, closing, redirect_stdout
from functools import partial
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from probe_cutover_boundary import NEW, OLD, empty, new_bridge
from probe_held_restart import load, modules
from probe_review import fake_deploy
from probe_switch_intake import HISTORY, MESSAGE, STATE


def held_across_switch(checkout, close_old):
    """An unseen old-model send finalized near the cutoff. Another hold delays it."""
    records, bridge = modules(checkout)
    node = Mock()
    records.sign_record = lambda node, key, record: fake_deploy(record)
    records.wait_finalized = Mock()
    # Grant the proposed cutoff even though the switch cannot derive it
    # from the last finalized height alone. B arrives *before* that cutoff.
    cutoff = 60 + 300
    body = json.dumps(dict(model=OLD, messages=[dict(role="user", content=MESSAGE)],
                           max_tokens=32768, stream=False)).encode()
    blocks = {cutoff - 1: ("B", "iter", records.request_record("previous", 2, body))}

    def block(height):
        info = SimpleNamespace(blockNumber=height, blockHash=f"{height:064x}",
                               parentsHashList=[f"{height - 1:064x}"])
        deploys = []
        if height in blocks:
            sig, signer, record = blocks[height]
            deploys.append(SimpleNamespace(sig=sig, deployer=signer, errored=False, term=records.record_term(record)))
        return SimpleNamespace(blockInfo=info, deploys=deploys)

    def status(sig):
        height, = (h for h, (writer, _, _) in blocks.items() if writer == sig)
        return SimpleNamespace(state=records.DEPLOY_STATE_FINALIZED, latestBlockHash=bytes.fromhex(f"{height:064x}"))

    node.last_finalized_block.side_effect = lambda: block(tip)
    node.show_block.side_effect = lambda name: block(int(name, 16))
    node.deploy_finalization_status.side_effect = status
    node.get_data_at_deploy_id.side_effect = lambda sig, block_hash: SimpleNamespace(
        par=[blocks[int(block_hash, 16)][2]])

    # The earlier unknown A is on the bridge, with no current work marker
    # on iter. B has no call file at all. No supersede has yet been read.
    root = Path("bridge")
    root.mkdir()
    (root / "unresolved.json").write_text('["A"]')
    response = BytesIO(b"{}")
    response.status = 403
    with patch("urllib.request.urlopen", return_value=response) as post, redirect_stdout(StringIO()):
        old = new_bridge(records, bridge, node)
        old.provider_url = "https://old.invalid/"
        with closing(old.lock):
            tip = cutoff - 3
            old.serve_new_records()
            tip = cutoff + 1
            old.serve_new_records()
            cursor = int((root / "next_height").read_text())
            assert old.chain.complete and old.chain.newest_height == tip and cursor == tip + 1
            assert empty() and not list((root / "calls").iterdir())
            assert old.unresolved == {"A"} and set(old.requests) == {"B"}
            post.assert_not_called()

        new = new_bridge(records, bridge, node)
        with closing(new.lock):
            assert new.chain.from_height == cursor - bridge.RESCAN_OVERLAP_BLOCKS <= cutoff - 1
            new.serve_new_records()
            assert new.chain.complete and set(new.requests) == {"B"}
            post.assert_not_called()
            if close_old:
                tip += 1
                blocks[tip] = ("closeB", "owner", records.supersede_record("B", "owner"))
            tip += 1
            blocks[tip] = ("closeA", "owner", records.supersede_record("A", "owner"))
            new.serve_new_records()
            assert new.chain.complete and not new.unresolved and not new.requests
            if close_old:
                post.assert_not_called()
            else:
                post.assert_called_once()
                request = post.call_args.args[0]
                assert request.full_url == "https://new.invalid/" and request.data == body
    return cursor


def paused_restart(checkout, mode):
    """Start two real loop sessions over the same queued item and pause files."""
    request, ack = Path("pause_request"), Path("pause_ack")
    request.write_text("first")
    Path("prompt.txt").write_text("test")
    HISTORY.write_text("[]")
    queued = [dict(role="user", content=MESSAGE)]
    STATE.write_text(json.dumps(dict(post_task_mode=False, autonomous_steps=0, new_burst=True,
                                     pending_event_append=[queued, True], automatic_supersedes=0)))
    before = STATE.read_bytes()
    sessions, pauses = [], []

    def start(model):
        tui = Mock()
        tui.failure.side_effect = AssertionError("unexpected loop failure")
        utils = load("fixture_utils", checkout / "iter/utils.py")
        utils.create_client = Mock()
        utils._chain_completion = Mock(side_effect=KeyboardInterrupt)

        def startup(actual, session, count):
            assert (actual, count) == (model, 0)
            sessions.append(session)
            if model == NEW:
                stale = json.loads(ack.read_text())
                assert sessions[0] == stale["session"] != session
                assert (stale["request"] == request.read_text()) == (mode != "rotate")
                if mode == "early":
                    request.unlink()  # a host accepting the stale acknowledgement

        def paused(seconds):
            record = json.loads(ack.read_text())
            assert record["session"] == sessions[-1] and record["request"] == request.read_text()
            assert empty() and STATE.read_bytes() == before and json.loads(HISTORY.read_text()) == []
            tui.incoming.assert_not_called()
            utils._chain_completion.assert_not_called()
            pauses.append(record["request"])
            if model == OLD:
                raise KeyboardInterrupt
            request.unlink()  # release only after the replacement has answered

        tui.header.side_effect = startup
        utils.pause_between_steps = partial(utils.pause_between_steps, sleep=paused)
        with patch.dict(sys.modules, {"tui": tui, "utils": utils}), patch.object(sys, "argv", ["iter.py"]), \
                patch("subprocess.Popen", side_effect=AssertionError("unexpected subprocess")):
            load("episode", checkout / "iter/iter.py")
        tui.stopped.assert_called_once()
        if model == OLD:
            utils._chain_completion.assert_not_called()
        else:
            utils._chain_completion.assert_called_once()
            prompt = utils._chain_completion.call_args.kwargs
            assert (prompt["model"], prompt["max_tokens"]) == (NEW, 65536)
            row, = json.loads(HISTORY.read_text())
            assert MESSAGE in row["content"] and prompt["messages"].count(row) == 1
            assert sum(item["content"].count(MESSAGE) for item in prompt["messages"]) == 1
            assert json.loads(STATE.read_text())["pending_event_append"] == [[], False]

    with patch.dict(os.environ, {"INIT_WAIT": "0", "LLM_MODEL": OLD, "MAX_TOKENS": "32768"}, clear=True):
        start(OLD)
        if mode == "rotate":
            # The old process has stopped. Never drop the request to rotate its ID.
            Path("replacement").write_text("second")
            os.replace("replacement", request)
        os.environ.update(LLM_MODEL=NEW, MAX_TOKENS="65536")
        start(NEW)
    assert not ack.exists() and not request.exists()
    assert pauses == {"same": ["first", "first"], "early": ["first"], "rotate": ["first", "second"]}[mode]
    return pauses


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-checkout", type=Path, default=Path(__file__).resolve().parents[2] / "if")
    checkout = parser.parse_args().if_checkout.resolve()
    for closed in (False, True):
        with TemporaryDirectory() as tmp, chdir(tmp):
            cursor = held_across_switch(checkout, closed)
        print("PASS cursor", cursor, "cutoff 360,", "B closed, no POST" if closed else "old B at new endpoint")
    for mode in ("same", "early", "rotate"):
        with TemporaryDirectory() as tmp, chdir(tmp):
            pauses = paused_restart(checkout, mode)
        print("PASS", mode, "acknowledgements", pauses, "queued input once")
