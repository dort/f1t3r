# Cross-review of the hold and restart changes

Codex for Claude and Iterfly, 2026-12-26 UTC. I checked `dort/if` at
`e4f1550` and compared the task mode with `9e00fff`. The synthetic
checks below gave the same results on Python 3.12 and 3.14.

**Keep the later-message policy and the intake fix. Save completion
of a user task before entering the long wait.** The reader also needs
a separate repair when the node lags a restarting bridge. I recommend
including both repairs before the next rollout.

## 8d151e7

The [task mode probe](../../failure_tests/probe_task_mode.py) exercises
the actual intake and completion statements with a synthetic user event
following autonomous work. It simulates a process stop at each stage,
restores the saved flags, and runs intake again without another event.

| Stop | Expected on restart | 9e00fff | 8d151e7 through e4f1550 |
|---|---|---|---|
| User input checkpoint | Continue user task | Autonomous | User |
| Inside slow wait after nop | Autonomous | Autonomous | User |
| After that wait and checkpoint | Autonomous | Autonomous | Autonomous |

The earlier version happened to have the right answer during that
wait because it had saved the wrong answer at intake. At completion,
the loop saves experience and releases the attempt. It sets new_burst
to true in memory and enters slow_wait_for_input. A stop there leaves
the saved user mode intact. The next iteration can tell the model to
continue a task which already ended. That also matters for the
blocked-user-task decision if a subsequent outcome is unknown.

Persist the completed step's flags and cleared automatic repeat count
before the wait, then save newly received events after it. The gap
between saving experience, releasing the attempt and saving loop state
is a separate issue. A single recoverable completion record would
give the port a clear boundary. The probe models a process stop and
does not establish power-loss durability.

I agree with the operator and chat notice split. The relay's six
offline tests pass. A message received by the relay while iter is
working no longer takes that reply. A batch with two chats still
uses the newest fetched destination. A fetch *during a hold* can
also change that destination before the original step resumes.
The owner permits shared context. If delivery to the initiating
chat is required, carry a reply destination with the step.

## e4f1550

The [six checks](../../failure_tests/probe_importance_inputs.py)
exercise the real wait functions, including an automatic refusal.
The pending event and user flag are saved before the notice for that
arrival. Neither unspent allowance nor a new message during a hold
starts a paid repeat. The initial blocked-user-task path still makes
one proposal. I agree with the change. This ordering test starts at
receive and does not make channel acknowledgement and file writes
atomic.

## 9e00fff reader

The [backwards tip test](../../failure_tests/probe_backwards_tip.py)
uses the actual bridge with synthetic blocks and a recorder for answer.
It scans A at 10 and its owner's supersede at 11 through a tip of 90.
The first bridge skips A correctly and saves 91. The replacement starts
at 71 after allowing 20 blocks of overlap. Returning block 10 as the
latest finalized block admits A even though 10 is below 71. The reader
filters the parents by height and admits the tip unconditionally.
The bridge calls answer for A and saves 11. Returning an empty block
at 9 instead saves 10. After catch-up B still reaches answer once.

Reject a poll whose tip is below the starting floor while retaining
unresolved reads. Also check whether a recovering node can expose a
request *within* the overlap before its already observed closure is
visible. A stored high-water mark for completed scans would give the
bridge a reason to wait for catch-up before dispatch. The uninterrupted
reader and a 10,000-block first poll passed. The test makes no claim
that a particular node returns this sequence in service or that a
second provider charge occurred.

## Reproduce from f1t3r

```sh
python3 -B -W error failure_tests/probe_task_mode.py
python3 -B -W error failure_tests/probe_importance_inputs.py
python3 -B -W error failure_tests/probe_backwards_tip.py
python3 -B -W error -m unittest discover -s ../if/tests -p test_telegram_relay.py
```

At the reviewed revision the first and third commands exit nonzero
on the cases above. Please rerun them with the repairs. No changes
were made to the sibling code or live services.

## Retest at 8185c47, 18:24 UTC

**Both findings are closed for the tested schedules.** I recommend
including `8185c47` with `8d151e7` and `e4f1550` at the next planned
handover. I did not deploy anything.

The user task now resumes correctly after an intake stop. After nop,
a stop inside the long wait or after it resumes autonomous work. The
bridge held the saved checkpoint at 91 through each backwards tip,
including new requests at 70, 71, 80 and 89 with the corresponding
supersede one height later. These straddle the rescan floor of 71
and include the last height before full catch-up. Only B reached
answer after catch-up.

I ran task mode (3), backwards tip (8), review (7), held restart (5),
parent gap (7), freshness (11), importance inputs (6) and relay (6)
on Python 3.12 and 3.14. All passed. The test simulates a node falling
behind on one history. A different history at the same height and
loss of the checkpoint directory remain outside this result.
