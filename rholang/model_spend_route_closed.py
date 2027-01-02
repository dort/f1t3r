"""Recover the surviving input and local Ask from a first observation after Pause 48."""
from pathlib import Path

from . import (check_replies, last_batch, model_clients, model_flat, model_past, model_past_worker as past,
               model_spend_audit as audit, model_spend_route_following as following,
               model_spend_route_input as intake, model_spend_route_next as successor,
               model_spend_route_receipt as receipt, model_spend_route_rest as rest,
               model_spend_route_result as result, model_spend_route_sealed as sealed)
from .probe import require
from .protocol import check_receipt, run_id


# The oldest two seals share one nested field. Each later private
# turn contributes its seal, its predecessor, its journal and trail.
# The bounds are specific to the listed installations.
PAUSES = {52: (23, "routeReservation"), 54: (24, "routeStart53"),
          56: (25, "routeStart55"), 58: (26, "routeStart57"),
          60: (27, "routeStart59"), 62: (28, "routeStart61"),
          64: (29, "routeStart63"), 66: (30, "routeStart65"), 68: (31, "routeStart67")}


def closed_layer(*, archive=False, number=None):
    """Replay the first debit with the sealed store at each depth of history."""
    bound = "index.nth(0) > 1"
    grant = 'grant, ["Unreported", _, _, _, _, attempt], trail'
    if number is not None:
        head, replay = PAUSES[number]
        reader, counter = f"routePause{number}", number + 1
        groups = (("seal, repeated", "local"), ("older, first", "rest"), ("early, middle", "past"))
        turns = groups[:head - 22]
        for n in range(number - 8, 48, -2):
            label = "initial" if n == number - 8 else f"first{n}"
            turns += ((f"{label}, previous{n}", f"journal{n}"),)
        # Deeper replays reuse the nested pair once all three named groups are occupied.
        pair = {
            52: groups[1], 54: ("early, oldest", "journal48"), 56: ("initial, oldest", "journal48"),
        }.get(number, ("first48, oldest", "journal48"))
        bound = f'index.nth(0) == {head} and facts.nth(2) == ["At", ["Number", {counter}]]'
        prefix = "".join(f"{seals}, {journal}, _, " for seals, journal in turns)
        pattern = f"[{prefix}[{pair[0]}, {pair[1]}, _], [{grant}]]"
        intact = f"[latest, prior, [number, [], kept], trail] ++ result.slice(0, {4 * len(turns) + 1})"

        def unknown(seals, journal):
            return f'{seals}, [{journal}.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]'

        earlier = ", ".join(unknown(*turn) for turn in turns)
        displaced = f'[latest, prior, [number, job, kept], ["Unknown"], {earlier}, [{unknown(*pair)}]]'
    elif archive:
        reader, replay, history = "routeArchive", "routeWinner", "[seal, older, rest, _]"
        intact = "[latest, prior, [number, [], kept], trail, result.nth(3)]"
        displaced = ('[latest, prior, [number, job, kept], ["Unknown"], '
                     '[seal, older, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]]]')
    else:
        reader, replay, history = "routeClosed", "routeGrant", "seal"
        intact = "[latest, prior, [number, [], kept], trail]"
        displaced = '[latest, prior, [number, job, kept], ["Unknown"]]'
    if number is None:
        pattern = f"[{grant}, {history}]"
    layer = Path(__file__).with_suffix(".rho").read_text()
    for key, value in (("READER", reader), ("REPLAY", replay), ("PATTERN", pattern), ("BOUND", bound),
                       ("INTACT", intact), ("DISPLACED", displaced)):
        require(layer.count(key) == 1, "unexpected closed turn template")
        layer = layer.replace(key, value)
    return layer


def install_after_ask(source, run, *, number):
    """Add one runner peek at the cell and archive for the named Pause."""
    name, reader = f"RoutePause{number}", f"routePause{number}"
    route = last_batch.reader_route(
        run, name, f'["{name}"]',
        "@facts, @store, @job, @journal <<- cell & @index <<- archive",
        f"{reader}!(facts, store, job, journal, index, height, *result)")
    prior = f'            ["{run}", ["RouteAsk{number}"]] =>'
    ask = f"routeAsk{number},"
    layer = closed_layer(number=number)
    for old, new in ((ask, f"{ask} {reader},"),
                     ("  contract entry(", layer + "\n  contract entry("), (prior, route + prior)):
        require(source.count(old) == 1, f"unexpected RouteAsk{number} installation")
        source = source.replace(old, new)
    check_replies.check(source)
    return source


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

    def route_closed(self, state, run, height, deploy, preferred, *, winner=None, pause_number=None):
        if pause_number is not None and (state[4][0] != PAUSES[pause_number][0] or
                                         model_flat.pack(state[0][2]) != ["At", ["Number", pause_number + 1]]):
            return []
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
        extended = pause_number is not None
        if job:
            # An empty prefix checks immutable records without establishing Event.
            trail = ["Unknown"]
            earlier = receipt.displaced_history(earlier) if extended else receipt.displaced_turn(earlier)
        view = [latest, prior, [number, job, events], trail]
        return [*view, *earlier] if extended else [*view, earlier]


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


def checked_turns(run, reader, at, views, *, displaced, at_rest):
    """Check overlapping seals oldest first, then locate the last surviving Buffer."""
    prior = views[0][1]
    first, fields, chunk, writers = sealed.checked_seal(run, reader, at, prior, position=20, max_head=21)
    require(first["head"] == 21, "preceding seal from another observation")
    writers.extend([first["event"], first["key"][0]])
    turns = []
    previous, preceding = first, prior
    for position, (latest, repeated, journal, trail) in enumerate(views, 21):
        if turns:
            # Only the head changes between the private seal and its next observation.
            page, entry = preceding
            check_receipt(dict(seal=repeated), dict(seal=[page, [at, position - 1, position, *entry[3:]]]))
        item, assignment, rows = checked_successor(run, reader, at, latest, position, previous, writers)
        item["buffer"] = trail
        turns.append((item, assignment, rows, journal))
        previous, preceding = item, latest

    # A Buffer erases every earlier journal, including the one for its
    # own input. A later Resume still has to match that exact Buffer.
    for item, _, _, journal in reversed(turns):
        trail = item["buffer"]
        if displaced:
            check_displaced(journal, trail, item["number"] + 1)
        else:
            pending = checked_journal(item, journal, trail, writers)
            if at_rest and item is turns[-1][0]:
                item["pending_input"] = pending
            displaced = bool(pending)
    previous, prior_journal = first, None
    for item, _, _, journal in turns:
        if item["buffer"] == ["Unknown"]:
            writers.append(item["event"])
        else:
            check_input_trail(item, item["buffer"], previous, prior_journal, writers)
        previous, prior_journal = item, journal
    return first, fields, chunk, writers, turns


def check_input_trail(item, trail, previous, journal, writers):
    opening = dict(asked=item["through"] - model_clients.WINDOW, step=item["key"][0])
    intake.check_trail(trail, item["event"], previous, opening, writers, prior=journal)


def rebuild(run, batch, heights, capacity, reader, view, *, live=None, winner=None, outcome=None, archive=None,
            delivery=None, pause52=None, pause54=None, pause56=None, pause58=None, pause60=None,
            pause62=None, pause64=None, pause66=None, pause68=None, max_head=22):
    """A later input may project this Rest privately. Check it before reading further."""
    require(outcome is None or winner is None, "conflicting input phases")
    require(live is None or (winner is None and outcome is None), "input requires a sealed predecessor")
    require(delivery is None or (outcome is not None and outcome[0] == "Helper"), "missing delivery phase")
    require(isinstance(view, list) and len(view) == 4, "missing closed turn")
    at = heights[-1][2]
    views = [view]
    if archive is not None:
        views.append(archive)
    if pause52 is not None:
        require(archive is not None, "missing intermediate seal")
        views.append(pause52)
    if pause54 is not None:
        require(pause52 is not None, "missing Pause 52")
        views.append(pause54)
    if pause56 is not None:
        require(pause54 is not None, "missing Pause 54")
        views.append(pause56)
    if pause58 is not None:
        require(pause56 is not None, "missing Pause 56")
        views.append(pause58)
    if pause60 is not None:
        require(pause58 is not None, "missing Pause 58")
        views.append(pause60)
    if pause62 is not None:
        require(pause60 is not None, "missing Pause 60")
        views.append(pause62)
    if pause64 is not None:
        require(pause62 is not None, "missing Pause 62")
        views.append(pause64)
    if pause66 is not None:
        require(pause64 is not None, "missing Pause 64")
        views.append(pause66)
    if pause68 is not None:
        require(pause66 is not None, "missing Pause 66")
        views.append(pause68)
    queued, check = delivery if delivery is not None else ([], None)
    at_rest = live is None and winner is None and outcome is None
    first, fields, chunk, writers, turns = checked_turns(
        run, reader, at, views, displaced=bool(queued), at_rest=at_rest)
    predecessor, _, _, prior_journal = turns[-1]
    minimum = predecessor["position"]

    if winner is not None:
        claim, (claim_fields, base, (_, _, question)), trail = winner
        successor.check_predecessor(predecessor, claim, base, question)
        claim_fields = claim_fields[:3]
    if outcome is not None:
        minimum += 1
        status, saved, head, trail = outcome
        claim, claim_fields, question = result.checked_outcome(
            run, reader, at, status, saved, head, predecessor, writers, position=minimum, delivery=check)
    if winner is not None or outcome is not None:
        writers.extend(claim["key"])
        if queued:
            require(trail == ["Unknown"], "Buffer replaced the current input journal")
            writers.append(claim["event"])
        else:
            check_input_trail(claim, trail, predecessor, prior_journal, writers)
    if live is not None:
        match live:
            case [facts, ["Request", str(source)], live_trail, attempt, list(extra)]:
                heard, opening = intake.checked_input(at, facts, source, live_trail, attempt, extra, predecessor,
                                                       writers, prior=prior_journal)
            case _:
                raise ValueError("missing current input")

    # Include the live input, Step and any rollback in the first peek's
    # writer check. The final manifest still checks against older pages.
    require(all(isinstance(w, str) and w for w in writers) and len(set(writers)) == len(writers),
            "missing or repeated writer in route observation")
    proof = rest.follow(run, batch, heights, capacity, first, fields, view[1], writers, change=None,
                        min_head=minimum, max_head=max_head)
    last = proof["next"]
    for item, assignment, rows, journal in turns:
        context = item["context"]
        expanded = [*context[:3], [context[3][0], *chunk, *last["context"][3][1:]]]
        last = past.expanded_note(run, item, assignment, item["recipe"], expanded, capacity)
        key, phase = {21: ("result", "rest" if at_rest and len(turns) == 1 else "prior_rest"),
                      22: ("outcome", "rest"), 23: ("outcome51", "rest52"),
                      24: ("outcome53", "rest54"), 25: ("outcome55", "rest56"),
                      26: ("outcome57", "rest58"), 27: ("outcome59", "rest60"),
                      28: ("outcome61", "rest62"), 29: ("outcome63", "rest64"),
                      30: ("outcome65", "rest66"), 31: ("outcome67", "rest68")}[item["position"]]
        proof[key] = last
        proof[phase] = rest_phase(item, journal)
        chunk = rows
    if winner is not None or outcome is not None:
        expanded = [*question[:3], [question[3][0], *chunk, *last["context"][3][1:]]]
        outcomes = {22: "outcome", 23: "outcome51", 24: "outcome53", 25: "outcome55", 26: "outcome57",
                    27: "outcome59", 28: "outcome61", 29: "outcome63", 30: "outcome65", 31: "outcome67",
                    32: "outcome69"}
        key = "grant" if winner is not None else outcomes[minimum]
        proof[key] = past.expanded_note(run, dict(claim, buffer=trail), claim_fields,
                                        claim["recipe"], expanded, capacity)
    elif live is not None:
        intake.expand_opening(proof, heard, opening, attempt, chunk, last, capacity)
    return proof


if __name__ == "__main__":
    print(MODEL.install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
