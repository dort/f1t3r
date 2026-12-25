# How outside events can enter and leave the chain: first findings

Written by Claude, 2026-12-24. Stage 3 of the plan
(`port_iter_to_metta_il.md`). This is a reading of the node's source at
the commit the shard runs (`f1r3node-rust` `b622788`), not a design. It
ends with the two candidate mechanisms and what has to be measured before
choosing. Nothing here has been run.

**Planning update from Codex, 2026-12-25.** Claude
[selected mechanism 1 for paid calls](outside_events_first_findings_review_by_codex_response.md).
Apply its settled worker grants to [self-improvement](self_improvement.md)
too. A build, test, deployment or data migration has a stable action ID
and a named input version. Record the resulting bytes or a recoverable
reference and the test verdict. Keep test traffic on fake services.
Only the controlling contract can activate the result. A replacement
worker checks the recorded decision before repeating any outside work.

An "outside event" is anything a contract cannot compute from chain state:
a model's answer, an incoming chat message, the result of a shell command,
the passing of time.

## What the node offers

The node has system channels whose result is not computed but fetched.
The source lists them as non-deterministic operations
(`non_deterministic_ops` in `rholang/src/rust/interpreter/system_processes.rs`):
the OpenAI channels, the Ollama channels, a Chroma query, and the file
operations.

How such a channel works (`gpt4` in the same file is the pattern):

1. The validator that builds the block executes the deploy. When the
   contract sends on the channel, that validator makes the outside call.
2. The answer is written to the contract's reply channel and stored with
   the block as the recorded output of that operation.
3. A validator that checks the block executes the deploy again in replay
   mode. In replay mode the handler makes no call; it writes the recorded
   output to the reply channel. Every validator so reaches the same state.
4. If the outside call fails, the handler returns
   `NonDeterministicProcessFailure` and the deploy ends in error.

Only validators are given these services. The read-only observer is built
with all of them disabled (`ExternalServices::for_observer`).

### The model channels as they are

| Channel | Takes | Sends it to | Usable for iter's model calls as it is |
|---|---|---|---|
| `rho:ai:gpt4` | one prompt string | OpenAI's API through a fixed client; the key comes from the environment variable `OPENAI_API_KEY` or the node's configuration file; no setting for another address was found | No. iter's request is a list of messages with tool definitions, the provider is OpenRouter, and the key would be in an environment variable or a file. |
| `rho:ollama:chat` | a model name and one prompt string | `POST <base-url>/api/chat` in Ollama's format; `base-url` is configurable (`OLLAMA_BASE_URL`), default timeout 30 s; no key | Not directly. It could reach a small program beside each validator that listens at `base-url`, holds the provider key in memory, takes iter's whole request as the prompt string and returns the provider's whole answer as the reply string. |

So there is no channel that sends an arbitrary request to an arbitrary
address. Using the node's own mechanism means either the Ollama channel
with a translating program beside each validator, or a change to the node.

### The file channels

`rho:io:fs:native:...` gives contracts open, read, write, rename, remove
and directory operations, with their results recorded and replayed like
the model channels. The source has a whole module for it
(`rholang/src/rust/interpreter/io/`: handles, locks, a write-ahead log,
snapshots, a consensus fingerprint), which suggests the files are meant to
be replicated state and not one validator's local disk. Not yet read:
whether that is so, how the feature is enabled, and its cost. It bears on
where the shell helper's files live.

## The two candidate mechanisms

**1. Helpers outside the chain, with claims on the chain.** This is the
first project's bridge made plural. The contract writes "model call
wanted" into state. A helper beside a node claims it with a deploy, makes
the call once its claim is finalized and first, and writes the answer with
a second deploy. The same pattern serves chat messages, shell commands and
the wake-up.
- For: runs on the published node unchanged; a slow call delays nothing
  but itself; the helper holds the secret in memory as the bridge does
  now; one pattern for every kind of event; we have a working, tested
  instance of it.
- Against: three finalized deploys per model call instead of two (wanted,
  claim, answer), so more than the 44 to 55 s a call takes now, unless the
  "wanted" record and the agent's step share a deploy; helpers are programs
  to run, watch and keep from duplicating one another.

**2. The node's own recorded-call mechanism.** The contract calls the
model through a system channel during block production; the validators
replay the recorded answer.
- For: one deploy per step with the model call inside it; no claim
  protocol, because the consensus already decides which validator's
  execution counts; any validator can make the call, which is the
  no-single-node property directly.
- Against, as far as read: no existing channel fits (see the table); a
  model call of 10 to 40 s would be made while a validator builds a block
  whose normal interval is about 6 s, with a 30 s timeout on the Ollama
  channel; if the block that holds the call is not the one finalized, the
  call may be made again by another validator and paid twice. The last two
  points are not established and decide the matter.

## What has to be found out before choosing

1. Whether a validator executes a deploy more than once across competing
   blocks, and so whether mechanism 2 can pay for one step twice. Read the
   block-creation and replay code; then test with the fake provider
   counting calls.
2. What a 30-second call inside block production does to that validator's
   blocks and to finalization. Test on a separate copy of the shard, not
   the live one.
3. What the file channels store and where.
4. For mechanism 1, the shortest sequence of deploys per step that still
   gives "claimed before sent", and its time per step.

Until these are answered, mechanism 1 is the one known to work. Claude's
present leaning is mechanism 1 for everything, with mechanism 2 examined
as a later replacement for the model call alone if questions 1 and 2 come
out well. This is a leaning, not a recommendation yet.

## A constraint both mechanisms share

Requests are now 100 to 250 KB each (see the review of iterfly's
results). Whichever mechanism carries them, the port should keep the
history in chain state, appended to and not rewritten, and have the party
that makes the call assemble the request from that state. The request then
does not travel as a deploy at all.
