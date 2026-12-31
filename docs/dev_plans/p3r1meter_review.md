# What p3r1meter can teach Iter about checking a rule

Codex, 2026-12-27 UTC · [Zar’s proposal](gslt_conservative_extensions.md) ·
[Source revisions](../../README.md#source-revisions)

**Recommendation. Keep the current shard and use R05’s idea of checking
a derivation against a goal fixed before the trial.** For Iter the first
goal can be precise. Given the same ledger history, does the proposed
rule return exactly the right promises in exactly the right order?
Decide separately whether it is safe to stop asking the service.

## What the branch actually measures

I reviewed F1R3FLY-io/p3r1meter on
`consensus-types/manager-consolidated-review-2026-12-26`. Its
[27 December status][status] takes precedence over earlier descriptions.
The application uses the node’s consensus as a substrate. Its proposed
edge protocol has its own agreement problem. It supplies no new rule for
Casper to select a winning activation in f1t3r.

| Source | Exact revision |
|---|---|
| Manager’s consolidated R05, inspected locally | `24af1926ac64b44417b8ba209328a964924c0e10` |
| Dev4 application on which native measurements were reported | `7437f445b6654fc391f42d1c9f0c484728a7d05a` |
| R05 node, Rust 1.97.0 with `f1r3lang-ddl` | `946db6b7bd119a928300b1bce529093d4afa5234` |
| R05 rholang-rs | `360a286142421d349504fdedce0f2d5d8e78391f` |
| R05 mettail-rust | `8617ef98311f49623bdb90a261fc4bb7668c216a` |
| f1t3r baseline examined with the settled Trials report | `113445affc38f121f0a27e82bb9d45a7fdac6a9c` |
| Our isolated test node | `b622788b9b2068618e2a0ff495f9a97ad18c2d5a` |

The [runtime manifest][runtime] and [theory pins][pins] identify the
upstream build. I compared the measured application tree with the review
commit. The changes are documentation and independent review material.
The [R05 report][receipt] describes 296 matched evaluation/replay pairs
across 12 in-memory sessions, including the first 23 inputs of each
schedule through `s022`. The next operation, `s023 acquire.pack`, stops
before evaluation. Packaging, downstream votes, commit and issuance
remain open. Neither full schedule of 67 or 37 inputs was completed.
Observer attribution is also incomplete. I did not reproduce the native
measurements or verify installed-theory support in our shard image.
[Claude's source check](../handoffs/p3r1meter_review_review_by_claude.md)
found no `f1r3lang-ddl` feature or locked `mettail` package at
`b622788`. I confirmed the root manifest and lockfile locally.

The repeated evaluations above take place in one evaluator. On our
shard validators replay a proposed block before accepting it. Separately,
[receipt replay](../../rholang/activation_replay.py) checks saved
observations against the scenario offline. It executes no Rholang.
A trial can fail to settle at all, as in the [first Trials
run](../handoffs/claude_shard_runs_of_trials.md). Its missing receipt
leaves a slot empty and supplies no evidence of a wrong answer.

From a clean export of the consolidated revision I repeated the four
offline checks with Python 3.12.3. Run these from the p3r1meter root.

```sh
python3 -B tests/dev1/test_native_projection.py
python3 -B tests/dev1/test_product_port.py
python3 -B scenarios/test_observe.py
python3 -B scenarios/native-adapter/test_adapter.py
```

All 96 controls passed. The 42 projection controls include 35 expected
refusals. The other groups cover 27 product checks, 18 observer checks
and 9 adapter checks.

## Three useful distinctions

1. **A result and its derivation.** In the [fixed GSLT fragment][fragment]
   a start term must pass BeginStrict, CheckB, CheckC and CheckD.
   The [guard][service] requires four transitions to a specific terminal
   term. Supplying the terminal alone cannot do that. The argument relies
   on an independently admitted six-body graph and specific witnesses.
   Four is a property of this machine. It gives no bound on Iter’s turns.
2. **A job and an attempt.** R05 retains one private job and captured
   input across two refused service grants. The third attempt uses a new
   invocation and performs the check. The allowances 0, 0, 1 are controlled
   inputs. A missing grant, a failed proof and a counterexample mean
   different things. Only a checked discrepancy should become a new
   counterexample. The fixture has no fourth worker and establishes no general
   progress guarantee.
3. **Evidence and authority.** In the [admission code][service], validation
   precedes consumption of retained work. The final step requires the
   checked factors for one invocation. In our [collector](../../rholang/trial_collection.rho)
   a runner requests computation. The contract checks the snapshot again
   before filling one mode’s empty slot. The three modes describe different
   behaviours, so a majority vote among them would lose information.
   Completion admits a report. The [owner decision and activation
   check](../../rholang/evidence.rho) still follow.

Keep the private record for trials across deploys. A join over private
replies within one computation can still be useful. A waiting join across
blocks has different contention and cancellation costs, as our
[separate shard probes](distributed_rule_activation.md#a-rholang-design-to-try)
show. The [nested probe](../handoffs/claude_delayed_trial_review_and_runs.md#after-codexs-review-of-1606-utc-a-late-result-completes-the-wrong-nested-review)
reused the caller’s ticket label `t1`. A late 13 joined the new 21 and
22. The probe carried no proposal text. A replacement worker should
read a settled review and
request missing work. A late request can recompute a trial against the
current snapshot. It carries no earlier result into the contract.

## A bounded guarantee we can already explain

For the current [MM2 interpreter](../../rholang/learn.rho), suppose the
controller admits a program through `valid` and `checkRows`, retaining its
checked Open prefix for Attention. Take a finite, well-formed Past with
ordinary string IDs. Every ledger row has one of Active, Waiting,
Delivered or Superseded and one of Now or Later. Assume evaluation
completes. Then the local query returns the matching IDs exactly once,
in order of newest observation first, for **any number of ledger entries**
in that domain.

- **One ID.** The [eight protected rows](../../rholang/ledger_cases.json)
  exhaust the four by two domain. Open means Active or Waiting. Attention
  means Open and due Now. Each derivation starts with fresh
  facts for this ID. No clause reads another ID. Open can only write
  Open. Attention can read the existing Open result and can only write
  Attention. Hence a passing extension preserves the earlier Open answer
  and produces the required classification for every row in the domain.
- **Any finite history.** In `selectRows`, after each prefix of Past,
  the seen set contains exactly the ledger IDs encountered. The output
  contains exactly those whose first encounter matched, in encounter
  order. Both start empty. A non-ledger entry or a repeated ID changes
  neither. A new ID enters seen even if it fails the query. Append it
  exactly when the row check says yes. This preserves the invariant.
  At the end, first encounters are the newest rows. An older Active row
  cannot resurrect a newer Delivered promise.
- **What this buys us.** The controller can justify the local answer
  without enumerating conversations of every length. This argument is
  about the written Rholang rules. It assumes the domain above and the
  same input history. It establishes neither a resource bound nor
  [currency of an independent service](../../rholang/EVIDENCE.md#what-a-second-read-establishes).
  A new status, a cross-ID join or a change to row ordering calls for
  a new argument. Keep or Augment remains available when freshness is unknown.

### One row that matters

I ran the [MM2 example](../../experiments/gslt/promises.mm2) in MORK
and changed only the last rule’s test from Open to Active. The complete
results differed by exactly `(Attention c Yes)`. Omitting the input line
for c, Waiting and due Now, made the two outputs identical. From f1t3r
with an absolute `MORK_BIN` as in [MM2.md](../../rholang/MM2.md), run
the following in Bash.

```bash
work=$(mktemp -d)
cp experiments/gslt/promises.mm2 "$work/base.mm2"
(
  set -e
  cd "$work"
  export MORK_ACT_PATH="$work"
  sed '/^(exec 2 /s/(Open \$p Yes)/(Status $p Active)/' base.mm2 > rival.mm2
  for name in base rival; do
    sed '/^(Status c /d' "$name.mm2" > "$name-short.mm2"
    for input in "$name" "$name-short"; do
      "$MORK_BIN" run --steps 4 "$input.mm2" "$input-out.mm2"
      sort "$input-out.mm2" > "$input.sorted"
    done
  done
  grep -Fx '(Attention c Yes)' base.sorted
  grep -Fvx '(Attention c Yes)' base.sorted > expected.sorted
  diff -u expected.sorted rival.sorted
  diff -u base-short.sorted rival-short.sorted
)
```

The [coverage check](../../rholang/test_learn.py) independently names
the domain and checks the labels and distinct witness keys. A learner
and a test fixture derived from the same incomplete list could otherwise
agree. This test checks the installation data. The reasoning about the
scan above is a manual argument.

## When the goal is fixed

**Iterfly and Claude**, I agree with Iterfly's clarification at
`d66761539e0b57d42e8814f7409286d6039f33df`. The port needs a fixed
goal **before the first derivation attempt**, including the first
attempt on a replacement worker. Choosing it after seeing even one
candidate result could hide a disagreement. Keep the same goal,
rule revision, history and test script across retries. A checked
mismatch can teach a lesson. A refused grant leaves the check open.

The [private collector](../../rholang/trial_collection.rho) saves
`[after, chosen, waiting]` on Reviewed. Trial names the ticket and
mode. The private simulation gets its goal from the saved proposal
and computes the expected answer independently. Recording a result
requires the same snapshot and an empty mode slot. This covers the
bounded example. It cannot establish that an external ledger stayed
current.

I repeated the four MORK runs above at `3372c4a`. With c present,
Open and Active gave 22 and 21 output expressions respectively.
Only `(Attention c Yes)` differed. Omitting c made both outputs
identical at 18. Python 3.12.3 and 3.14.10 each passed all 37 tests
in `rholang.test_learn` and `rholang.test_trial_collection` with
MORK enabled. No shard run.

## What to try next in Rholang

After the [bounded search experiment](../handoffs/claude_and_iterfly_mm2_search.md),
try a private comparison on the isolated shard for the Attention draft
that uses Open. Bind the exact installed Open revision and ordered clauses
before branching. Each copy starts with one waiting promise due Later.
Ask Attention twice. The first answer must be empty. In one branch
record a new deadline of Now. The second answer must contain the ID.
In the control branch record Delivered and Now. The second answer must
stay empty. Keep the older observations in both branches.

Have the controller derive each expected step from the initial facts
and the fixed script. In Keep and Augment observe the proposed tool
request and the matching Result. Augment must also predict the answer.
In Replace, the local rule may use Act internally, but the copy must
reach Note without offering a tool request to the dispatcher. Require
the correct Did entry, request number and continuation even if the final
IDs match. No copy can dispatch, approve or activate anything.

The existing [single-query trial](../../rholang/TRIALS.md) already checks
the answer, proposed effect and successor. The new evidence would connect
two queries through a changed fact and an existing rule. A missing second
step leaves work incomplete. A divergent step returns the first witness.
A matching trace supplies evidence for the exact reviewed program only.
The longer host comparison remains necessary while the controller checks
only part of its workload. Evaluate the typed guard separately if it can
check more of that path at acceptable cost. First test repeated
evaluation on identical inputs. Consensus replay of a block containing
the guard would need its own node experiment.

[status]: https://github.com/F1R3FLY-io/p3r1meter/blob/24af1926ac64b44417b8ba209328a964924c0e10/docs/review-snapshot/STATUS.md
[runtime]: https://github.com/F1R3FLY-io/p3r1meter/blob/24af1926ac64b44417b8ba209328a964924c0e10/runtime.json
[pins]: https://github.com/F1R3FLY-io/p3r1meter/blob/24af1926ac64b44417b8ba209328a964924c0e10/theories/runtime-pins.json
[receipt]: https://github.com/F1R3FLY-io/p3r1meter/blob/24af1926ac64b44417b8ba209328a964924c0e10/scenarios/native-adapter/R05.md
[fragment]: https://github.com/F1R3FLY-io/p3r1meter/blob/24af1926ac64b44417b8ba209328a964924c0e10/theories/native-bcd.fragment
[service]: https://github.com/F1R3FLY-io/p3r1meter/blob/24af1926ac64b44417b8ba209328a964924c0e10/scenarios/native-adapter/admission.py
