"""One runner peek across a rollback, a local query and a new MM2 repair."""
from pathlib import Path

from . import (check_replies, last_batch, model_allowance, model_claim, model_clients,
               model_encoding, model_flat, model_fresh_release, model_past_pair, model_release_race, model_release_refusal,
               model_serial, pending_query)
from .probe import require


class Repair(model_past_pair.PastPair):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text().replace("WINDOW", str(model_clients.WINDOW))
        layer = layer.replace("RECIPE_OK", model_encoding.recipe_guard()).replace("CUTOFF", str(self.cutoff))
        snapshot = "@facts, @store, @job, @journal <<- cell & @index <<- archive"
        page = last_batch.reader_route(run, "RepairPage", '["RepairPage", cursor, target]',
                                       snapshot, "repairPage!(facts.nth(3).nth(1), index, journal.nth(0), cursor, target, "
                                       "height, facts, store, job, journal.nth(2), *result)")
        claim = last_batch.reader_route(run, "RepairClaim", '["RepairClaim"]', snapshot,
                                        "repairClaim!(facts, store, job, journal.nth(0), index, height, *result)")
        hold = last_batch.reader_route(run, "RepairHold", '["RepairHold"]', snapshot,
                                       "repairHold!(facts, store, job, journal.nth(0), index, height, *result)")
        release = last_batch.reader_route(run, "RepairRelease", '["RepairRelease"]', snapshot,
                                          "repairRelease!(facts, store, job, journal, index, height, *result)")
        saved = last_batch.reader_route(run, "RepairReturn", '["RepairReturn", target]', snapshot,
                                       "repairReturn!(facts, store, job, journal.nth(0), index, target, height, *result)")
        route = last_batch.reader_route(run, "RepairLink", '["RepairLink", target]', snapshot,
                                        "repairLink!(index, journal.nth(0), facts, store, job, target, height, false, *result)")
        head = last_batch.reader_route(run, "RepairHead", '["RepairHead"]', snapshot,
                                       "repairLink!(index, journal.nth(0), facts, store, job, [], height, true, *result)")
        history = f'            ["{run}", ["ModelHistory", target]] =>'
        for old, new in (
            # On this installation either model client could have won each
            # of the two ordinary questions before the change of repair.
            ('["clientA", through, ["clientA", start, _], _], base,',
             '["clientA", through, [client, start, started], _], base,'),
            ('repair, _, _], [], _],\n                  ["helper", _, _],',
             'repair, _, _], [], noted],\n                  ["helper", _, claimed],'),
            ('if (key == [step, start] and step == ask and step == ref and input == event and',
             f'''if (key == [step, start] and step == ask and step == ref and input == event and
                      (client == "clientA" or (client == "clientB" and started > through)) and
                      not ({model_clients.WINDOW} > through) and
                      not ((through - {model_clients.WINDOW}) > started) and not (started > noted) and
                      not (noted > claimed) and not (claimed > height) and'''),
            ('["clientA", _, ["clientA", won, _], _], origin,',
             '["clientA", priorThrough, [priorClient, won, priorStart], _], origin,'),
            ('active, _, _], [], _],\n                            ["helper", _, sent],',
             'active, _, _], [], priorNote],\n                            ["helper", _, sent],'),
            ('priorEvent == source and source != event and spent ==',
             f'''(priorClient == "clientA" or (priorClient == "clientB" and priorStart > priorThrough)) and
                                not ({model_clients.WINDOW} > priorThrough) and
                                not ((priorThrough - {model_clients.WINDOW}) > priorStart) and
                                not (priorStart > priorNote) and
                                not (priorNote > sent) and not (sent > height) and
                                priorEvent == source and source != event and spent =='''),
            ("readPage, pastPair,", "readPage, pastPair, repairClaim, repairHold, repairRelease, repairReturn, repairPage, repairLink,"),
            ("  contract entry(", layer.replace("RUN_ID", run) + "\n  contract entry("),
            (history, page + route + head + claim + hold + release + saved + history),
        ):
            require(source.count(old) == 1, f"unexpected PastPair controller near {old}")
            source = source.replace(old, new)
        source = model_release_refusal.guard_release(source)
        check_replies.check(source)
        return source

    @staticmethod
    def valid_start(client, through, started, height):
        return ((client == "clientA" or client == "clientB" and started > through)
                and 0 <= through - model_clients.WINDOW <= started <= height)

    @classmethod
    def valid_grant(cls, client, through, started, noted, height, *, sent=None):
        return (cls.valid_start(client, through, started, noted) and noted <= height
                and (sent is None or noted <= sent <= height))

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if model_release_refusal.incomplete_release(state, actor, signal):
            return "Ignored", state, ["Quiet"], []
        if actor != "runner" and signal[:1] in (
                ["RepairLink"], ["RepairPage"], ["RepairHead"], ["RepairClaim"], ["RepairHold"],
                ["RepairRelease"], ["RepairReturn"]):
            return "Ignored", state, ["Quiet"], []
        match signal:
            case ["RepairClaim"]:
                view = self.claim(state, height)
            case ["RepairHold"]:
                view = self.hold(state, height)
            case ["RepairRelease"]:
                view = self.release(state, run, height)
            case ["RepairReturn", target]:
                view = self.saved_return(state, run, target, height)
            case ["RepairPage", cursor, target]:
                result = super().transition(state, actor, ["PastPage", cursor], deploy,
                                            run=run, height=height, preferred=preferred)
                if result is None:
                    return None
                view = self.page(state, run, result[3][1], target, height)
            case ["RepairLink", target]:
                view = self.link(state, run, target, height)
            case ["RepairHead"]:
                view = self.link(state, run, [], height, single_note=True)
            case _:
                return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if view is None:
            return None
        return signal[0], state, ["Quiet"], [deploy, view]

    @staticmethod
    def first_position(facts, page, position):
        # A completed pair left one additional Ask but no additional
        # Pause. The worker still has to prove the pair on this history.
        return (position == page or
                position == page + 1 and model_flat.pack(facts[4]) == ["Model", ["Number", 2 * page + 10]])

    def claim(self, state, height):
        """A first debit on the revised tool. The previous Note is still the archive head."""
        facts, store, job, _, index, *_ = state
        match job, index, model_flat.pack(facts[3]):
            case (["ModelJob", ["Question", event, step], "clientA", through, [client, start, at], recipe],
                  [count, [old, prior], _, debit], ["Past", [["User", "query-send"], ["Checkpoint", page, _, _]]]):
                expected = "Spaced1" if through - model_clients.WINDOW < model_encoding.SWITCH else "Compact1"
                if (store[0] == 4 and count > 3 and self.first_position(facts, page, count + 1)
                        and old != step and prior != start
                        and debit == [event, 1, 2, [step, start], []] and recipe == expected
                        and self.valid_start(client, through, at, height) and height < self.cutoff):
                    return model_claim.snapshot(state[:6], step, height)
        return []

    def hold(self, state, height):
        """A live first hold must still describe the question saved by ReportModel."""
        facts, store, job, decisions, index, slots, *_ = state
        match job, index, model_flat.pack(facts[3]):
            case (["Reported", event, step, start, report, lost, ["NoReply"], [client, through, recipe], late],
                  [count, key, saved, debit], ["Past", [["User", "query-send"], ["Checkpoint", page, _, _]]]):
                expected = "Spaced1" if through - model_clients.WINDOW < model_encoding.SWITCH else "Compact1"
                if (store[0] != 4 or count <= 4 or not self.first_position(facts, page, count)
                        or key != [step, start] or start in saved
                        or debit != [event, 1, 2, key, []] or not lost <= height < self.cutoff or recipe != expected):
                    return []
            case _:
                return []
        if count not in slots:
            return None
        live = pending_query.read([facts, store, ["Question", event, step], decisions])
        match model_allowance.lookup(index, slots, []):
            case [[old, prior] as previous, [_, ["ModelReport", [["clientA", window, [who, winner, called], encoding],
                                                                 base, wait] as record, writer, at],
                                             [], [["NoReply"], spent]]]:
                if (old != step and prior != start and live == [base, wait] and spent == debit
                        and (writer, at, who, winner, window, encoding) == (report, lost, client, start, through, recipe)
                        and self.valid_start(client, through, called, lost)):
                    return ["Held", height, count, previous, debit, record, report, lost, late]
        return []

    def release(self, state, run, height):
        """The checkpoint pins the first report even when the second occupies the head."""
        facts, store, job, _, index, *_ = state
        match model_flat.pack(facts[3]):
            case ["Past", [["User", "query-send"], ["Checkpoint", page, _, _]]] if (
                    store[0] == 4 and page > 4 and height < self.cutoff):
                pass
            case _:
                return []
        match index[0] - page, job:
            case 0, ["Released", *_]:
                target = "Released"
            case 0, ["ModelJob", _, "clientA", _, _, _]:
                target = "Ask"
            case 1, ["Reported", _, _, _, _, _, ["NoReply"], _, _]:
                target = "NoReply"
            case _:
                return []
        view = model_release_refusal.read_release(state[:8], run, target, height)
        if not view:
            return view
        _, (fields, _, _), _, lost = view[4][1]
        priority, through, (client, _, called), recipe = fields
        expected = "Spaced1" if through - model_clients.WINDOW < model_encoding.SWITCH else "Compact1"
        if priority != "clientA" or recipe != expected or not self.valid_start(client, through, called, lost):
            return []
        phase = view[-1]
        if phase != ["Released"]:
            priority, _, claim, _ = phase[2]
            if priority != "clientA" or (claim and claim[0] not in model_clients.CLIENTS):
                return []
        return view

    def saved_return(self, state, run, target, height):
        """Use the same position before and after the winning AnswerModel."""
        match target:
            case [int(position), str(step), str(start)] if type(position) is int:
                if position == state[4][0] + 1:
                    claim = self.claim(state, height)
                    return claim if claim and claim[4][3] == [step, start] else []
                return self.link(state, run, target, height, single_note=True)
        return []

    def page(self, state, run, page, target, height):
        index, slots = state[4:6]
        pin = target if target != [] else [index[0], *index[1]]
        match pin, model_flat.pack(page):
            case ([int(pos), str(step), str(start)], [["Checkpoint", number, total, _], rows]) if (
                    type(pos) is int and 3 < pos <= index[0] and number in (pos, pos + 1)):
                pass
            case _:
                return []
        match rows:
            case [["Rested"], ["Did", "propose", ["Compared", ticket, _, _, _, _]],
                  ["Did", "propose", _], ["User", "include-waiting"], _]:
                if number == pos + 1 and ticket in state[3]:
                    return [height, index[0], pin, page, ["Lesson", state[3][ticket]]]
                return []
            case [["Rested"], ["Did", "send.0", ["OwnerConfirmed", _, hold, owner]],
                  ["Did", "open_tasks", value], ["User", "query-send"], ["Checkpoint", prior, size, _] as tail]:
                pass
            case _:
                return []
        try:
            slot = model_allowance.lookup(index, slots, pin)
            match model_flat.pack(slot):
                case [[_, _], [ask, ["ModelNote", ["clientA", through, [client, won, at], _], _,
                      ["Context", [4, repair, _, _, _], ["Question", event, question], [["User", "query-send"], root]],
                      ["send.0", "fixture", source, ref, _, active, note, answer] as offer, _, noted],
                      ["helper", winner, sent], [["HTTP", "200", _, writer, _, _], debit]]]:
                    if (step == ask == question == ref and source == event and start == won == writer
                            and ((debit == [event, 1, 2, [step, start], []] and slot[0][1] not in index[2])
                                 or (number == pos and debit == [event, 2, 2, [step, start], []]))
                            and self.valid_grant(client, through, at, noted, height, sent=sent)
                            and prior + 1 == number and total == size + 4 and root == tail
                            and active == repair and answer == value):
                        saved = model_flat.pack(state[-2][note, winner])
                        expected = ["OwnerConfirmed", ["Accepted", run, offer, winner], hold, owner]
                        if saved == rows[1] == ["Did", "send.0", expected]:
                            if debit[1] == 1:
                                return [height, index[0], pin, page, ["Delivery", slot]]
                            # The first grant produced a report but no Pause.
                            # Follow the Note's predecessor in this same snapshot.
                            target = [pos - 1, *slot[0]]
                            release = model_fresh_release.snapshot(
                                [*state[:6], state[7]], run, target, height, state[6])
                            status = ["OwnerConfirmed", winner, hold, owner]
                            delivery = [height, pin, index[0], *slot, status]
                            pair = model_fresh_release.archived(release, delivery)
                            if pair:
                                return [height, index[0], pin, page, ["Successor", pair]]
                            return pair
        except KeyError:
            return None
        return []

    def link(self, state, run, target, height, *, single_note=False):
        decisions, index, slots = state[3:6]
        count, head = index[:2]
        match target:
            case []:
                position, key = count, head
            case [int(position), str(step), str(start)] if type(position) is int:
                key = [step, start]
            case _:
                return []
        try:
            current = model_allowance.lookup(index, slots, target)
        except KeyError:
            return None
        match model_flat.pack(current):
            case [[old, grant], [step, ["ModelNote", ["clientA", through, [client, start, started], _], base,
                  ["Context", [4, repair, [ticket, check, owner, mode, _], fallback, rows] as original,
                   ["Question", event, ask], [["User", "query-send"], ["Checkpoint", page, total, _]] as past],
                  ["send.0", "fixture", source, query, ["Number", n], active, _, value] as offer, _, noted],
                  delivery, [["HTTP", "200", _, writer, _, _], debit]]]:
                if not (position > 4 and (position != count or key == head)
                        and key == [step, start] and step == ask == query and event == source
                        and self.valid_grant(client, through, started, noted, height)
                        and repair == active == owner and start == writer and debit == [event, 1, 2, key, []]
                        and mode in ("Augment", "Replace") and ticket in decisions):
                    return []
            case _:
                return []
        facts, store, job = model_flat.pack(state[:3])
        witness = []
        match delivery:
            case []:
                expected = ["State", ["Turn", ["Think"]], ["At", ["Number", n + 1]],
                            ["Past", [["Did", "open_tasks", value], *past]], ["Ready"]]
                if not (position == count and key == head and debit == index[3] and store == original
                        and facts == expected and job == ["Offered", offer]):
                    return []
                witness = [state[2]]
            case ["helper", sender, claimed] if noted <= claimed <= height and job != ["Offered", offer]:
                if single_note and position == count:
                    match job:
                        case ["Offered", _]:
                            return []
                        case ["Started", live, winner] | ["Held", live, winner, _]:
                            if live != offer or winner != sender:
                                return []
                        case ["Buffered", [ref, _, _], ["Held", live, winner, hold]]:
                            if live != offer or winner != sender or ref != hold:
                                return []
            case _:
                return []
        if single_note:
            if decisions[ticket] != [["Decide", ticket, check, mode], repair, "Adopted", [3, base], [4, repair]]:
                return []
            return [height, position, current, decisions[ticket], *witness]
        prior = self.read_prior(state[-2], state, run, [position - 1, old, grant], height)
        if not prior:
            return prior
        earlier = self.ordinary(prior[3:5], [old, grant], height)
        if not earlier:
            return []
        last, size, number, before, origin, original, _, sent = earlier
        match original:
            case [2, previous, [first, tested, earlier_owner, "Replace", _],
                  [_, _, creator, "Extend", _] as original_fallback, data]:
                if (previous == earlier_owner and previous != repair and first != ticket and event != before
                        and fallback == original_fallback and creator == origin and base not in (origin, previous)
                        and rows == data + [["D", "open"]] and sent <= through - model_clients.WINDOW
                        and (page, total, n) == (last + 3, size + 11, number + 7)
                        and decisions.get(first) == [["Decide", first, tested, "Replace"], previous,
                                                     "Adopted", [1, origin], [2, previous]]
                        and decisions[ticket] == [["Decide", ticket, check, mode], repair,
                                                  "Adopted", [3, base], [4, repair]]):
                    return [height, count, current, prior[5], decisions[first], decisions[ticket], target, *witness]
        return []


MODEL = Repair("clientA", model_past_pair.MODEL.cutoff)


def fixture(run, keys):
    # Keep the runner, two clients and all three publication workers distinct.
    source = MODEL.install(run, keys, preferred="clientA")
    source, seed = model_serial.seeded_copy(source, run, model_release_race.MODEL)
    return source, [*seed, {}, {}]
