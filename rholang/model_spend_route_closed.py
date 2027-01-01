"""Recover the surviving input and local Ask from a first observation after Pause 48."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_past, model_past_worker as past,
               model_spend_audit as audit, model_spend_route_following as following,
               model_spend_route_input as intake, model_spend_route_next as successor,
               model_spend_route_rest as rest, model_spend_route_result as result,
               model_spend_route_sealed as sealed)
from .probe import require
from .protocol import check_receipt, run_id


def closed_layer(*, archive=False):
    """Both readers check the sealed Step and Pause. Only the depth of the private replay changes."""
    if archive:
        reader, replay, history = "routeArchive", "routeWinner", "[seal, older, rest, _]"
        intact = "[latest, prior, [number, [], kept], trail, result.nth(3)]"
        displaced = ('[latest, prior, [number, job, kept], ["Unknown"], '
                     '[seal, older, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]]]')
    else:
        reader, replay, history = "routeClosed", "routeGrant", "seal"
        intact = "[latest, prior, [number, [], kept], trail]"
        displaced = '[latest, prior, [number, job, kept], ["Unknown"]]'
    layer = Path(__file__).with_suffix(".rho").read_text()
    for key, value in (("READER", reader), ("REPLAY", replay), ("HISTORY", history),
                       ("INTACT", intact), ("DISPLACED", displaced)):
        require(layer.count(key) == 1, "unexpected closed turn template")
        layer = layer.replace(key, value)
    return layer


class RouteClosed(following.RouteFollowing):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        route = last_batch.reader_route(
            run, "RouteClosed", '["RouteClosed"]',
            "@facts, @store, @job, @journal <<- cell & @index <<- archive",
            "routeClosed!(facts, store, job, journal, index, height, *result)")
        prior = f'            ["{run}", ["RouteFollowing"]] =>'
        layer = closed_layer()
        for old, new in (("routeReceipt, routeFollowing,", "routeReceipt, routeFollowing, routeClosed,"),
                         ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
            require(source.count(old) == 1, "unexpected RouteFollowing installation")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if signal != ["RouteClosed"]:
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.route_closed(state, run, height, deploy, preferred)
        if view is None:
            return None
        return "RouteClosed", state, ["Quiet"], [deploy, view]

    def route_closed(self, state, run, height, deploy, preferred, *, winner=None):
        if state[0][1] != ["Turn", ["Rest"]] or state[4][0] <= 1:
            return []
        view = self.route_change(state, run, height, deploy, preferred)
        if not view:
            return view
        match view:
            case ["Rest", [latest, [number, job, events]], prior]:
                pass
            case _:
                return []
        (cursor, page), (_, _, _, saved, (link, (_, note, (_, sender, sent), (_, debit)))) = latest
        _, fields, base, context, offer, _, _ = note
        _, _, hold, owner = page[2][1][2]
        match job, state[7]:
            case [], []:
                prefix = []
            case [], [[_, source, "query-send"] as ref, path,
                      ["Ask", send, held, decision, step, at, ["Pause", writer, when] as pause]]:
                if source == saved[2]:
                    if ([send, held, decision, writer] != [sender, hold, owner, cursor[3]]
                            or not sent <= at <= when <= height):
                        return []
                    prefix = [ref, path, []]
                    events = [["Ask", step, at], pause]
                else:
                    if send == sender or held == hold or decision == owner or writer == cursor[3] or when > sent:
                        return []
                    prefix = state[7]
            case ["Buffered", [_, event, _], []], _ if event not in (hold, saved[2]):
                # RouteRest already matched all four rows against this seal.
                prefix = []
            case _:
                return []
        # A later rollback may have changed the live store. The sealed
        # Note supplies the store that actually produced this request.
        copy = [state[0], context[1], *state[2:7], prefix, *state[8:]]
        frozen = [fields, base, ["AwaitAnswer", offer[4], context]]
        replay = self.replay_grant(copy, run, height, deploy, preferred, ["Rest", [saved, latest, prior]],
                                   link, debit, frozen, winner=winner)
        if not replay:
            return replay
        if winner is None:
            return [latest, prior, [number, job, events], ["Unknown"] if job else replay[2]]
        _, _, _, trail, earlier = replay
        if job:
            # Buffer displaced both journals. The synthetic empty prefix
            # verifies the immutable records but cannot establish Event.
            seal, older, rest, _ = earlier
            earlier = [seal, older, [rest[0], ["Unknown"], ["Unknown"]], ["Unknown"]]
            trail = ["Unknown"]
        return [latest, prior, [number, job, events], trail, earlier]


MODEL = RouteClosed(following.MODEL.client, following.MODEL.cutoff)


def checked_journal(item, journal, trail, writers):
    """Only the new Buffer retains the confirmation height. Event retains neither local height."""
    require(isinstance(journal, list) and len(journal) == 3, "missing sealed journal")
    check_receipt(dict(number=journal[0]), dict(number=["Number", item["number"] + 1]))
    match journal:
        case [_, ["Buffered", pending, []], _] if trail == ["Unknown"]:
            rest.check_rest(item, journal, writers)
            return pending
        case [_, [], []] if trail == []:
            return []
        case [_, [], [["Ask", step, at], ["Pause", pause, when]]] if trail and trail != ["Unknown"]:
            require(type(at) is int and type(when) is int and item["delivery"][2] <= at <= when <= item["observed"],
                    "invalid local Step or Pause height")
            require(pause == item["checkpoint"][3], "different Pause writer")
            writers.append(step)
            return []
    raise ValueError("inconsistent sealed journal")


def recover(run, batch, heights, *, capacity):
    """Check both seals from the same peek before following the older pages."""
    run_id(run)
    require(type(capacity) is int and capacity > 0, "invalid byte capacity")
    reader, view = audit.checked_read(run, model_past.verified_reader(batch, heights), ["RouteClosed"])
    return rebuild(run, batch, heights, capacity, reader, view)


def rest_phase(item, journal):
    (_, number), job, events = journal
    known = events and events != ["Unknown"]
    return dict(observed=item["observed"], number=number, job=job, events=events, pause=item["checkpoint"][3],
                step=events[-2][1] if known else None, confirmed=events[1][2] if known and job else None)


def checked_successor(run, reader, at, view, position, previous, writers):
    item, assignment, chunk, added = sealed.checked_seal(run, reader, at, view, position=position, max_head=position)
    successor.check_predecessor(previous, item, item["base"], item["context"])
    check_receipt(dict(value=item["value"], prediction=item["prediction"]),
                  dict(value=previous["value"], prediction=previous["prediction"]))
    added.remove(reader)  # The same runner read supplies every seal.
    writers.extend([*added, item["key"][0]])
    return item, assignment, chunk


def check_displaced(journal, trail, number):
    """An empty replay prefix cannot establish either an Event or an empty job."""
    check_receipt(dict(journal=journal, trail=trail), dict(
        journal=[["Number", number], ["Unknown"], ["Unknown"]], trail=["Unknown"]))


def rebuild(run, batch, heights, capacity, reader, view, *, live=None, winner=None, outcome=None, archive=None,
            delivery=None, max_head=22):
    """A later input may project this Rest privately. Check it before reading further."""
    require(outcome is None or winner is None, "conflicting input phases")
    require(live is None or (winner is None and outcome is None), "input requires a sealed predecessor")
    require(delivery is None or (outcome is not None and outcome[0] == "Helper"), "missing delivery phase")
    require(isinstance(view, list) and len(view) == 4, "missing closed turn")
    latest, prior, journal, trail = view
    at = heights[-1][2]
    previous, fields, chunk, writers = sealed.checked_seal(run, reader, at, prior, position=20, max_head=21)
    require(previous["head"] == 21, "preceding seal from another observation")
    writers.extend([previous["event"], previous["key"][0]])
    item, assignment, latest_chunk = checked_successor(run, reader, at, latest, 21, previous, writers)
    # With three seals the actual outcome follows 22. Without the
    # archive, outcome itself is the first observation at 22.
    observed = archive is not None and outcome is not None
    has_input = live is not None or winner is not None or observed
    queued, check = delivery if delivery is not None else ([], None)
    if archive is not None:
        # Position 21 is visible twice. Only the private prefix has head 21.
        newest, repeated, local, evidence = archive
        check_receipt(dict(seal=repeated), dict(seal=[latest[0], [at, 21, 22, *latest[1][3:]]]))
        grant, granted, newest_chunk = checked_successor(run, reader, at, newest, 22, item, writers)
        if queued:
            # Buffer 53 replaced the journals at both 50 and 48.
            check_displaced(local, evidence, 50)
        else:
            queued = checked_journal(grant, local, evidence, writers)
        if not has_input:
            grant["pending_input"] = queued
        current = grant["context"]
    displaced = bool(queued)
    if displaced:
        # Buffer 51 or 53 overwrote the journal for the preceding inputs.
        # Check the surviving sources as writers, never as proof of Event.
        check_displaced(journal, trail, 48)
        pending = []
    else:
        pending = checked_journal(item, journal, trail, writers)
    if pending or displaced:
        writers.append(item["event"])
    else:
        opening = dict(asked=item["through"] - model_clients.WINDOW, step=item["key"][0])
        intake.check_trail(trail, item["event"], previous, opening, writers)
    has_outcome = outcome is not None or archive is not None
    at_rest = not has_input and not has_outcome
    if has_outcome:
        if outcome is not None and not observed:
            status, saved, head, evidence = outcome
            grant, granted, current = result.checked_outcome(
                run, reader, at, status, saved, head, item, writers, position=22, delivery=check)
            writers.extend(grant["key"])
        opening = dict(asked=grant["through"] - model_clients.WINDOW, step=grant["key"][0])
        if displaced:
            require(evidence == ["Unknown"], "Buffer replaced the current input journal")
            writers.append(grant["event"])
        else:
            intake.check_trail(evidence, grant["event"], item, opening, writers, prior=journal)
    # Bind the current input to the most recent sealed turn, even
    # when the first observation is after the grant was reported.
    if has_input:
        predecessor, prior_journal = (grant, local) if archive is not None else (item, journal)
    if winner is not None:
        claim, (claim_fields, base, (_, _, question)), journal_at_start = winner
        successor.check_predecessor(predecessor, claim, base, question)
        claim_fields = claim_fields[:3]
    if observed:
        status, saved, head, journal_at_start = outcome
        claim, claim_fields, question = result.checked_outcome(
            run, reader, at, status, saved, head, predecessor, writers, position=23, delivery=check)
    if winner is not None or observed:
        writers.extend(claim["key"])
        if delivery is not None and delivery[0]:
            require(journal_at_start == ["Unknown"], "Buffer replaced the current input journal")
            writers.append(claim["event"])
        else:
            opened = dict(asked=claim["through"] - model_clients.WINDOW, step=claim["key"][0])
            intake.check_trail(journal_at_start, claim["event"], predecessor, opened, writers, prior=prior_journal)
    if live is not None:
        match live:
            case [facts, ["Request", str(source)], live_trail, attempt, list(extra)]:
                heard, opening = intake.checked_input(at, facts, source, live_trail, attempt, extra, predecessor,
                                                       writers, prior=prior_journal)
            case _:
                raise ValueError("missing current input")
    minimum = 23 if observed else 22 if has_outcome else 21
    proof = rest.follow(run, batch, heights, capacity, previous, fields, prior, writers, change=None,
                        min_head=minimum, max_head=max_head)
    context = item["context"]
    full = [*context[:3], [context[3][0], *chunk, *proof["next"]["context"][3][1:]]]
    item["buffer"] = trail
    if at_rest:
        item["pending_input"] = pending
    proof["result"] = past.expanded_note(run, item, assignment, item["recipe"], full, capacity)
    proof["rest" if at_rest else "prior_rest"] = rest_phase(item, journal)
    if archive is not None:
        proof["rest"] = rest_phase(grant, local)
    if has_outcome:
        expanded = [*current[:3], [current[3][0], *latest_chunk, *full[3][1:]]]
        proof["outcome"] = past.expanded_note(run, dict(grant, buffer=evidence), granted, grant["recipe"],
                                              expanded, capacity)
    if has_input:
        rows, last = (newest_chunk, proof["outcome"]) if archive is not None else (latest_chunk, proof["result"])
        if winner is not None or observed:
            expanded = [*question[:3], [question[3][0], *rows, *last["context"][3][1:]]]
            key = "outcome51" if observed else "grant"
            proof[key] = past.expanded_note(run, dict(claim, buffer=journal_at_start), claim_fields,
                                            claim["recipe"], expanded, capacity)
        else:
            intake.expand_opening(proof, heard, opening, attempt, rows, last, capacity)
    return proof


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
