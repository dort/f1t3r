"""One runner peek across a rollback, a local query and a new MM2 repair."""
from pathlib import Path

from . import (check_replies, last_batch, model_allowance, model_clients, model_flat,
               model_past_pair, model_release_race, model_serial)
from .probe import require


class Repair(model_past_pair.PastPair):
    def install(self, run, keys, *, preferred):
        source = super().install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text().replace("WINDOW", str(model_clients.WINDOW))
        route = last_batch.reader_route(run, "RepairLink", '["RepairLink", target]',
                                        "@facts, @store, @job, @journal <<- cell & @index <<- archive",
                                        "repairLink!(index, journal.nth(0), facts, store, job, target, height, *result)")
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
            ("readPage, pastPair,", "readPage, pastPair, repairLink,"),
            ("  contract entry(", layer + "\n  contract entry("),
            (history, route + history),
        ):
            require(source.count(old) == 1, f"unexpected PastPair controller near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    @staticmethod
    def valid_grant(client, through, started, noted, height, *, sent=None):
        return ((client == "clientA" or client == "clientB" and started > through)
                and 0 <= through - model_clients.WINDOW <= started <= noted <= height
                and (sent is None or noted <= sent <= height))

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        if len(signal) != 2 or signal[0] != "RepairLink":
            return super().transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        view = self.link(state, run, signal[1], height)
        if view is None:
            return None
        return "RepairLink", state, ["Quiet"], [deploy, view]

    def link(self, state, run, target, height):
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
                if not (position > 4 and key == [step, start] and step == ask == query and event == source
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
            case ["helper", _, claimed] if noted <= claimed <= height and job != ["Offered", offer]:
                pass
            case _:
                return []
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
