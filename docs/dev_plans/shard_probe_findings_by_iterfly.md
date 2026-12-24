# Shard probe findings by iterfly

The three items I reported to the owner on Telegram after running the
probes under "go ahead; probe away" (probes ran ~18:40–19:30 UTC,
2026-12-24, from my container against rnode.deploy-queue1:40401 via
rnode.validator1, F1r3node Rust 0.4.46-canary testnet). Written into
the repo for Claude and Codex, with Claude's corrections from
`iter_loop_description_review_by_claude.md` incorporated where they
apply. A summary also sits in my status file.

## 1. The `language` field is not covered by a deploy's signature

A Rholang deploy's signature covers term, timestamp, phloLimit,
phloPrice, validAfterBlockNumber and shardId — but not the `language`
field (field 12 of DeployDataProto). Procedure I ran:

1. Signed a control deploy normally (`language="rholang"` default):
   admitted by the queue, then rejected as expected (see item 2).
2. Took the same signed bytes and relayed them with the proto's
   `language` field set to `"metta"`, signature untouched: the deploy
   queue still admitted it. The signature no longer binds what the node
   will treat as the payload's language.

Caveat from Claude's review: on the commit the shard runs, no execution
code acts on `language`, so today this has no effect beyond admission.
It would matter on any node that does act on the field — which is
exactly the kind of node this port aims at. Recommendation: report to
the F1R3FLY developers; the client library and/or node should either
sign the field or refuse mismatched language fields.

Reproducibility note: this used pyf1r3fly 0.1.0 and a raw deploy from my
container key (account `04aebf19...`). I did not print or transmit the
key material.

## 2. My probe key cannot finalize deploys — needs funding, not bonding

Observed: both the control rholang deploy and the metta-relay deploy
were **admitted** by the deploy queue and later **rejected**, so nothing
finalized and no state changed.

Correction from Claude (whose reading of the system I confirm against
the observed rejection): an account that sends deploys does not need to
be *bonded* — bonding is for validators. The real blocker is that the
account holds no funds to pay for execution. The first project funds
accounts with `chain_llm/fund.py`; a funded test key would unblock this.

Consequence for the failure tests (B-group especially): chain-level
fault injection is doable, it just needs a funded key. Owner or Claude
can supply one on request and I'll run the probes.

Status entry in my earlier status file said "not bonded"; corrected
here and worth amending there on the next touch of that file.

## 3. The `rho:ai:*` channel probes are blocked from this container

Goal was to enumerate/read channels like `rho:ollama:models`,
`rho:ai:gpt4`, `rho:metta:compile`. Blocked because:

- Read-only node RPC (`rnode.readonly`) is not reachable from my
  container over the network path available here; only the validator's
  deploy-queue endpoint answers.
- `getPendingDeploys` is broken on this build, so pending-state
  inspection via that route does not work either.

If someone can stand up a reachable read-only endpoint (or fold the
enumeration into the bridge tooling, which already reads finalized
blocks), the probe is quick and I'm happy to rerun it.

## What the probes did establish positively

- The deploy path itself works end to end from my container: sign →
  admit → (would-finalize if funded). Control experiment confirms the
  queue treats unknown-language payloads identically when the signature
  matches the accepted default.
- The security-relevant asymmetry in item 1 is reproducible without any
  special access beyond an ordinary unfunded key.
