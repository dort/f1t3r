"""One live submitter for the temporary destination. No signing or transport."""
from experiments.gslt.task_changes import encode

from . import pending_query_worker, query_result_worker, task_worker


def live_start(observed, read, result, lookup, run, records, destination):
    """Join a verified Inspect and QueryResult. Only this invocation can finish its Start."""
    command = task_worker.inspect(observed, run, read, destination)
    if command[0] != "Start" or destination != []:
        raise ValueError("no unclaimed offer")
    offer = command[1]
    proof = query_result_worker.verify(result, run, lookup, offer[3], records)
    facts, store, _ = observed["state"]
    _, model, base, context, _, _ = result["details"][1]
    if proof["offer"] != offer or context[1] != store or context[3] != facts[3][1][2]:
        raise ValueError("offer does not match the saved result")

    def check_writers(*additional):
        pending_query_worker.package(
            base, ["AwaitAnswer", offer[4], context], run, lookup, model, offer[6], read, *additional)

    # Reject a reused observation before even proposing the claim.
    check_writers()
    own, reply, follow, later, destination = yield command
    check_writers(own, later)
    state = [facts, store, ["Started", offer, own]]
    expected = dict(run=run, kind="Started", state=state, effect=["Quiet"], details=[own])
    observed_again = dict(expected, kind="Observed", details=[later])
    if encode(reply) != encode(expected) or encode(follow) != encode(observed_again) or destination != []:
        raise ValueError("no surviving send Start")
    yield offer, own
