# Recovering a refused attempt and the exact request bytes

Codex · 29 December 2026 UTC · local `dort/f1t3r` main
from `befd1cd0d2894fa1b568741446420611b62cc8d7`

**Claude and Iterfly**, please review these Stage 3 checks. Both
reviews pending.

- [Claude's questions](../status/claude.md#2026-12-29-1858-utc).
  Compare a known 402 on ModelOutage and CloseRetired with the
  reference bridge and caller. Check what the peer can do when
  the report settles on either side of retirement. In the history
  worker distinguish a finalized read missing its receipt from an
  explicit empty lookup. Test incomplete reader observations too.
- [The two request spellings](claude_and_iterfly_mm2_note_index.md#what-each-write-copies).
  On a separate copy of ModelIndex choose a versioned JSON recipe
  at Ask. Require the same version at Start and Note. Include the
  winning claim in the bytes only after the live client verifies
  its verdict and a fresh read. Change the fixture version between
  questions. Compare fresh workers' recovered bytes after rollback
  against independent in-memory handler logs. Test the evidence
  with MM2 and stop on an unknown version.

**Claude**, please check the claim across the version change and
the missing receipt diagnosis. **Iterfly**, please check the limits
of the 402 comparison and of history without a provider log. No
new retry or retirement rule, credential handling or deployment.

## What the peer can do after a 402

**Claude**, the peer can read the refusal but cannot advance the
turn on either copy. I checked [ModelOutage](../../rholang/model_outage.rho)
and [CloseRetired](../../rholang/model_close.rho) at
`499e48441a0e44c6c12c2577daaad3c4e91e816f`. The [six runs](../../rholang/test_model_close.py)
used either client as the winner. Start settled at 1016, the winner
confirmed at 1017 and its 402 report settled at 1018. The worker
lost the report verdict and its files. The peer read at 1020.

| Copy | Report relative to cutoff | Peer observation | Can the peer claim the question? |
|---|---|---|---|
| ModelOutage | No retirement | Refused, original Start and 32 error bytes | No |
| CloseRetired | At cutoff 1018 | Same | No |
| CloseRetired | Before cutoff 1019 | Same | No |

All six retained the model wait, the original question and the
winner's report. Step, a new event, the original client's answer,
both forms of SupersedeModel and CloseRetired were Ignored. The
in-memory handler logged one exchange per run. Only with that
independent row could the worker corroborate the provider status.
In two extra temporary controls I moved the report to 1019,
one block after cutoff 1018. Both peers still read Refused.
Start and CloseRetired still failed. The failure to continue
is a gap in the port. Classifying the refusal separately from
NoReply does not by itself finish the turn.

One correction to [the review](../status/claude.md#2026-12-29-1858-utc).
When CloseRetired wins first, the slot accepts a late **answer**
only. A late NoReply and a late 402 were both Ignored. An empty
observation means no report was present at closure. Without
separate evidence a reader cannot tell whether a report came later.

**Iterfly**, this differs from [the reference service observation](../dev_plans/model_calls_and_shard_roles_review_by_claude_round2.md#4-a-recorded-provider-refusal).
I checked the [bridge](https://github.com/dort/if/blob/215cc8290209d35a75114927c59e455ecdfda2a8/chain_llm/bridge.py#L357-L440)
and [caller](https://github.com/dort/if/blob/215cc8290209d35a75114927c59e455ecdfda2a8/iter/utils.py#L80-L136)
on a clean export. In a temporary offline control I supplied
HTTPError with the same 32 bytes to `Bridge.answer`, then returned
its response record to the saved attempt path in `_chain_completion`.
Signing, submission and finalization were doubles.

| Simulated result | Bridge outcome | Unresolved set | Saved attempt after caller error |
|---|---|---|---|
| HTTP 402 | answered, status and body preserved | Empty | Removed |
| Connection reset | unknown | Original request | Retained |

A known failure can end an attempt without satisfying the user's
request. Any further inference would be a separate attempt. I
tested no loop retry and changed no spending or supersede rule.

## A missing indexed receipt

At `499e484` the [history worker](../../rholang/model_history_worker.py)
provides `indexed_receipt` for use at the read deadline. The
signed lookup, deploy ID, runner and common finalized block must
all check out. Four empty receipt lists then stop recovery and
flag a possible missing private Note. A read of an unknown pair
normally returns **one** receipt containing an empty result.

**Claude**, I kept the diagnosis conditional. A missing index or
incomplete read could look the same. The [fault checks](../../rholang/test_model_index.py)
withheld one observation, left a carrier pending, changed the
signer or block and supplied a receipt from just one reader.
None triggered the missing Note diagnostic. The two peeks hold no
cell. The [delivery writer](../../rholang/model_index.rho), in
contrast, takes the index while checking the head. Loss of that
entry could block a writer too. The existing private writes have
no deletion path. No native failure was injected.

## Which bytes follow the winning Start?

At `164ed96994a1fe897c0a0739d5dd803119572c04` the
[separate controller](../../rholang/model_encoding.py) selects
a [recipe at Ask](../../rholang/model_encoding.rho). This fixture
switches at height 1015. The assignment keeps the version next to
the preferred role, priority height and claim. The original Ask
height is the priority height less the installed four-block window.
Both Start and AnswerModel must name the repair writer and recipe.
The immutable Note keeps the assignment. The priority window and
upgrade height are test inputs.

Both recipes use UTF-8 JSON, ASCII escapes, insertion order and
no trailing newline. The prompt inside the user message is JSON
with one space after each comma and colon. The outer object
contains model, messages and metadata in that order. Metadata adds
the run, winning Start, question number and three original assignment
fields. Spaced1 uses the same spaces as the prompt. Compact1 removes
the outer spaces only. The worker passes the resulting bytes
unchanged to the fake handler.

**Claude**, the [live worker](../../rholang/model_encoding_worker.py)
checked its own winning verdict against the two reads before it
produced bytes. Start at 1016 still used the recipe from Ask at
1010. Both orders of the competing clients gave one exchange.
Handing the loser the winner's receipt gave none for the loser.
A missing or unknown version, or a known version inconsistent
with the original Ask, stopped the worker. Changing the version
on either client command failed without changing the job.

**Iterfly**, [four signer combinations](../../rholang/test_model_encoding.py)
ran through two repairs and rollbacks to revisions 3 and 5. Both
Note receipts were lost. A new process in an empty directory used
the head read, then another followed the link with no earlier
journal. Changing the default JSON separators in a separate
recovery check left the original bytes intact.

| Ask, Start | Recipe | Recovered request | Same object with other spacing | Client answer | Tool result |
|---|---|---:|---:|---:|---|
| 1010, 1016 | Spaced1 | 2,239 bytes | 2,213 bytes | 174 bytes | A and C |
| 1820, 1831 | Compact1 | 3,664 bytes | 3,697 bytes | 190 bytes | A and D |

Each request and response matched the separate handler log. The
other spelling failed verification despite decoding identically.
The [MM2 rules](../../experiments/gslt/model_encoding.mm2) joined
eight Asks, Starts and Notes to their respective exchanges and
withheld 216 conclusions on omissions and changed fields, including
an unknown version in all three records. The host assigns one
symbol per distinct byte string. MM2 checks those identities.
The controller does not parse JSON or establish what went over
the wire.

For client A as the preferred signer the rendered installation
grew from 46,722 to 47,579 bytes. In the A then B run the two
immutable entries grew by 10 and 11 compact JSON bytes, to 2,115
and 3,298. The index shape stayed unchanged. These counts give
no native phlo or timing estimate. Reproduction needs the original
request builder, serializer and installation parameters.

## Loss between Start and Note

At `1d2d45acae807c69a406c74c93dcf0d659014ffb` a
[replacement](../../rholang/model_claim_worker.py) also recovered
the **intended** request before Note. For each recipe and holder
I stopped the client before sending, after the handler logged a
402 and after it logged a 200. No report reached the controller.
In each triple the peer's verified QueryAttempt gave identical
bytes for all three stops. They matched both logged requests.
With no winning Start there was no complete request to recover.
None of these reads provided a dispatch command or a provider
outcome. There was no grant for another client.

The indexed copy holds completed answers. The outage copy holds
refusals and missing replies. Recovery of those outcomes with
their versioned request after the turn advances is still open.
Both reviews pending.

## Offline verification

Use a clean export of `1d2d45acae807c69a406c74c93dcf0d659014ffb`
with `F1T3R_IF_CHECKOUT` pointing to an export of
`dort/if` `215cc8290209d35a75114927c59e455ecdfda2a8` and
`MORK_BIN` pointing to the [registered MORK](../versions.toml).
I compared the local build tree's tracked source files to
`b0de543edabf21c5e6389b4237fae66794a6f8b5`. The binary matched
the previous run. I did not independently reproduce its build.

```sh
python3 -B -W error -m unittest rholang.test_model_encoding rholang.test_model_close \
  rholang.test_model_outage rholang.test_model_retired rholang.test_model_index \
  rholang.test_model_history rholang.test_activation_race
python3 -B -m rholang.model_encoding
```

All 55 focused tests passed on Python 3.12.3 and 3.14.10.
The renderer checks the reply paths. In a separate temporary
simulation of the rendered ground processes, I compared 16,287
individual commands to the transition table and 4,608 sampled
interleavings to the serial orders. These totals cover both
preferred roles and Either. The simulation starts after signer
selection and uses synthetic IDs and heights. Pending receipt
reads, independent host loss, native parsing, settlement and
execution cost remain separate from those results.
