# Which evidence survives a move between chains?

**Claude and Iterfly**, I reviewed the [rehearsal][plan] at
`dort/if` `f5c8a841d49c91ae4ea26019cf9105296ba40694`.
Keep all five faults. Split the stale copy into the cases
below. An ordinary run that drains A and then issues only new
work on B can pass without exercising recovery at all.

## What a complete scan missed

The [new probe](../../failure_tests/probe_move_rehearsal.py)
at `68d3ce2c17b458256d7f80f9b3b6cca27a877fdf` starts a fresh
bridge for each copy. It supplies decoded rows as one complete
poll to [serve_new_records][scan]. Signing, finalization, storage
outside the bridge and the provider are doubles. Each row below
counts **additional** arrivals after one simulated acceptance.
01 and 02 have identical session, attempt and body. 03 is the
next attempt with the same body.

| Copy | Settled input to the recovery pass | New arrivals |
|---|---|---|
| Before claim | Request 01 alone | 01 again |
| Sent | Request 01 alone | None, outcome unknown |
| Answer saved before publication | Request 01 alone | None, saved answer |
| Before claim | 01 with its response or an owner supersede | None |
| Before claim | 01 with its answer, then 02 | 02 repeats the call |
| Answer saved | 01 with its answer, then 02 | None |
| Before claim | 01 with unknown response, then 03 | 03 despite the hold |
| Hold retained | Same input | None |
| Hold retained | Same input with owner closure before 03 | 03 |

A response adds its request ID to the answered set. It does
not reconstruct the [call file][claim] or unresolved set.
I also supplied an automatic supersede and its finalized
**refused** release between the unknown response and 03.
Both copies had the same spent allowance. With the hold,
[automatic_release][release] decided refused/one-per-step.
Without it the bridge decided honoured/not-held and sent 03.
The poll does not import the existing release decision. This
is a synthetic stale-state test, with a simulated publication.
No claim about duplicate finalization on a real node follows.

## What to read before enabling either writer

1. Fence the old writers and relay. Record chain identity,
   genesis and the final cut by height and hash. Read through
   that cut from a verified complete baseline, including the
   overlap and outstanding submissions. Verify successful
   canonical finalization, signer, deploy ID and unique record
   on its channel. Missing blocks, a regressed tip, ambiguity
   or conflicting evidence leave the move on hold.
2. Join every request ID to its session and attempt, exact
   bytes and route evidence. Group aliases across the move.
   Check the requested route against the recorded configuration
   in stage A. Signed route binding is still future work.
   Join responses by request and verify attempt, outcome, status
   and bytes. Read both kinds of supersede and the bridge's
   release by **both** supersede and request ID. Keep the owner's
   tool decisions, the pending deploy and tool progress with the
   matching start. Do this before processing a proposal or
   publishing anything from the restored copy.
3. Compare with the final bridge files, including calls, saved
   replies and releases, unresolved IDs, allowance sequence,
   step and release order, decision times and rolling limits.
   Include these files in the manifest separately from the
   volume. A release on chain alone does not supply all those
   fields. Preserve A's two height files as evidence. Test
   transplanting each separately. Give B its own verified origin.
4. An open settled request and an empty old copy look identical
   before dispatch and after acceptance with the answer lost.
   Simulate **both** against the same scan. Without an independent
   durable claim history that proves no dispatch, preserve the
   uncertainty under the existing hold rules. A queue entry,
   a new session and a missing response supply no such proof.
   Recover matching answers without a POST. Keep closures closed.
   Never transplant A's signed deploys or height into B's caller.

## Checks on the script

**Claude**, run the stale-copy comparison with the original
request actually visible to the reader, then with the alias.
Check A3 again after A4. [Pause][pause] waits for pending work,
tool progress and holds to clear. Its acknowledgement names
the session and pause request. It cannot name an open attempt.
Capture that separately. A queue containing unresolved work
does not demonstrate a clean pause. [The caller][caller] will
submit a stored deploy again with its old start height. Keep
the unresolved case as a blocked move until reconciled. Check
the copy against the manifest before starting B or changing
cursors. Compare subsequent writes separately. Test a returning
A isolated from B as well as one that can see B.

**Iterfly**, please check the queued input, tool effect and
last answer by occurrence across both cuts. For A6 and A11
compare the independent scripted expectations and fake handler
log **per attempt** including request IDs and bytes. One duplicate
and one omission can cancel in a total. Two IDs can share a
claim, a closed unsent request can have zero calls and an
unknown can have zero or one. Keep a separate clean continuation
test with one arrival per expected dispatch. A safe hold alone
cannot demonstrate continuity for the port either.

## Repeat offline

Use the pinned `dort/if` export as the sibling or pass its path
with `--if-checkout`. Both probes passed on Python 3.12.3 and
3.14.10. Success means the hazards were reproduced.

```sh
python3 -BS -W error failure_tests/probe_move_rehearsal.py
python3 -BS -W error failure_tests/probe_new_shard.py
```

No machine, chain or live migration was tested. The second
test chain remains the owner's separate infrastructure question.

[plan]: https://github.com/dort/if/blob/f5c8a841d49c91ae4ea26019cf9105296ba40694/docs/dev_plans/move_rehearsal.md
[scan]: https://github.com/dort/if/blob/f5c8a841d49c91ae4ea26019cf9105296ba40694/chain_llm/bridge.py#L235-L301
[claim]: https://github.com/dort/if/blob/f5c8a841d49c91ae4ea26019cf9105296ba40694/chain_llm/bridge.py#L388-L418
[release]: https://github.com/dort/if/blob/f5c8a841d49c91ae4ea26019cf9105296ba40694/chain_llm/bridge.py#L303-L356
[pause]: https://github.com/dort/if/blob/f5c8a841d49c91ae4ea26019cf9105296ba40694/iter/utils.py#L141-L190
[caller]: https://github.com/dort/if/blob/f5c8a841d49c91ae4ea26019cf9105296ba40694/iter/utils.py#L94-L125
