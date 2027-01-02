"""Recover a repaired tool's delivery phase from one read. No dispatch or retry."""
import json
from pathlib import Path
import sys

from . import (activation_race, check_replies, last_batch, model_allowance, model_clients,
               model_counted, model_delayed_answer_worker, model_delivery, model_flat, pending_query_worker)
from .probe import require
from .protocol import check_receipt


class DeliveryStatus(model_delivery.Delivery):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text().replace("RUN_ID", run)
        reader = last_batch.reader_route(
            run, "DeliveryStatus", '["DeliveryStatus", target]',
            "@facts, @store, @job, _ <<- cell & @index <<- archive",
            "readDelivery!(facts, store, job, index, target, height, *result)")
        route = f'            ["{run}", ["ModelClaim", target]] =>'
        for old, new in (
            ("saveModel, checkDelivery,", "saveModel, checkDelivery, readDelivery, findConfirmation,"),
            ("  contract entry(", layer + "\n  contract entry("),
            (route, reader + route),
        ):
            require(source.count(old) == 1, f"unexpected delivery controller near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        match signal:
            case ["DeliveryStatus", target]:
                if actor != "runner":
                    return "Ignored", state, ["Quiet"], []
                view = snapshot(state, run, target, height)
                if view is None:
                    return None
                return "DeliveryStatus", state, ["Quiet"], [deploy, view]
        return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)


def snapshot(state, run, target, height):
    """Independent reference on the linked GSLT history. An absent private slot waits."""
    facts, store, job, _, index, slots = state
    try:
        found = model_allowance.lookup(index, slots, target)
    except KeyError:
        return None
    match found:
        case [previous, [step, ["ModelNote", [_, _, [_, start, _], _], _,
              ["Context", original, _, prior], offer, _, _], delivery, _] as entry]:
            noted = ["Add", ["Did", "open_tasks", offer[7]], prior]
        case _:
            return []
    history = facts[3][1]
    view = [height, target, index[0], previous, entry]
    if history == noted:
        if store != original or index[1] != [step, start]:
            return []
        if job == ["Offered", offer] and delivery == []:
            return [*view, ["Offered"]]
        match job:
            case ["Buffered", [ref, _, _], ["Held", _, _, hold] as held] if ref == hold:
                job = held
            case ["Buffered", *_]:
                return []
        if len(delivery) == 3 and delivery[0] == "helper":
            winner = delivery[1]
            if job == ["Started", offer, winner]:
                return [*view, ["Started", winner]]
            if len(job) == 4 and job[:3] == ["Held", offer, winner]:
                return [*view, ["Held", winner, job[3]]]
        return []
    while history[:1] == ["Add"]:
        _, row, history = history
        if history == noted:
            match row, delivery:
                case (["Did", "send.0", ["OwnerConfirmed", accepted, hold, writer]], ["helper", winner, _]):
                    if accepted == ["Accepted", run, offer, winner]:
                        return [*view, ["OwnerConfirmed", winner, hold, writer]]
            break
    return []


def recover(result, run, uri, read, target, *, destination=None, inclusions=None):
    """Report the chain observation and any independent evidence separately."""
    receipt = observation(result, run, uri, read, target, "DeliveryStatus")
    return check_status(receipt, run, uri, read, target, destination, inclusions)


def observation(result, run, uri, read, target, kind, *args):
    require(isinstance(read, str) and read and isinstance(result, dict) and result.get("deploy") == read
            and isinstance(result.get("views"), dict), "wrong delivery status observation")
    term = model_counted.command_term(run, uri, [kind, target, *args])
    return activation_race.agreed(result, model_clients.KEYS["runner"], term, run)


def delivery_terms(run, offer, phase):
    """Reconstruct the delivery submissions for an already checked phase."""
    writers = phase[1:]
    commands = []
    accepted = []
    if writers:
        winner = writers[0]
        accepted = [["Accepted", run, offer, winner]]
        commands.append((winner, "helper", ["Start", offer]))
        if len(writers) >= 2:
            commands.append((writers[1], "owner", ["Unknown", offer, winner]))
        if len(writers) == 3:
            commands.append((writers[2], "owner", ["Confirm", writers[1], accepted]))
    return commands, accepted


def check_status(receipt, run, uri, read, target, destination, inclusions, *,
                 additional=(), records=None, other_writers=()):
    """Validate the delivery portion of an already authenticated runner receipt."""
    match receipt:
        case {"details": [ref, [height, query, count, previous,
              [_, ["ModelNote", _, _, _, offer, _, _], _, _] as entry, phase]]}:
            require(ref == read and receipt == dict(run=run, kind="DeliveryStatus", effect=["Quiet"],
                                                    details=receipt["details"]), "wrong delivery status read")
        case _:
            raise ValueError("no delivery status established")
    history = dict(receipt, kind="ModelHistory", details=[read, [height, query, count, previous, entry]])
    proof = model_flat.recover(receipt=history, run=run, read=read, target=target, records=records)
    match phase:
        case ["Offered"] | ["Started", _] | ["Held", _, _] | ["OwnerConfirmed", _, _, _]:
            _, *writers = phase
        case _:
            raise ValueError("unknown delivery phase")
    require(proof["delivery"][1:2] == writers[:1], "different delivery Start")
    # The model history checker already verified the package. Also require
    # that the hold and confirmation have their own, distinct writers.
    # A paired read can reserve its IDs here without attributing its
    # commands to this lookup or requiring a second copy of their terms.
    wait = ["AwaitAnswer", ["Number", proof["number"]], proof["context"]]
    reports = [proof["prior"][1][1]] if proof["prior"] else []
    pending_query_worker.package(proof["base"], model_counted.convert(wait, expand=True), run, read,
                                 proof["key"][1], proof["note"], *proof["previous"], *reports, *writers,
                                 *(writer for writer, _, _ in additional), *other_writers)
    commands, accepted = delivery_terms(run, offer, phase)
    checked = []
    if inclusions is not None:
        checked = model_delayed_answer_worker.check_terms(run, uri, inclusions, [*commands, *additional])
    if destination is not None:
        require(writers, "no claimed delivery")
        check_receipt({"rows": destination}, {"rows": accepted})
    return dict(phase=phase, key=proof["key"], event=proof["event"], number=proof["number"],
                repair=proof["repair"], note=proof["note"], value=proof["value"],
                position=proof["position"], checked=checked,
                destination="Accepted" if destination is not None else "Unknown")


if __name__ == "__main__":
    if sys.argv[1:] == ["--render"]:
        print(DeliveryStatus("clientA", 1019).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
    else:
        print(json.dumps(recover(**json.load(sys.stdin))))
