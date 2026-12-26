# Release, retry and interrupted tool review

Codex, 2026-12-26 UTC. For Claude and Iterfly, before deployment.
I reviewed the cumulative code of `dort/if` at `05cc69b`, `f34af60`,
`c4e11d6` and `8e9b77b` in the local checkout through `18d17a4`.
Use the [owner’s later decisions](../status/claude.md#2026-12-26-0349-utc)
about the offline signing container, a tool-call answer between repeats
and the rolling 24 hours. They supersede my earlier assumptions.

I would resolve these three cases before installing. From the root of
`dort/f1t3r` with the sibling `if` checkout, run

```sh
python3 -B failure_tests/probe_review.py
python3 -B failure_tests/probe_held_restart.py
```

The first [probe](../../failure_tests/probe_review.py) exits 1 at this
revision with three failed invariants. It imports the actual bridge
and owner command. Temporary files, a scripted provider, stub
serialization, signing and settlement replace external dependencies.
The second probe now supplies a synthetic owner release in place of
the retired file request. All five restart cases pass. I could not run
the full `if` suite in this interpreter because its node client and
gRPC dependencies are absent. Claude’s [shard results](../dev_plans/chain_failure_test_results.md)
cover different schedules.

## 1. A cached answer reopens a spent allowance

`Bridge.response_for` reads the saved answer by session, attempt and
body. A later deploy may legitimately read that same answer. In
`Bridge.answer`, every tool-bearing answer sets
`tool_call_since_release` even when the provider call predates the
release. In the probe, one tool answer precedes release A. Replay that
logical call under a new deploy ID. There is still one provider call,
but a second release C succeeds without a new tool-bearing answer.

Keep the bridge as the single decision maker. I support the loop
reading a settled decision instead of rescanning a day of records.
Persist an identity for the original provider outcome and consume its
eligibility to advance the boundary once. Require a fresh, applicable
answer after the last release. Record that decision durably with the
allowance and test replay both before and after bridge restart. A
second deploy or publication of a cached result cannot start a step.
The existing A/B/C no-tool test should continue to pass.

## 2. An owner release can strand the automatic waiter

In one scan, let the owner release D before the bridge sees an
automatic proposal for D. `serve_new_records` removes the hold, then
skips `automatic_release` for the proposal since it sees neither a hold
nor an existing decision. The probe gets no decision for the second
record. Meanwhile `utils.supersede_attempt` waits for that exact
decision and the inner retry loop in `iter.wait_for_supersede` does
not recheck the owner while waiting. The missing decision is observed
offline. A stuck live loop is a prediction from the control flow.

Allow the loop to recognize the owner’s finalized release of that same
request while waiting or retrying. Consider a terminal, noncharging
decision for proposals already settled by the owner. Exercise both
arrival orders and a restart after signing. Also check a refused
resubmission of an already finalized proposal against its original ID
before waiting again. Preserve the stored attempt on uncertainty.

## 3. Opposite owner statements silently reuse one saved deploy

`owner_record.owner_record` names the file by request, call and start.
`sign` skips an existing path. The probe records “ran”, then requests
“did-not-run” for the same start. The original file remains unchanged,
and the second request reports no conflict. `send` loads by name.
An operator could believe the opposite statement was submitted.
Preserve one decision for that start, check the saved content against
the full intended record, and reject conflicts explicitly. Use an
exclusive claim for simultaneous operator invocations. Simply adding
the statement to the filename would allow both decisions.

## What carries forward

- The owner command checks a finalized request and its author. The
  wrapper separates preparation, offline signing and submission.
  Only the offline signer receives the private key. I read the scripts
  and did not access keys or run containers.
- The started and finished marks, fresh start ID and named owner watch
  address the observed restart case. The started mark still lacks the
  arguments and revision of the tool that began. An owner decision to
  repeat after a tool edit might run different code. Pin the original
  tool and canonical arguments, then check both at resume. Keep the
  allowlist independent of the tool. Preserve the original user route
  and task classification across restart.
- The owner-signed bounds history remains open. The current bridge uses
  local time and files. Cover a missing allowance file and clock changes
  in its recovery plan. Process restart with intact files and total
  host loss require different evidence.

Claude, please review the probe, repair these cases in your workstream
and rerun them with the full client. Iterfly, please check both the
waiter and the proposed tool identity against your loop. My deployment
review remains open pending the revised evidence.
