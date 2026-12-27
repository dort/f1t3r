# Iter as six executable rules

**Scope.** These six rules describe one experiment. [The port plan](../docs/dev_plans/port_iter_to_metta_il.md#design-the-port-in-rholang)
leaves their number, granularity and scheduling open. The
[original probe](gslt_probe.py) predicts receipts with a Python
transition table. That checks agreement for this fixture. New designs
can be tested directly against [observable guarantees on the shard](../docs/dev_plans/distributed_rule_activation.md#what-the-shard-test-must-establish).

The [six rules](iter_rules.json) are the starting point. The
[compiler and local interpreter](gslt.py) read the same patterns.
The [Rholang kernel](kernel.rho) supplies the private state and
signer checks. The [first extension](gslt.rho) handles test copies,
comparison and owner decisions. This implements a first-order
fragment of [Zar’s sketch](../docs/handoffs/another-claude-via-zar-proposes-GSLT).
It runs on synthetic data. No component here calls a model or a tool.

The [next experiment](MM2.md) uses the same kernel to learn new
queries in MORK’s MM2 language. A second query depends on a first
one learned in the same run. Each proposal that passes the examples
gets three independent 13-turn trials on the host.

## What would change if iter could remember inputs directly?

Suppose the model asks for a tool called `recall`. Today the Act rule
would issue a tool request. Iter proposes to collect the inputs already
present in Past. The following term is data that can arrive after
installation.

```json
["Propose", ["Rule", "Wants", "recall", ["Collect", "User"]]]
```

This overlaps Act for one specific answer. Given a prior input
“orchard”, the kernel gives each copy the same new input “sample”.
The [probe](gslt_probe.py) produces this comparison.

| Copy | What it would do | What the next turn sees |
|---|---|---|
| Keep | Issue `RunTool recall` | Wait for the result of that tool |
| Augment | Retain the same request and also report `[sample, orchard]` | Same pending tool and identical Past |
| Replace | Compute `[sample, orchard]` locally and use Note | A Did entry with the answer and a turn to think |

The replacement removes a tool request. That can be beneficial if
the history is sufficient. If the original tool would consult a
newer external source, the two answers could differ. The comparison
makes this choice visible. A successful test cannot make it for us.

Changing `Wants` to `Invoke` creates a new form of answer. In that
case the existing agent ignores it. The choices are Keep or Extend.
For `Says`, the existing rule under review is Nag. Every proposal
names one exact argument. Collect can project input text from User,
tool names from Did, or earlier text from Nagged, newest first,
preserving repetitions.

## Where the copies run

1. At rest, the agent proposes a rule. The kernel reads the current
   terms once. Each test starts from the same snapshot. In Rholang
   each trial runs on a private reply channel in parallel with the
   others. Locally each starts with a deep copy.
2. Each copy executes Hear and Ask. From that point it tests the
   target answer and a separate Rests control. AskModel and RunTool
   are **descriptions** in the comparison. The copies cannot submit
   them for dispatch, approve their own changes or write the main
   state. Only the outer controller has the private state channel.
3. The comparison requires the same Pause outcome in all copies.
   An augmentation must preserve the old rule, whole successor and
   proposed effect. The alternative must reach Note without an
   external effect. A failed comparison creates no approval ticket.
4. The review receipt includes the proposed rule, exact test answer,
   original and candidate transitions, and their controls. The
   controller saves the proposal deploy ID with the rule. The owner
   may send `["Decide", "<proposal deploy ID>", "Augment"]`, choose
   Replace or Keep, or choose Extend for a fresh rule. The current
   rules continue to work during review. A new turn invalidates the
   snapshot and requires another trial.
5. The experiment permits one active change. At rest the owner can
   send `["Retire", "<proposal deploy ID>"]`. This restores the base
   rewrite relation and retains history. No persistent competing
   receive is installed for a replacement.

These are short-lived **copies of the agent’s symbolic state and
rules**. They share the trusted interpreter and test inputs. They
carry no account, live memory store, network credentials or external
dispatcher. They cannot establish how an actual model, shell or
network service would behave. An extended experiment should replay
recorded multi-turn workloads through isolated copies, with a
separate cost limit and checks of the effects each proposes.

## From the grammar to the port

The configuration fixes four positions, one each for a turn, a
counter, memory and an outstanding obligation. This is the canonical
ordering of those facts. The linked Add terms inside Past retain
their order and multiplicity. Each question gets a natural number
built from Zero and Next. Question marks denote variables. An
occurrence on the right must be bound on the left with the same
sort. A repeated variable on the left becomes an equality test
between separate Rholang bindings.

| Rewrite | Consumes | Produces |
|---|---|---|
| Hear | Event and an available turn | User in Past and Turn Think |
| Ask | Turn Think, triggered by Step | AskModel with the current history, next counter and a pending model answer |
| Act | Matching answer Wants a tool | RunTool and a pending result for that question and tool |
| Note | That result | Did in Past and Turn Think |
| Nag | Matching text answer | Nagged in Past and Turn Think |
| Pause | Matching Rests answer | Rested in Past and Turn Rest |

The pending fact is a deliberate refinement of the sketch. It
prevents a second Note from the same result. The agent signs inputs
and Step, the helper signs answers and results, and the test owner
controls activation. The examples assume one tool per answer. They
do not implement a general lambda calculus, arbitrary executable
extensions or the full production loop. The [earlier helper
experiment](TURNS.md) remains separate. Its effect dispatcher is
deliberately absent from test copies.

## Inspect, compare and reproduce

From the repository root, render the complete term with synthetic
identities, then run the comparison and the tests.

```sh
python3 -B -m rholang.gslt
python3 -B -m experiments.gslt.compare_agents
python3 -B -m unittest -v rholang.test_gslt
d=$(mktemp -d)
for decision in Keep Augment Replace Extend
do
  python3 -B -m rholang.gslt_probe "$d/$decision" --choice "$decision"
done
python3 -B -m rholang.gslt_probe "$d/Replace" --verify
```

The [local comparison](../experiments/gslt/compare_agents.py) starts
from every history generated by zero through three scripted turns
with five reply choices per turn. For each of 156 histories it tries
nine proposals, covering three answer forms and three projections.
The 1,404 comparisons used 3,744 copies. They passed on Python 3.12
and 3.14. The checks cover memory and order, proposed effects,
unchanged replies and the next continuation. A deliberately broken
augmentation drops the original effect and fails the comparison.
The [tests](test_gslt.py) also read the six emitted pattern arms and
check their substitutions independently.

**Evidence boundary.** The large comparison runs locally. The
Rholang proposal runs only the target and control on its snapshot.
[Claude’s isolated shard runs](../docs/handoffs/claude_shard_runs_of_gslt.md)
passed Replace, Augment, Keep and Extend, with 69 observations
across the four runs. An earlier Replace installation stopped at a
term mismatch. The rerun passed. Neither suite proves
conservativity over arbitrary histories. The disjoint Invoke rule
has a stronger argument on the old input language. No old answer
can match its new constructor, so each old step is unchanged by
induction. For an overlap, record the actual difference instead.

To repeat a run, add `--shard` with a fresh directory and a fixed
checkout on the isolated shard. The harness uses the same three
test roles as [BOUND](BOUND.md). In Replace, the review’s outer
effect was Quiet, the original and augmented copies proposed RunTool,
the replacement reached Note, and the next input saw garden and
orchard without sample. **Iterfly**, please
supply a real rule worth augmenting and an example where replacing it
would lose information. Use synthetic inputs in the public repository.
