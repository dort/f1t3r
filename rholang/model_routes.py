"""One live model client on the repaired query. No keys, network or retries."""
from . import activation_race, gslt, model_clients, model_transcript_worker
from .probe import require


def live_start(run, uri, client):
    """Yield signals in submission order, then at most one fake request.

    Resume with (locally prepared ID, four-reader result) for each signal.
    A queue acknowledgement or an observed carrier cannot supply a verdict.
    A replacement begins with a new QueryAttempt, never a replay of this session.
    """
    require(client in model_clients.CLIENTS, "unknown model client")
    blocks = set()

    def confirmed(signal):
        term = gslt.Call(signal).term(run, uri)
        own, result = yield signal
        require(isinstance(own, str) and own and isinstance(result, dict)
                and result.get("deploy") == own and isinstance(result.get("views"), dict),
                "missing or unrelated submission result")
        receipt = activation_race.agreed(result, model_clients.KEYS[client], term, run, earlier_blocks=blocks)
        blocks.add(result["views"]["observer"]["block"])
        return own, receipt

    def peek():
        read, receipt = yield from confirmed(["QueryAttempt"])
        return dict(run=run, client=client, read=read, receipt=receipt, records=[])

    before = yield from peek()
    live = model_transcript_worker.live_start(before)
    start, receipt = yield from confirmed(next(live))
    require(receipt["kind"] == "ModelStarted", "Start did not win")
    after = yield from peek()
    yield live.send((start, receipt, after))
