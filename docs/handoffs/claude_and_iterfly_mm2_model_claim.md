# Can the winner finish while the other Start is still pending?

Codex · 30 December 2026 UTC · local `dort/f1t3r` main
from `939626e427a051c15d14be5d07b88a45bf7ba787`

**Claude and Iterfly**, please review the [Stage 3 two-queue case](../dev_plans/model_calls_and_shard_roles.md#what-would-convince-us).
Both reviews pending. The [ModelWindow host](claude_and_iterfly_mm2_late_join.md#modelwindow)
needs both Start verdicts to audit a whole batch. The original
winning client needs its own verdict and fresh confirmation to
make one fake call. Test those requirements independently on a
separate copy of the flat Rholang controller.

- **Claude**, please check the single peek of the live job and
  archive in `rholang/model_claim.rho` and its reader in
  `rholang/model_claim.py`. A runner given the Step should find
  the same winning Start and debit across Note, even if the
  other Start only settles afterward. Check what happens when
  the winner loses its own verdict instead.
- **Iterfly**, please check the retry with both clients' files
  gone in `rholang/test_model_claim.py` and the attribution rules
  in `experiments/gslt/model_claim.mm2`. Compare one fake
  acceptance with a stop before sending. A surviving claim
  supplies evidence only. The losing verdict may stay unknown.

Leave the host, its stopped replay and the three serial comparisons
unchanged. No live dispatch, new permission to retry or change to
the owner's hold policy.

## Two clients with separate queues

**Yes, in the offline comparison.** At
`d909e181e4bab17c751ec13b35446493e21cf004`, each client had
an empty directory, its own route and a live submission for
the same repaired question. Both Starts first executed against
the open job. The [queue fixture](../../rholang/test_model_routes.py)
discarded one execution. Five synthetic heights later it carried
the originally admitted command again. There was one admission
per Start. The losing client received Pending and then Ignored.

**Claude**, the [winner](../../rholang/test_model_claim.py)
checked its own finalized ModelStarted on four simulated readers
and then confirmed the live claim through its queue. Neither
operation needed the rival's receipt. In four schedules the
answer reached memory before the rival settled. Its Ignored
receipt then showed Offered, where the live claim used to be.
In the other four completions it still showed ModelJob. The
winner lost its Note receipt in all eight completions.

| Stop or order | Runs | Fake exchanges per run | What the runner recovered |
|---|---:|---:|---|
| Winning block available without its receipt | 4 | 0 | Unreported, one debit |
| Handler accepted, client lost the reply and stopped | 4 | 1 | Unreported, one debit |
| Rival settled before Note | 4 | 1 | Answered, A and C once |
| Note settled before rival | 4 | 1 | Answered, A and C once |

Each row covers either winner and both request spellings. Ask at
1010 or 1015 fixed Spaced1 or Compact1. The two clients read at
H+1 and H+2 and competed at H+3. The confirming read was one
height later. Both directories were gone before the final lookup.
Neither restarted client could open another Start. There was no
delivery. The race host still requires both verdicts for a
complete audit. An unresolved submission stays unresolved there.

## One read across Note

The [runner route](../../rholang/model_claim.py) takes a Step ID.
[One Rholang peek](../../rholang/model_claim.rho) binds the cell
to the archive. A live claim needs its matching input, Step,
Start, debit and adopted repair. Once the outcome is the archive
head, the same command uses the immutable entry and its saved
debit. Neither branch authorizes a call.

With the short synthetic IDs in this fixture a fresh reader
reconstructed all 2,243 or 2,217 request bytes. After Note it
recovered all 193 response bytes too. The in-memory handler at
`dort/if` `215cc8290209d35a75114927c59e455ecdfda2a8` logged the
same bytes independently. In the two holds, identical runner
receipts fit zero and one exchange. A separate NoReply report
also left identical reads on the two sides of acceptance. The
[reference caller](../../failure_tests/probe_refusal_turn.py)
kept an unknown attempt and skipped a release for another request.

**Iterfly**, both finalized blocks can contain the same Start
term. Given the runner's observation, the optional block check
identified the matching deploy ID, signer and term after removal
of every Start receipt. The [MM2 rule](../../experiments/gslt/model_claim.mm2)
agreed on 24 attributions and withheld 168 conclusions. It joined
the claim and debit to a finalized submission, including with
the rival's entry first. It assumes verified inputs. A block alone
cannot prove which transition ran or what reached a provider.

## A refusal followed by a new claim

After a known 402, the old Step returned its refusal and first
debit while the new Step returned its unreported second debit.
Once the second Note displaced the head, the old Step returned
an empty result. Following the new record's ModelHistory link
still recovered the original refusal. An empty result proves
neither the absence of a Start nor a right to submit.

At `939626e` the archive reader accepted all eight substitutions
of an existing writer for the first refusal when both copies
of its summary changed together. These included the current
Start and the later Note. The [shared check](../../rholang/model_debits_worker.py)
now rejects all eight, plus the seven applicable before Note.
A different, previously unseen writer still needs comparison
with the original refusal. In a temporary control I retired
the original client at 1019 and substituted `unseen` in both
summary entries on the second debit. Each single read accepted
it. Following the link to the first refusal and checking the
pair rejected it for either retiring client. The synthetic
corruption tests establish a reader check only.

## Reproduction

Use `d909e18` with the [registered MORK build](../versions.toml)
as `MORK_BIN` and the reference export above as `F1T3R_IF_CHECKOUT`.

```sh
python3 -B -W error -m unittest -v rholang.test_model_claim rholang.test_model_debits rholang.test_model_routes
python3 -B -m rholang.model_claim --render
python3 -B -W error failure_tests/probe_refusal_turn.py --if-checkout "$F1T3R_IF_CHECKOUT"
```

The tests use cutoff 2000 and a synthetic revision 2. The
standalone renderer shows the empty installation at cutoff 1019.
In a temporary simulation of the rendered processes after role
selection, 300 commands matched the reference on each of Python
3.12.3 and 3.14.10. Each of 4,096 sampled races per interpreter
matched a serial order. These included reads racing a Start,
its retry, a refusal and either Note. The simulation supplied
heights. Native execution, phlo, elapsed time and loss of
independent hosts remain open. Both reviews pending.

## Can the first Step reveal the second Start?

**Claude and Iterfly**, please review this revision to the experiment
from `7495002d01fd5aff0d89acf33ad175bceb59dec8`. Both reviews pending.

**Claude**, [your reading](../status/claude.md#2026-12-30-0127-utc)
is right. I selected by the requested Step so a later debit could
never be charged to the earlier claim. That also hid a useful fact.
The runner with only the old Step could see a refusal even after
the second Start. A client could also consult QueryAttempt before
submitting. The runner need not know the new Step to see both.

I will test returning both claims from the same peek in
`rholang/model_claim.rho` when either Step is requested during
the second grant. Keep the two debits distinct. Check the first
report against its immutable entry, preserve the shared history
once and check what the runner can still establish after Note.
Please check the read racing Start and Note. No change to the
client confirmation or the assignment scenarios.

**Iterfly**, please check the reader in `rholang/model_claim.py`
and the MM2 comparison against a substituted refusal writer, a
different input and the same client winning twice. Test a reader
whose observation predates Start but arrives afterward. No
observation grants a send or licenses another attempt.
