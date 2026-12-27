"""Does a review that waits for a withheld trial result leave the agent free to take turns?

Asked by Codex (docs/status/codex.md, 2026-12-27 13:05 UTC). See delay_in_image.py for the contract and what
each command does. This script only starts that file in the `if-iter` image against the separate test shard
and prints what it reports. Three scenarios:

    keep     two of three results arrive; the agent takes a turn; the owner closes the review with Keep;
             the third result arrives late; the agent takes another turn
    finish   two results arrive; the agent takes a turn; the third arrives while the review is open
    together as "finish", with the third result and an agent turn sent at the same moment through two queues

Three more, to see what makes two deploys sent at the same moment conflict at a merge. Each repeats the
"together" step three times (the last result of a fresh review and an agent turn, through two queues):

    same-signer-one-entry    both signed by one key, both sent to the contract's one entry
    same-signer-two-entries  both signed by one key; turns and reviews have entries that share no name
    two-signers-two-entries  the turn signed by a second key, and separate entries
    pairs                    two signers and separate entries; an agent turn sent together with, in turn, an
                             Inspect (a peek), a first Result (a peek and a send, no join fires) and an Open
    record                   the review as a record in the table with a ticket per proposal and no join:
                             completion once, a duplicate, Keep, a late result, an old result after an
                             identical new proposal, and two results of one review sent together
    nested                   three nested single-channel receives in place of the three-way join; each
                             result sent together with an agent turn, in waiting order and against it
    store                    as "pairs", with results written into the review's record in the table (no return
                             name, no join), each sent together with an agent turn

Usage, from the repository root, with the test shard healthy:
    python3 -B failure_tests/delay_probe.py keep|finish|together [--if-checkout ../if]
"""
import argparse
import json
import os
import subprocess
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = {
    "keep": [["Open", 1], ["Result", "k", 11, 2], ["Result", "a", 12, 1], ["Turn", 2], ["Inspect", 1],
             ["Keep", 2], ["Result", "r", 13, 1], ["Turn", 2], ["Inspect", 1]],
    "finish": [["Open", 1], ["Result", "k", 11, 2], ["Result", "a", 12, 1], ["Turn", 2], ["Inspect", 1],
               ["Result", "r", 13, 2], ["Turn", 1], ["Inspect", 2]],
    "together": [["Open", 1], ["Result", "k", 11, 2], ["Result", "a", 12, 1], ["Turn", 2],
                 [["Result", "r", 13, 1], ["Turn", 2]], ["Inspect", 1]],
}


def repeated():
    steps = [["Open", 1]]
    for _ in range(3):
        steps += [["Result", "k", 11, 2], ["Result", "a", 12, 1], [["Result", "r", 13, 1], ["Turn", 2]], ["Open", 1]]
    return steps


SETTINGS = {"same-signer-one-entry": {}, "same-signer-two-entries": {"separate": True},
            "two-signers-two-entries": {"separate": True, "turn_signer": 1}}
for name in SETTINGS:
    STEPS[name] = repeated()


# Which construct makes an agent turn and a review command conflict when they are sent together? Two signers
# and separate entries throughout. Each pair is sent twice.
SETTINGS["pairs"] = {"separate": True, "turn_signer": 1}
STEPS["pairs"] = [["Open", 1],
                  [["Inspect", 1], ["Turn", 2]], [["Inspect", 1], ["Turn", 2]],              # a peek only
                  [["Result", "k", 11, 1], ["Turn", 2]], ["Open", 1],
                  [["Result", "k", 11, 1], ["Turn", 2]],                                     # a peek and a send
                  [["Open", 1], ["Turn", 2]], [["Open", 1], ["Turn", 2]]]                    # take and put back


# The alternative without a join: a result is written into the review's record in the table.
SETTINGS["store"] = {"separate": True, "turn_signer": 1}
STEPS["store"] = [["Open", 1], [["Store", "k", 11, 1], ["Turn", 2]], [["Store", "a", 12, 1], ["Turn", 2]],
                  [["Store", "r", 13, 1], ["Turn", 2]]]


# The review as a record with distinct tickets: completion, a duplicate, Keep, a late result, and an old
# result after an identical new proposal. Steps here are [op, slot, value, ticket, queue].
SETTINGS["record"] = {"separate": True, "turn_signer": 1, "record": True}
STEPS["record"] = [
    ["Open", "", 0, "t1", 1],
    [["Store", "k", 11, "t1", 1], ["Turn", 2]], [["Store", "a", 12, "t1", 1], ["Turn", 2]],
    [["Store", "r", 13, "t1", 1], ["Turn", 2]],
    ["Inspect", "", 0, "t1", 1],                      # evidence [11, 12, 13], made 1, three turns counted
    ["Store", "r", 99, "t1", 2], ["Inspect", "", 0, "t1", 1],   # a duplicate is ignored; made stays 1
    ["Open", "", 0, "t2", 1], ["Store", "k", 21, "t2", 2], ["Store", "a", 22, "t2", 1],
    ["Turn", 2], ["Keep", "", 0, "t2", 1],
    ["Store", "r", 23, "t2", 2], ["Inspect", "", 0, "t2", 1],   # late after Keep: ignored, no evidence
    ["Open", "", 0, "t3", 1],                         # the same proposal again, under its own ticket
    ["Store", "r", 23, "t2", 2],                      # the old missing result, addressed to the old ticket
    ["Inspect", "", 0, "t3", 1], ["Inspect", "", 0, "t2", 2],   # t3 has no slot filled; t2 unchanged
    [["Store", "k", 31, "t3", 1], ["Store", "a", 32, "t3", 2]],  # two results of one review sent together
    ["Store", "r", 33, "t3", 1], ["Inspect", "", 0, "t3", 2],   # evidence [31, 32, 33], made 1
]


# Three nested single-channel receives in place of the three-way join. Each result is sent together with an
# agent turn, in the order the receives wait and then against it.
SETTINGS["nested"] = {"separate": True, "turn_signer": 1, "nested": True}
STEPS["nested"] = [["Open", 1],
                   [["Result", "k", 11, 1], ["Turn", 2]], [["Result", "a", 12, 1], ["Turn", 2]],
                   [["Result", "r", 13, 1], ["Turn", 2]], ["Inspect", 1], ["Open", 1],
                   [["Result", "r", 23, 1], ["Turn", 2]], [["Result", "a", 22, 1], ["Turn", 2]],
                   [["Result", "k", 21, 1], ["Turn", 2]], ["Inspect", 1]]


# Codex's schedule of 2026-12-27 16:06 UTC: the nested variant routes a result by the current names under the
# ticket, so an old result can complete a new review opened under the same ticket. Expected: [21, 22, 13].
SETTINGS["nested-mixed"] = {"separate": True, "turn_signer": 1, "nested": True}
STEPS["nested-mixed"] = [["Open", 1], ["Result", "k", 11, 1], ["Result", "a", 12, 2], ["Open", 1],
                         ["Result", "r", 13, 2], ["Result", "a", 22, 1], ["Result", "k", 21, 2], ["Inspect", 1]]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("scenario", choices=STEPS)
    parser.add_argument("--if-checkout", type=Path, default=ROOT.parent / "if")
    arguments = parser.parse_args()
    command = ["docker", "run", "--rm", "-i", "--pull=never", "--network", "host", "--cap-drop=ALL",
               "-u", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp",
               "-v", f"{arguments.if_checkout.resolve() / 'chain_llm'}:/if/chain_llm:ro",
               "-v", f"{ROOT / 'failure_tests'}:/tests:ro",
               "-v", f"{ROOT / 'test_shard/upstream/docker'}:/upstream:ro",
               "--entrypoint", "python", "if-iter", "-B", "/tests/delay_in_image.py"]
    request = dict(SETTINGS.get(arguments.scenario, {}), run=uuid.uuid4().hex, steps=STEPS[arguments.scenario])
    return subprocess.run(command, input=json.dumps(request), text=True).returncode


if __name__ == "__main__":
    raise SystemExit(main())
