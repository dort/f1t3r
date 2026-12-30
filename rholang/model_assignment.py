"""Assign one repaired MM2 question in Ask. Isolated comparison, no dispatch."""
from pathlib import Path

from . import check_replies, model_claim_worker, model_clients, model_counted, model_flat
from .probe import require
from .protocol import check_receipt


class AtAsk(model_flat.Flat):
    """Assign the fixed client until its cutoff. Never expose an open ModelJob."""

    def install(self, run, keys, *, preferred):
        require(preferred == self.client, "expected one installed holder")
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        layer = layer.replace("HOLDER", self.client).replace("CUTOFF", str(self.cutoff))
        # Keep the same private allowance, refusal, Note and archive paths.
        # Only the reservation point moves. The new wrapper can restore even
        # a Reported job if the grant fails during ResumeModel.
        start = source.index('          [[], ["Model", n]] => {')
        end = source.index('          // Expiry of the preference', start)
        branch = source[start:end]
        require(branch.count("reserveModel!") == 1 and '["StartModel",' in branch, "unexpected open job")
        for old, new in (
            (branch, ""),
            ("summarize, refusalStep, govern,", "summarize, refusalStep, liveStep, govern,"),
            ("  contract govern(", layer + "\n  contract liveStep("),
            ("after the ordinary Start checks", "after the agent's Ask"),
            ("Start independently checks the count and spends the unit.",
             "A successful Ask spends the unit before publishing the job."),
            ("@job, @waiting, @details, out) = {", "@job, @waiting, @details, @after, out) = {"),
            ('out!("ModelStarted", facts, store, waiting, ["Quiet"], details)',
             'out!("Ask", after, store, waiting, ["Quiet"], details.nth(1))'),
        ):
            require(source.count(old) == 1, f"unexpected flat controller near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        require(preferred == self.client, "expected one installed holder")
        result = super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        kind, after, effect, details = result
        ignored = "Ignored", state, ["Quiet"], []
        if kind == "ModelStarted":
            return ignored
        if kind != "Ask" or after[2][:1] != ["ModelJob"]:
            return result
        _, question, priority, through, _, recipe = after[2]
        _, event, step = question
        count, head, deliveries, budget = after[4]
        spent, prior = (budget[1], budget[4]) if budget and budget[0] == event else (0, [])
        if (actor != "agent" or step != deploy or priority != self.client or height >= self.cutoff
                or spent >= self.controller.limit):
            return ignored
        grant = "ask." + step
        job = ["ModelJob", question, priority, through, [priority, grant, height], recipe]
        debit = [event, spent + 1, self.controller.limit, [step, grant], prior]
        return kind, [*after[:2], job, after[3], [count, head, deliveries, debit], after[5]], effect, details

    def confirm(self, asked, step, after):
        """Corroborate the assigned client's read with the agent's settled Ask.

        Neither observation is a client's Start. This returns evidence only.
        The serial baseline assumes one original recipient of the grant.
        """
        require(after["client"] == self.client and after["records"] == [], "wrong client or previous attempt")
        payload = model_counted.original(model_flat.original(after))
        del payload["records"]
        proof = model_claim_worker.recover(**payload)
        fields, _, wait = after["receipt"]["details"][2]
        priority, through, (holder, grant, at), recipe = fields
        require(priority == holder == self.client and grant == "ask." + step
                and at + model_clients.WINDOW == through and after["receipt"]["details"][1] < self.cutoff
                and proof["key"] == [step, grant], "inconsistent grant at Ask")
        _, number, (_, store, question, past) = wait
        facts = ["State", ["NoTurn"], ["At", ["Number", number[1] + 1]], ["Past", past], ["Model", number]]
        job = ["ModelJob", question, priority, through, [holder, grant, at], recipe]
        check_receipt(asked, dict(run=after["run"], kind="Ask", height=at, state=[facts, store, job],
                                  effect=["Quiet"], details=[]))
        return proof
