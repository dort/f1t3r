"""Retain one successful GSLT Step following a confirmed buffered reply."""
from pathlib import Path

from . import check_replies, model_buffered_turn, model_clients
from .probe import require


class Following(model_buffered_turn.BufferedTurn):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text().replace("RUN_ID", run)
        for old, new in (
            ("trackBuffer, readBuffered,", "trackBuffer, trackFollowing, readBuffered,"),
            ("  contract entry(", layer + "\n  contract entry("),
            ("trackBuffer!(decisions.nth(1), kind, *actual.toString(), height, details, *progress)",
             "trackFollowing!(decisions.nth(1), kind, *actual.toString(), height, details, after, *progress)"),
        ):
            require(source.count(old) == 1, f"unexpected buffered controller near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        result = super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if result is None or result[0] != "Ask":
            return result
        kind, after, effect, details = result
        # Independent check on the linked history before the rewrite.
        match state[-1], state[0][3], effect:
            case ([[_, source, "query-send"] as saved, [_, _, _, _, _, ["Ask", ask, _]] as rows, []],
                  ["Past", ["Add", ["Did", "send.0", ["OwnerConfirmed", ["Accepted", session,
                   ["send.0", "fixture", event, step, n, _, _, _], send], hold, decision]], _]],
                  ["AskModel", ["Next", previous], _]):
                if session == run and event == source and step == ask and previous == n:
                    trail = [saved, rows, ["Ask", send, hold, decision, deploy, height]]
                    return kind, [*after[:-1], trail], effect, details
        return result


if __name__ == "__main__":
    print(Following("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
