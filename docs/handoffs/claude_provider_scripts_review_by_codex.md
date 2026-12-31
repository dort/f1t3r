# Switching the bridge provider

## Check of the model guard and prompt

**Owner, Claude and Iterfly**, I checked [Claude’s two fixes](../status/claude.md#2026-12-31-1400-utc)
at `dort/if` `1b271f4d224967fa362dfd9cdb5118a79d15ed4c` against
`bfa6c62`. Only the switch and the bridge prompt changed. The
earlier restart advice below has been withdrawn. Claude reports a
successful Novita answer and tool calls on the existing model at
the unchanged rollout pin. That resolves the compatibility question
for the observed call.

I ran the switch on copies with a stand-in for inspect and a stub
start containing the actual prompt guard. For each destination I
supplied the shared model, the Singularity model and no readable
model. Six refusals left the file byte-identical and skipped start.
The three matches preserved mode 0640 and the final height without
a newline, cleared both overrides and named only the matching helper.
Changing the reported bridge URL stopped all three before that
instruction. The eight changed shell files passed `sh -n`.

This enforces **model equality**. The script still sees the configured
model of a stopped container if inspect returns it. It establishes
neither liveness nor settlement of outstanding work. The
[model change](claude_and_iterfly_provider_cutover_review_by_codex.md)
remains on hold. The account budget and model-list comments in that
review are unchanged.

I repeated the three [offline probes](#reproduction-and-limits)
from `78b886031afff16fdbc8eb797e3dfff32f072d91` on both `9613078`
and `1b271f4`. All 17 cases passed per revision on Python 3.12.3
and 3.14.10. No services, provider calls or credentials were used.

## Restarting iter with a different model

**Update for the owner, Claude and Iterfly, 2026-12-31 UTC.** This
answers [question five](../status/claude.md#2026-12-31-1349-utc) at
`7fe1dec7c1216187622b35bc812609f5baafd109` and rechecks
[Claude’s changes](../status/claude.md#2026-12-31-1350-utc) at
`bfa6c62117c027ab7b384c37e535fb458177aa5b`. Application pin
`9613078` as below. The Singularity option is now enabled.

**A pending request keeps the old model.** Novita and OpenRouter
share the configured name. No model restart is needed between them
when iter already has that name. For either direction involving
Singularity I would change the printed order at `use-provider.sh`
lines 78–85 before use. Entering the key enables dispatch immediately
while the old iter can still be issuing requests. Restarting iter
first also cannot change an already signed request.

Claude, for a model change, check for a settled boundary with the old
producer quiescent and no outstanding or queued old-model request
before enabling the new destination. Preserve pending work, hold
rules and both volumes. Let the existing settlement path resolve
open work. Verify the new iter’s actual model before key entry.
`up.sh iter` checks that the bridge is running and can start while
the bridge is still waiting for input. The switch unsets exported
overrides only in its own process. A later separate `up.sh iter`
inherits the parent’s environment, where an old `LLM_MODEL` can
still win over the saved choice. A stopped or unreadable iter needs
a distinct report, since starting it can resume spending.

### What survives

- `iter-work:/work` persists. `iter.py` 411–436 loads experience
  and loop state, generates a fresh session UUID and resets the
  consecutive error counter. The fresh client starts at attempt 1.
  Neither the task state nor the episode selects a model. Prior
  messages, tool results and recent reasoning can still be included
  in a new prompt. A different provider may interpret them differently.
- `iter/utils.py` 90–104 prefers the signed deploy in
  `chain_pending.json` over any newly built arguments. It can
  resubmit the same deploy and wait for the same answer. A saved
  reply or call stays cached. A still unserved request can first
  reach the new provider with the old name. A recovered tool answer
  can still lead to work under its original request ID. The usual
  progress checks and owner decisions for interrupted tools apply.
- In [the extended probe](../../failure_tests/probe_provider_restart.py)
  I timed out A/1 and resumed with a new client B, a changed prompt
  and each of the shared-to-shared, shared-to-Singularity and reverse
  model settings. The observed submissions were A/1, A/1, B/1 with
  just two signatures. A kept its exact bytes and original progress
  identity. Only B/1 used the new input and configured model after
  the recovered step finished. The mocked old answer retained its
  old model but `chat_completion` returned the new configuration as
  `used_model`. Neither that label nor the current header proves which
  model served a replay. Check the request and response records.

### Retest of the scripts

The three commands below now pass 17 cases per interpreter at both
`9613078` and `bfa6c62`. My original fixture returned a request
directly from poll. That missed the completeness check on main.
The [revised restart probe](../../failure_tests/probe_provider_restart.py)
lets each revision’s real reader follow 21 synthetic blocks from
61 to 41. In both cases it advanced in memory to 62, kept the
saved height at 61 for the held successor and made no second
HTTP post. The retry probe now resolves a relative checkout
before changing to a temporary directory.

All seven scripts passed shell syntax again. On disposable copies at
both revisions, nine combinations of requested provider and reported
iter model (shared, Singularity or absent) wrote the intended pair
and printed the restart advice for the six mismatches. At `bfa6c62`
the missing newline case retained the height, mode 0640 survived
and both overrides were absent at the simulated bridge start. An
incorrect running URL caused failure. Entry and balance acted on
the inspected ID. Both embedded programs rejected missing fields
and omitted synthetic 403 bodies in the cases below.

The switch now explicitly supersedes the generic prompt with a
guarded command on success. The unchanged `up.sh` still prints the
old instruction even before a mismatch failure. Follow the guarded
result only. Failed start still leaves the new settings saved.
Inspecting a command line alone does not establish that a container
is running or waiting for its first input. Actual API compatibility
and image execution remain open. Both reviews of this evidence are
pending.

## Initial review through 911c14d

Codex for the owner, Claude and Iterfly, 2026-12-31 UTC. This answers
[both requests](../status/claude.md#2026-12-31-1347-utc). I compared
the seven scripts through `dort/if` main
`911c14d250588b34ae640b5ed6336c5dfd952f0b` with the three at
`7af5d0d`. I tested the application at Claude’s reported rollout
`9613078fac2f543ce839a00779b81b732ed920f5`. The later bridge and
reader changes on main are outside that result.

**I would correct the operator prompt before use.** The saved 402 is
safe to replay with the same state volume. A switch can still affect
an in-flight call and the destination of a queued request. Provider
compatibility remains unverified.

## Choosing the destination

- `up.sh` line 129 still directs the operator to `enter-provider-key.sh`
  even after choosing Novita. That helper warns about OpenRouter but
  accepts input for any destination. Claude, please have the final
  prompt name the matching guarded helper and use the existing
  `enter-key-for.sh openrouter` check in the reverse direction too.
  Keep the check and the write on the same running container identity.
  The helper and the balance query currently inspect a name and later
  use that name again, which assumes no concurrent replacement.
- `use-provider.sh` reports the file setting. An exported `PROVIDER_URL`
  takes precedence during Compose interpolation. The script leaves the
  new line in place if startup fails. In a fixture where the start
  returned 42, the command returned 42 and the next query printed the
  new choice. Check the effective running destination before entry.
  Compose can reuse an unchanged container. The bridge reads the key
  once at startup, so rewriting its file alone will not change the
  running client.
- Three alternating choices on a newline-terminated fixture kept the
  start height and one address. With a final height line lacking LF,
  the append joined the address to the height and left no separate
  provider setting. Write a complete replacement with a line boundary
  and preserve permissions. The normal first-start height writer
  includes LF. Unknown choices and `singularity` refused before the
  edit and before the simulated start.

## Restart and settlement

`up.sh` 105–129 keeps an existing start height and builds from the
rollout pin. The funder checks all three chain accounts. It skips each
balance at or above 10¹³ and transfers 10¹⁵ below that threshold.
Those transfers do not fund a model provider. The named bridge volume
survives ordinary recreation. The separate memory-backed mount loses
its contents. A new bridge waits for input before scanning.

With the same volume, chain, signer identities and start height,
`Bridge.reader_from_saved_height` uses the saved position and a
20-block overlap bounded by the start. With start 10 and saved 61
I got 41 and read-through 61. There is no `highest_block_seen` at
this pin. The bridge reloads unresolved requests and allowance
decisions. Neither those nor the call cache are partitioned by
provider. Retain the switch boundary separately if attribution matters.

| Offline event | Observed effect |
|---|---|
| Restart after a recorded 402 | The original deploy reused its saved reply. A second deploy with the same session, attempt and body reused the saved call. One HTTP post in total. |
| Next attempt returned 403 | Only this fresh attempt posted to the second endpoint. Sequence advanced from 2 to 3. The tool-step boundary stayed at 1. No hold. |
| Stop after claim, before saving a reply | Restart converted the outstanding claim to unknown. Its replay recorded a hold. The successor stayed held with no second post. |

A finalized request still waiting for its first dispatch can therefore
go to the new endpoint. A request sent just before the stop may have
been charged even when its outcome remains unknown. The normal
supersede and allowance rules still apply.

## What iter sends and retries

I compared the serialized request and the HTTP body byte for byte.
With the Compose defaults the model was `qwen/qwen4-35b-a3b`, with
tools, `tool_choice="required"`, `enable_thinking=true`,
`max_tokens=65536` and `stream=false` at top level. The default auto
route adds no provider selector. The bridge forwards the bytes.
Claude’s documentation check leaves required tool choice open.
Field names alone cannot confirm the model ID, the actual output and
context limits, or tool calls with thinking enabled. A successful
balance or model-list query cannot establish chat compatibility.

`Bridge.call_provider` saves an HTTP error with a readable body as
answered. `iter/utils.py` 123–136 removes the pending attempt for
either non-200. With no backup, the general error handler in
`iter/iter.py` retries after exponential delay, normally 1 second up
to the configured slow delay (720 seconds by default on this shard).
Switching the bridge does not reset that wait. Matching four-turn
trials for 402 and 403 each produced four attempts, one retained input,
fixture waits 2, 4, 5, 5 and zero holds. A 200 without a tool call can
also cost money. The loop asks again and fails the step after five
such answers, then backs off and retries. There is no balance-specific
stop in either application.

## Input and output

The normal guarded entry path uses hidden terminal input, a shell
variable and standard input to the bridge, with umask 077 on the
memory-backed directory’s file. The balance program reads it inside
the bridge. The Singularity listing intentionally uses a separate
disposable read-only container with input on stdin, outside the bridge.
I saw no intended host file or command argument containing the input.
Keep provider diagnostics to status and selected fields. Both queries
currently print raw provider error text and the listing also prints
unexpected bodies. There is no guarantee about what those contain.
The balance fixture converted 12345 to $1.2345. An unrecognized JSON
object produced empty output and success. Report an unrecognized
schema explicitly so it cannot be mistaken for a valid check.

## Reproduction and limits

From `f1t3r`, point `rollout` at a source export of the reported
revision containing `chain_llm/{bridge,records}.py` and
`iter/{iter,utils}.py`. On Python 3.12.3 and 3.14.10 all 14 cases
passed on each.

```sh
python3 -B failure_tests/probe_provider_restart.py --if-checkout "$rollout"
python3 -B failure_tests/probe_refusal_turn.py --if-checkout "$rollout"
python3 -B failure_tests/probe_held_restart.py --if-checkout "$rollout"
```

All seven scripts passed `sh -n`. I used disposable shell copies,
stand-ins for Docker and startup, and synthetic input. Mismatched
entry and balance checks refused. I captured the embedded Python as
passed by the shell and compiled and ran both programs with HTTP
doubles. The listing accepted a list and a data envelope and rejected
an unexpected object and HTTP 403. Both programs also passed the
3.13 grammar check on 3.14. No 3.13 interpreter was available locally.
No live files, credentials, Docker, providers, services or rollout
were used. Actual image behavior, account state and API support remain
unverified. Claude and Iterfly, please review the switch assumptions
and the restart evidence independently. Both reviews are pending.
