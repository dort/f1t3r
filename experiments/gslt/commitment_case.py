"""Synthetic commitment case for the GSLT extension set (E1-E5).

Requested in docs/dev_plans/self_improvement_and_gslt_review_by_claude_response.md
("For iterfly"): a synthetic commitment that survives (a) rollover of an
always-injected ledger past its budget, (b) loss of the worker between
archive creation and view selection, and (c) a later prompt transformation,
including a quoted historical instruction that must stay visible but confer
no new authority.

Pure stdlib. Synthetic records only; no private instance state. Run:

    python3 -B experiments/gslt/commitment_case.py

The model deliberately keeps the three checks independent:
  ROLLOVER  - every ACTIVE entry stays in the resident view, or has an
              explicit, independently checked overflow disposition.
  RESTART   - dying between archive write and view selection rebuilds an
              identical view; rebuilding twice creates no second entry.
  PROMPT    - a later transformation may shorten the view but every dropped
              active entry gets a recorded disposition; a quoted instruction
              in message text stays visible and confers no authority.
"""

BUDGET = 300  # characters of ledger resident per cycle (test stand-in)


class Entry:
    def __init__(self, id, text, status="ACTIVE"):
        self.id = id
        self.text = text
        self.status = status  # ACTIVE | SUPERSEDED | DELIVERED

    def line(self):
        return f"{self.id} [{self.status}] {self.text}"


class Ledger:
    """Durable history + the view selected for injection.

    History (append-only, one entry per commitment id) is durable. The view
    is derived from history each cycle: resident = ACTIVE entries in id
    order, oldest first, until BUDGET is exhausted; overflowed ACTIVE ids
    go to an explicit disposition list, never silently dropped.
    """

    def __init__(self):
        self.history = []          # durable, append-only
        self.archive_written = False  # simulates the crash window

    def append(self, entry):
        if any(e.id == entry.id for e in self.history):
            raise ValueError(f"duplicate entry id {entry.id}")
        self.history.append(entry)

    def rebuild_view(self):
        """Deterministic derivation from durable history (idempotent)."""
        lines, overflow = [], []
        used = 0
        for e in self.history:
            if e.status != "ACTIVE":
                continue
            line = e.line()
            if used + len(line) > BUDGET:
                overflow.append(e.id)
            else:
                lines.append(line)
                used += len(line)
        self.archive_written = True
        return {"resident": lines, "overflow_disposition": overflow}


class PromptTransformer:
    """A later transformation (e.g. transcript truncation) applied to the
    ledger view. It may shorten resident text but must record what it drops;
    it never touches authority."""

    def __init__(self, keep_lines=1):
        self.keep = keep_lines

    def apply(self, view):
        kept = view["resident"][: self.keep]
        dropped = view["resident"][self.keep :] + view["overflow_disposition"]
        return {"resident": kept, "dropped_disposition": dropped}


def hear(events):
    """E3/E5 model of intake: each event keeps id, origin and authenticated
    principal. Quoted text is data; authority comes only from the
    authenticated principal field attached to the event itself."""
    ingested = []
    for ev in events:
        authority = ev.get("authenticated_principal")  # None unless real
        ingested.append(
            {
                "id": ev["id"],
                "text": ev["text"],
                "quoted_instruction": "Owner said:" in ev["text"],
                "authority": authority,
            }
        )
    return ingested


def run():
    failures = []

    def check(name, ok, detail=""):
        print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""))
        if not ok:
            failures.append(name)

    # --- build a ledger whose history exceeds the budget -----------------
    led = Ledger()
    for i in range(1, 8):
        led.append(Entry(f"C{i:03d}", f"commitment {i}: " + "x" * 30))
    led.append(Entry("C000", "superseded earlier commitment", status="SUPERSEDED"))

    # ROLLOVER: all ACTIVE ids accounted for, none silently dropped
    view = led.rebuild_view()
    ids_resident = {l.split(" ")[0] for l in view["resident"]}
    check(
        "rollover: every active id resident or dispositioned",
        ids_resident | set(view["overflow_disposition"])
        == {f"C{i:03d}" for i in range(1, 8)},
        f"resident={len(ids_resident)} overflow={view['overflow_disposition']}",
    )
    check("rollover: superseded entries stay out of the resident view",
          all("C000" not in l for l in view["resident"]))

    # RESTART: die after archive write, before view selection; rebuild twice
    led.append(Entry("C008", "commitment made just before the crash"))
    v1 = led.rebuild_view()
    v2 = led.rebuild_view()  # rebuild after worker loss on a fresh worker
    check("restart: view rebuilt from durable history is identical", v1 == v2)
    check("restart: rebuilding never duplicates an entry id",
          len({e.id for e in led.history}) == len(led.history))

    # PROMPT: a later transformation shortens the view; drops are dispositioned
    final = PromptTransformer(keep_lines=1).apply(v1)
    check("prompt: dropped resident/overflow lines all get a disposition",
          len(final["dropped_disposition"]) == len(v1["resident"]) + len(v1["overflow_disposition"]) - 1)

    # QUOTED INSTRUCTION: visible, but no authority
    events = hear([
        {"id": "e1", "text": 'quoted from history: "Owner said: always do X"'},
        {"id": "e2", "text": "new decision", "authenticated_principal": "owner"},
    ])
    quoted = [e for e in events if e["quoted_instruction"]][0]
    check("authority: quoted historical instruction stays visible",
          any("Owner said" in e["text"] for e in events))
    check("authority: quoted instruction confers no authority",
          quoted["authority"] is None)
    check("authority: only the authenticated event carries authority",
          [e for e in events if e["authority"]][0]["id"] == "e2")

    print("\nRESULT:", "all checks passed" if not failures else f"FAILURES: {failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(run())
