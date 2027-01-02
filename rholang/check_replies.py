"""Structural regression check for the rendered MM2 task controllers.

Walk the process syntax, pinning the store and row constructors. Each alternative
yields a set of possible channel operations. Parallel composition combines them.
Verify each private contract against the same reply signature its callers use.
This assumes well-formed data, terminating recursion and the kernel's bindings.
It is neither a Rholang compiler nor a proof of progress.
"""
from graphlib import TopologicalSorter
import json
import re

from .probe import require


# These matches destructure inputs produced internally. Pin the full pattern
# lists so dropping even one case, or introducing another assumption, fails.
SHAPES = {
    ("derive", "program"): ("[]", "[[head,body]...tail]"),
    ("derive", "body"): ("[[p,x]]", "[[p,x],[q,y]]"),
    ("selectIds", "rows"): ("[]", "[[key,status]...tail]"),
    ("expectedIds", "rows"): ("[]", "[[key,status]...tail]"),
    ("examine", "tests"): ("[]", "[[status,want]...tail]"),
    ("taskStep", "store"): ("[revision,base,current,fallback,rows]",),
}
SIX = {"govern", "decline", "hear", "finishCheck", "taskStep", "sendStep", "confirmStep",
       "bufferStep", "bufferReply", "lessonStep", "packageStep", "modelStep", "outageStep", "linkStep",
       "startDelivery", "replayDelivery", "resolveStep", "retireStep", "reportModel",
       "refusalStep", "reserveModel", "putResolution", "liveStep", "resumeRelease", "wakeStep", "beginBody"}
STORES = {"cell": 4, "archive": 1, "links": 1, "priorNotes": 1}
SYSTEM = {"data": 3, "blockData": 3}
# These are the complete producers of stores in the task kernel. The last
# field is inherited rows or a list extended by one pair. Whitespace and
# comments have already been removed by the tokenizer.
INITIAL_STORE = '[0,"genesis",[],[],[["A","open"],["B","done"]]]'
STORE_WRITES = {
    ("hear", '[revision,base,current,[],rows++[["C","waiting"]]]'),
    ("out", '[revision+1,identity,manifest,current,rows]'),
    ("out", '[revision,base,current,fallback,rows++[["D","open"]]]'),
    ("out", '[revision+1,identity,fallback,[],rows]'),
}
# The indexed copy uses Note slots. ModelRecorded also has one immutable
# address per confirmed send. Uniqueness of deploy IDs remains an assumption.
NOTE = "@[*notes, pair]"
NOTE_IO = {"writeNote": "!", "peekNote": "<<-"}
CONFIRMATION = "@[*confirmations, note, winner]"
PAGE = "@[*pages, position]"
SEND = "@[*sends, position]"
ROUTE = "@[*routes, pair]"
PRIVATE = {NOTE, CONFIRMATION, PAGE, SEND, ROUTE}
INDEX_WRITES = {
    ("writeNote", "[pair,index.nth(1).set(pair.nth(0),[pair.nth(1),[]])]"),
    ("startDelivery", "index"),
    ("startDelivery", '[index.nth(0),index.nth(1).set(step,[index.nth(0).nth(1),["helper",identity,height]])]'),
}
# Only the allowance copy addresses immutable records by position.
RESERVATIONS = {
    ("reserveModel", "index"),
    ("reserveModel", "[index.nth(0),index.nth(1),index.nth(2),[input,spent+1,LIMIT,[ask,details.nth(0)],summary]]"),
    ("startDelivery", "index"),
}
POSITION_WRITES = RESERVATIONS | {
    ("writeNote", "[pair.nth(0),key,index.nth(2),budget]"),
    ("startDelivery", '[index.nth(0),index.nth(1),index.nth(2).set(step,["helper",identity,height]),index.nth(3)]'),
}
SEND_WRITES = RESERVATIONS | {
    ("writeNote", '[pair.nth(0),key,index.nth(2).set("Send",[]),budget]'),
    ("startDelivery", '[index.nth(0),index.nth(1),index.nth(2).set("Send",["helper",identity,height]),index.nth(3)]'),
}
TOKEN = re.compile(r'"(?:\\.|[^"\\\n])*"|//[^\n]*|@\[\*(?:notes|routes), pair\]|@\[\*confirmations, note, winner\]|@\[\*(?:pages|sends), position\]|<<-|<-|=>|!=|\w+|\S')
CLOSE = {"(": ")", "[": "]", "{": "}"}

# A peek has no negative reply on an absent channel. Pin the small
# selection process as a unit, including which arm may issue the peek.
# Counting replies on each arm would also accept the two arms reversed.
POSITION_LOOKUP = """
    { new selected in {
        match target {
            [] => selected!(index.nth(0), index.nth(1))
            [Int, String, String] => selected!(target.nth(0), [target.nth(1), target.nth(2)])
            _ => selected!(0, [])
        } |
        for (@position, @key <- selected) {
            if (position > 0 and not (position > index.nth(0))) {
                peekNote!([position], key, index.nth(2), *out)
            } else { out!([]) }
        }
    } }
"""

# Reply counts cannot catch a negative slice start. Only the flat
# DeliveryStatus copy knows the length of the expected suffix.
CONFIRMATION_SLICE = TOKEN.findall("""
    { if (past.length() > noted.length()) {
        match past.slice(past.length() - (noted.length() + 1), past.length()) {
""")

# Only a successful rewrite may publish a row. A pending send has
# no row, so the private peek is restricted to strict predecessors.
SAVE_ROW = TOKEN.findall("""
    ["Note", after, ["Quiet"], []] => { new saved in {
        saveConfirmation!(offer.nth(6), winner, after.nth(3).nth(1).nth(0), *saved) |
        for (_ <- saved) { out!("Recorded", after, store, [], ["Quiet"], [winner, hold, identity]) }
    } }
""")
READ_ROW = TOKEN.findall("""
    if (target.nth(0) < index.nth(0) and target.nth(2) == start and step == ask) {
        for (@row <<- @[*confirmations, note, winner]) {
""")
MATCH_ROW = TOKEN.findall("if (sent == entry.nth(1).nth(1).nth(4) and writer == winner) {")

# On the separate delivery copy the private Note check can only peek.
# Entry takes both stores after the result, then compares that same snapshot.
DELIVERY_PEEK = TOKEN.findall("""
    { for (@facts, @store, @job, @decisions <<- cell & @index <<- archive) {
        new result, checked in {
            if (actor == "helper" and job == ["Offered", offer]) {
                govern!(actor, ["Start", offer], identity, facts, store, job, height, *result)
            } else { decline!(facts, store, job, *result) } |
            for (@kind, @after, @chosen, @waiting, @effect, @details <- result) {
                match [kind, store.nth(3)] {
                    ["Started", [_, _, _, "Extend", _]] => {
                        new loaded in {
                            lookupNote!(index, [], *loaded) |
                            for (@entry <- loaded) {
                                match entry {
                                    [_, [step, ["ModelNote", [_, _, [_, start, _], _], _, ["Context", original, _, past],
                                        ["send.0", "fixture", input, ask, _, _, _, value], _, noted], [],
                                        [["HTTP", "200", _, writer, _, _], [event, spent, cap, grant, prior]]]] => {
                                        if (index.nth(1) == [step, start] and writer == start and grant == [step, start] and
                                            event == input and index.nth(3) == [event, spent, cap, grant, prior] and
                                            offer == entry.nth(1).nth(1).nth(4) and step == ask and original == store and
                                            facts.nth(3) == ["Past", ([["Did", "open_tasks", value]] ++ past)] and
                                            not (height < noted)) {
                                            checked!(true, step)
                                        } else { checked!(false, []) }
                                    }
                                    _ => checked!(false, [])
                                }
                            }
                        }
                    }
                    ["Started", []] => checked!(true, [])
                    _ => checked!(false, [])
                } |
                for (@valid, @key <- checked) {
                    if (valid) { out!([[facts, store, job, decisions, index], waiting, key, identity]) }
                    else { out!([facts, store, job]) }
                }
            }
        }
    } }
""")
DELIVERY_COMMIT = TOKEN.findall("""
    ["Start", offer]] => { for (@actor <- role) { new prepared in {
    checkDelivery!(actor, offer, *actual.toString(), height, *prepared) |
    for (@proof <- prepared) {
        match proof {
            [snapshot, waiting, step, identity] => {
                for (@facts, @store, @job, @decisions <- cell & @index <- archive) {
                    if (snapshot == [facts, store, job, decisions, index]) {
""")


def width(contract):
    return 6 if contract in SIX else 3 if contract == "invokeTask" else 1


def check_path(path, contract):
    """A receive must have one producer of its arity, independent of that receive."""
    sent, taken, reads, graph = {}, {}, set(), TopologicalSorter()
    note = NOTE_IO.get(contract)
    for channel, operation, count, waits in path:
        if channel == ROUTE:
            require((contract, operation) in (("writeNote", "!"), ("routeHistory", "<<-"),
                                              ("routePair", "<<-"), ("routeRelease", "<<-"), ("routeHold", "<<-"),
                                              ("routeDecision", "<<-"), ("reportRoute", "<<-"))
                    and count == 1, "unexpected archived route operation")
            continue
        if channel == SEND:
            require(operation == NOTE_IO.get(contract) and count == 1, "unexpected archived send operation")
            continue
        if channel == PAGE:
            require((contract, operation) in (("sealPast", "!"), ("readPage", "<<-"))
                    and count == 1, "unexpected Past page operation")
            continue
        if channel == CONFIRMATION:
            require((contract, operation) in (("saveConfirmation", "!"), ("readRecorded", "<<-"),
                                              ("repairPage", "<<-"), ("spendPast", "<<-"),
                                              ("spendConfirmation", "<<-"), ("routePaused", "<<-"),
                                              ("routeSealed", "<<-"), ("routeHelper", "<<-"))
                    and count == 1, "unexpected confirmation operation")
            continue
        if channel == NOTE:
            require(operation == note and count == 1, "unexpected immutable Note operation")
            note = None
            continue
        if channel in STORES:
            require(count == STORES[channel], f"wrong arity on {channel}")
            if contract == "checkDelivery":
                require(operation == "<<-", "delivery preparation may only peek")
            else:
                require(channel != "cell" or contract == "entry", "only entry may touch cell")
            if operation != "!":
                require(channel not in reads, f"second read of {channel}")
                reads.add(channel)
            if operation == "<<-":
                continue
        require(operation != "<<-", f"unexpected peek on {channel}")
        uses = sent if operation == "!" else taken
        require(channel not in uses, f"duplicate {operation} on {channel}")
        uses[channel] = count
        if operation == "!":
            graph.add(channel, *waits)
    require(note is None, "missing immutable Note operation")
    reply = "reply" if contract == "entry" else "out"
    require(reply not in taken and sent.pop(reply, None) == width(contract), f"expected one reply on {reply}")
    if contract == "entry":
        require([n for channel, n in taken.items() if channel.startswith("role@")] == [1], "missing role check")
    require(sent == taken, f"unmatched sends {sent} and receives {taken}")
    # A private reply name cannot be its own prerequisite, even indirectly.
    graph.prepare()


# The two installed readers accept different phases and return different
# projections. Pin their common priorDelivery call and pair checks together.
PRIOR_PAIR_GUARD = """
        if (position > 3 and not (lost < called)) { new prior in {
        priorDelivery!(facts, store, job, index, position - 1, step, start, called,
                       height, journal.nth(2), [], *prior) |
        for (@pair <- prior) { match pair {
        [_, [old, _, _], _, _, _, _, _, ["Archived", _, _, [_, 2, 2, key, []] ...rest]] => {
        if (old == (position - 2) and key == [step, start]) {
"""


PRIOR_MATCH = """match release {
        [_, [position, _, _], _, [step, start],
         [_, ["ModelReport", [[_, _, [_, _, called], _], _, _], _, lost], _, _], _, _, _] => {
""" + PRIOR_PAIR_GUARD + """
        out!([release, pair]) } else { out!([]) } } _ => out!([])
        } } } } else { out!([]) } } _ => out!([]) }"""

SPEND_PRIOR_BODY = (
    ("spendPrior", "resolvedNote", """new found in {
        resolvedNote!(facts, store, job, index, target, height, journal.nth(2), *found) |
        for (@release <- found) { """ + PRIOR_MATCH + " } }"),
)


# Spend can follow a release across two snapshots or a fresh Ask
# through the preceding confirmed pair. Pin the lookups, bindings and
# final decision check. Swapping the previous Step and Start preserves arity.
SPEND_PRIOR_GUARDS = (
    ("entry", '"SpendPrior"', """["RUN_ID", ["SpendPrior", target]] => {
        for (@actor <- role) { if (actor == "runner") {
        for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
        new result in { spendPrior!(facts, store, job, journal, index, target, height, *result) |
        for (@record <- result) { reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "SpendPrior",
        "effect": ["Quiet"], "details": [*actual.toString(), record]}) } } } } else {
        reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "Ignored", "effect": ["Quiet"], "details": []}) } } }"""),
    ("releasePhase", "reportedAgain", """[1, ["Reported", _, _, _, _, _, ["NoReply"], _, _]] => {
        if (store == original and facts.nth(3) == ["Past", past] and
            facts.nth(4) == ["Model", ["Number", (n + 1)]]) {
        reportedAgain!(index, job, key, input, base, store, past, n, *out)
        } else { out!([]) } }"""),
    ("reportedAgain", "lookupNote", """lookupNote!(index, [], *found) |
        for (@entry <- found) { match [entry, job] {
        [[link, [step, ["ModelReport", [[priority, through, [client, start, called], recipe],
         origin, wait], writer, lost], [], [["NoReply"], debit]]],
         ["Reported", event, ask, winner, report, at, ["NoReply"], assignment, late]] => {
        if (link == previous and origin == base and input == event and step == ask and
            start == winner and writer == report and lost == at and
            assignment == [client, through, recipe] and index.nth(1) == [step, start] and
            debit == [input, 2, 2, [step, start], []] and debit == index.nth(3) and
            wait == ["AwaitAnswer", ["Number", (n + 1)], ["Context", store, ["Question", input, step], past]]) {
        out!(["Reported", step, [priority, through, [client, start, called], recipe],
              debit, writer, lost, late]) } else { out!([]) } } _ => out!([])"""),
)

# A successful reservation is the only writer of the latest model route.
# The two old readers take the very same snapshot, selected by the job.
SPEND_ROUTE_GUARDS = (
    ("modelStep", '"East1"', """((actor == "clientA" and signal ==
        ["StartModel", n, input, ask, [store.nth(1), recipe, "East1"]]) or
        (actor == "clientB" and signal == ["StartModel", n, input, ask, [store.nth(1), recipe, "West1"]]))) {
        reserveModel!(input, ask, facts, store, job,
            ["ModelJob", job.nth(1), available.nth(2), through, [actor, identity, height], recipe],
            [identity, n, input, ask, signal.nth(4), actor, height], *out)
        } else { decline!(facts, store, job, *out) }"""),
    ("reserveModel", '"Route"', """for (@spent, @summary <- choose) {
        if (spent < 2) { archive!([index.nth(0), index.nth(1), index.nth(2).set("Route", details),
            [input, spent + 1, 2, [ask, details.nth(0)], summary]]) |
            out!("ModelStarted", facts, store, waiting, ["Quiet"], details)
        } else { archive!(index) | decline!(facts, store, job, *out) } }"""),
    ("entry", '"SpendRoute"', """["RUN_ID", ["SpendRoute"]] => {
        for (@actor <- role) { if (actor == "runner") {
        for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
        new result in { spendRoute!(facts, store, job, journal, index, height, *result) |
        for (@record <- result) { reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "SpendRoute",
        "effect": ["Quiet"], "details": [*actual.toString(), record]}) } } } } else {
        reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "Ignored", "effect": ["Quiet"], "details": []}) } } }"""),
    ("spendRoute", "contains", """if (index.nth(2).contains("Route")) { new found in {
        match job {
          ["ModelJob" ...rest] => spendInterrupted!(facts, store, job, journal, index, height, *found)
          _ => spendOutcome!(facts, store, job, journal, index, height, *found)
        } | for (@pair <- found) { match pair {
        [[_, _, _, _, _, [_, _, ["SupersedeModel", ["Number", n], input, _, repair, _, _, "owner"]], _,
          [_, step, [_, _, [client, start, at], recipe], debit ...tail]], _] => {
          match index.nth(2).get("Route") { [_, _, _, _, [_, _, route], _, _] => {
          if (((client == "clientA" and route == "East1") or (client == "clientB" and route == "West1")) and
              debit == [input, 2, 2, [step, start], []] and debit == index.nth(3) and
              index.nth(2).get("Route") == [start, ["Number", (n + 1)], input, step, [repair, recipe, route], client, at]) {
            out!([index.nth(2).get("Route"), pair])
          } else { out!([]) } } _ => out!([]) } } _ => out!([]) } }
        } } else { out!([]) }"""),
)

# Only read the private route at an allocated position. The winning
# details select a Note with the same writers, never today's live job.
ROUTE_HISTORY_GUARDS = (
    ("entry", '"RouteHistory"', """["RUN_ID", ["RouteHistory", position]] => {
        for (@actor <- role) { if (actor == "runner") { for (@index <<- archive) {
        new result in { routeHistory!(index, position, height, *result) |
        for (@record <- result) { reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "RouteHistory",
        "effect": ["Quiet"], "details": [*actual.toString(), record]}) } } } } else {
        reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "Ignored", "effect": ["Quiet"], "details": []}) } } }"""),
    ("routeHistory", ROUTE, """match position { Int => {
        if (position > 0 and not (position > index.nth(0))) {
        new selected in { selected!([position]) | for (@pair <- selected) {
        for (@details <<- @[*routes, pair]) { match details {
        [start, number, input, step, [repair, recipe, route], client, at] => {
        new found in { lookupNote!(index, [position, step, start], *found) |
        for (@slot <- found) { match slot {
        [_, [ask, ["ModelNote", [_, _, claim, encoding], _,
        ["Context", [_, base, _, _, _], question, _],
        ["send.0", "fixture", event, writer, n, version, _, _], _, noted], _, [_, [source, used, 2, key, []]]]] => {
        if (((client == "clientA" and route == "East1") or (client == "clientB" and route == "West1")) and
            claim == [client, start, at] and encoding == recipe and
            question == ["Question", input, step] and base == repair and
            ask == step and event == input and writer == step and
            n == number and version == repair and not (at > noted) and
            not (noted > height) and source == input and
            (used == 1 or used == 2) and key == [step, start]) {
          out!([height, position, index.nth(0), details, slot])
        } else { out!([]) } } _ => out!([]) } } } } _ => out!([]) } } } }
        } else { out!([]) } } _ => out!([]) }"""),
)


def live_route_entry(kind, reader, target=None):
    return ("entry", f'"{kind}"', """["RUN_ID", ["%s"]] => {
        for (@actor <- role) { if (actor == "runner") {
        for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
        new result in { %s!(facts, store, job, journal, index, %sheight, *result) |
        for (@record <- result) { reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "%s",
        "effect": ["Quiet"], "details": [*actual.toString(), record]}) } } } } else {
        reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "Ignored", "effect": ["Quiet"], "details": []}) } } }"""
            % (kind, reader, f'"{target}", ' if target else "", kind))


def route_answer_guards():
    # Use the two complete reports accepted at AnswerModel, including
    # the winning Start in the middle of each byte sequence.
    from .model_body import reports
    spaced, compact = (json.dumps(row).replace('"START_ID"', "start") for row in reports("START_ID"))
    return (
        live_route_entry("RouteAnswer", "routeAnswer"),
        ("routeAnswer", "routeOffer", """
            new found in {
              routeOffer!(facts, store, job, journal, index, height, *found) |
              for (@view <- found) {
                match view {
                  [[start, ["Number", n], input, _, _, _, _],
                   [_, count, [link, [_, ["ModelNote", [_, through, _, _], base,
                     ["Context", _, _, [_, cursor]], _, _, _], [], [body, _]]], _, _]] => {
                    if (body == %s or body == %s) {
                      new checked, prior in {
                        replayPaused!(journal.nth(0), view.nth(1).nth(2).nth(1).nth(1), *checked) |
                        routeSealed!(facts.nth(3).nth(1), journal.nth(0), index, count - 1, height, *prior) |
                        for (@valid <- checked; @sealed <- prior) {
                          match sealed {
                            [[checkpoint, _], [_, _, _, [first, ["Number", old], source, ask, _, _, _],
                             [_, [_, ["ModelNote", _, original, ["Context", previous, _, _], _, _, _],
                               ["helper", _, sent], _]]]] => {
                              if (valid and cursor == checkpoint and link == [ask, first] and source != input and
                                  n == (old + 2) and base == original and store == previous and
                                  not (sent > (through - 4))) { out!(view ++ [sealed]) } else { out!([]) }
                            }
                            _ => out!([])
                          }
                        }
                      }
                    } else { out!([]) }
                  }
                  _ => out!([])
                }
              }
            }""" % (spaced, compact)),
    )


ROUTE_HELPER_GUARDS = (
    live_route_entry("RouteHelper", "routeHelper"),
    ("routeHelper", "readDelivery", """
    new found in {
      readDelivery!(facts, store, job, index, [], height, *found) |
      for (@view <- found) {
        match view {
          [_, [], count, previous, [step, ["ModelNote", _, _, _,
            [_, _, _, _, _, _, note, _], _, noted], ["helper", winner, sent], _], phase] => {
            if (not (sent < noted) and not (sent > height)) {
              new prior in {
                match [phase, job, facts] {
                  [["Started", _], ["Started", _, _], _] => prior!(facts)
                  [["Held", _, _], ["Held", _, _, _], _] => prior!(facts)
                  [["Held", _, _], ["Buffered", _, _], _] => prior!(facts)
                  [["OwnerConfirmed", _, hold, _], _,
                   ["State", turn, counter, ["Past", [row ...tail]], mode]] => {
                    for (@saved <<- @[*confirmations, note, winner]) {
                      match [row == saved, job] {
                        [true, []] => prior!(["State", turn, counter, ["Past", tail], mode])
                        [true, ["Buffered", [ref, _, "query-send"], []]] => {
                          if (ref == hold) { prior!(["State", turn, counter, ["Past", tail], mode]) }
                          else { prior!([]) }
                        }
                        _ => prior!([])
                      }
                    }
                  }
                  _ => prior!([])
                } |
                for (@before <- prior) {
                  if (before == []) { out!([]) }
                  else {
                    new checked in {
                      routeAnswer!(before, store, ["Offered", view.nth(4).nth(1).nth(4)], journal,
                        [count, index.nth(1), index.nth(2).set("Send", []), index.nth(3)], height, *checked) |
                      for (@reply <- checked) {
                        match reply {
                          [grant, [at, position, _, adopted, _], sealed] =>
                            out!([grant, [at, position, [previous, view.nth(4)], adopted, phase], sealed])
                          _ => out!([])
                        }
                      }
                    }
                  }
                }
              }
            } else { out!([]) }
          }
          _ => out!([])
        }
      }
    }"""),
)


ROUTE_STEP_GUARDS = (
    live_route_entry("RouteStep", "routeStep"),
    ("routeStep", "routeHelper", """
    match facts {
      ["State", ["NoTurn"], _, ["Past", rows], ["Model", number]] => {
        new copy, trail in {
          copy!(["State", ["Turn", ["Think"]], ["At", number], ["Past", rows], ["Ready"]]) |
          match [job, journal.nth(2), journal.nth(1)] {
            [[], [[hold, a], [owner, b], [step, c]], _] =>
              trail!([["Held", hold, a], ["Recorded", owner, b], ["Ask", step, c]])
            [["Buffered", saved, []], [], [ref, events, []]] => {
              if (ref == saved) { trail!(events) } else { trail!([]) }
            }
            _ => trail!([])
          } |
          for (@before <- copy; @events <- trail) {
            match events {
              [[kind, writer, first], ["Recorded", decision, confirmed], ["Ask", _, asked]] => {
                new replay, found in {
                  rewrite!("agent", before, ["Step"], *replay) |
                  routeHelper!(before, store, job, journal, index, height, *found) |
                  for (@result <- replay; @view <- found) {
                    match view {
                      [_, [_, _, [_, [_, _, ["helper", _, sent], _]], _,
                       ["OwnerConfirmed", _, hold, owner]], _] => {
                        if (result == ["Ask", facts, ["AskModel", number, rows], []] and
                            ((kind == "Held" and job == [] and writer == hold) or
                             (kind == "Buffered" and job == ["Buffered", [hold, writer, "query-send"], []])) and
                            decision == owner and not (first < sent) and not (confirmed < first) and
                            not (asked < confirmed) and not (asked > height)) {
                          out!(view ++ [[number, job, events]])
                        } else { out!([]) }
                      }
                      _ => out!([])
                    }
                  }
                }
              }
              _ => out!([])
            }
          }
        }
      }
      _ => out!([])
    }"""),
)


ROUTE_REST_GUARDS = (
    live_route_entry("RouteRest", "routeRest"),
    ("routeRest", "routeSealed", """
    match [facts, journal.nth(2), index] {
      [["State", ["Turn", ["Rest"]], ["At", ["Number", n]],
        ["Past", [["Checkpoint", _, _, pause]]], ["Ready"]], [], [count, key, _, debit]] => {
        new found in {
          routeSealed!(facts.nth(3).nth(1), journal.nth(0), index, count, height, *found) |
          for (@view <- found) {
            match view {
              [[_, [["Rested"] ...rows]], [_, _, _, [start, ["Number", answered], _, ask, _, _, _],
               [_, [_, _, ["helper", _, sent], [_, spent]]]]] => {
                if (n == (answered + 2) and key == [ask, start] and debit == spent) {
                  new selected, local in {
                    local!(["Number", (answered + 1)]) |
                    match [job, journal.nth(1), rows.nth(0).nth(2)] {
                      [[], [], _] => selected!([[]])
                      [[], [[old, _, _], [_, _, _, ["Pause", prior, _], _, ["Ask", _, _]], _],
                       ["OwnerConfirmed", _, hold, _]] => {
                        if (old != hold and prior != pause) { selected!([[]]) } else { selected!([]) }
                      }
                      [["Buffered", saved, []], [[ref, input, "query-send"], [["Buffered", writer, a],
                       ["Recorded", decision, b], ["Ask", _, c], ["Pause", sealed, d]], []],
                       ["OwnerConfirmed", _, hold, owner]] => {
                        if (saved == [ref, input, "query-send"] and ref == hold and input == writer and
                            owner == decision and sealed == pause and not (a < sent) and not (b < a) and
                            not (c < b) and not (d < c) and not (d > height)) {
                          selected!([journal.nth(1).nth(1)])
                        } else { selected!([]) }
                      }
                      _ => selected!([])
                    } |
                    for (@trail <- selected; @number <- local) {
                      new first, second in {
                        rewrite!("agent", ["State", ["Turn", ["Think"]], ["At", number], ["Past", rows], ["Ready"]],
                                 ["Step"], *first) |
                        for (@result <- first) {
                          rewrite!("helper", result.nth(1), ["Answer", number, ["Rests"]], *second) |
                          for (@rested <- second) {
                            match trail {
                              [events] => {
                                if (result == ["Ask", ["State", ["NoTurn"], facts.nth(2), ["Past", rows],
                                               ["Model", number]], ["AskModel", number, rows], []] and
                                    rested == ["Pause", ["State", ["Turn", ["Rest"]], facts.nth(2),
                                               ["Past", view.nth(0).nth(1)], ["Ready"]], ["Quiet"], []]) {
                                  out!([view, [number, job, events]])
                                } else { out!([]) }
                              }
                              _ => out!([])
                            }
                          }
                        }
                      }
                    }
                  }
                } else { out!([]) }
              }
              _ => out!([])
            }
          }
        }
      }
      _ => out!([])
    }"""),
)


def pause_history_guard(pause_number):
    """Pin each reply arity independently of the renderer and the head calculation."""
    width = {52: 9, 54: 13, 56: 17, 58: 21, 60: 25, 62: 29, 64: 33, 66: 37, 68: 41}[pause_number]
    return "[seal, _, [_, _, events]" + ", _" * (width - 3) + "]"


def route_winner_guards(*, archive=False, pause_number=None):
    if pause_number is not None:
        name, reader = f"RouteStart{pause_number + 1}", f"routeStart{pause_number + 1}"
        replay = f"routePause{pause_number}"
        history = pause_history_guard(pause_number)
        result = "prior ++ [[saved, view.nth(1), trail]]"
    elif archive:
        name, reader, replay = "RouteReservation", "routeReservation", "routeArchive"
        history = "[seal, _, [_, _, events], _, _]"
        result = "prior ++ [[saved, view.nth(1), trail]]"
    else:
        name, reader, replay = "RouteWinner", "routeWinner", "routeClosed"
        history = "[seal, _, [_, _, events], _]"
        result = "[saved, view.nth(1), trail, prior]"
    pattern = """new live in {
      routeGrant!(facts, store, job, journal, index, height, *live) |
      for (@view <- live) {
        match view {
          [saved, ["Unreported", _, _, _, _, [[_, through, _, _], _, ["AwaitAnswer", number, _]]],
           trail, [[cursor, _], [_, _, _, old, [_, [_, _, _, [_, spent]]]]]] => {
            if (index.nth(2).contains(saved.nth(0))) { out!([]) } else {
              new history in {
                if (trail == []) { history!([[], journal.nth(1)]) }
                else {
                  history!([["Buffered", trail.nth(0), []],
                            [trail.nth(0), trail.nth(1).slice(0, 4), []]])
                } |
                for (@before <- history) {
                  new found in {
                    REPLAY!(["State", ["Turn", ["Rest"]], ["At", number], ["Past", [cursor]], ["Ready"]],
                                 store, before.nth(0), [journal.nth(0), before.nth(1), []],
                                 [index.nth(0), index.nth(1), index.nth(2).set("Route", old), spent],
                                 height, *found) |
                    for (@prior <- found) {
                      match prior {
                        HISTORY => {
                          if (seal != view.nth(3)) { out!([]) } else {
                            if (events == []) { out!(RESULT) }
                            else {
                              if (events.nth(events.length() - 1).nth(2) > (through - 4)) { out!([]) }
                              else { out!(RESULT) }
                            }
                          }
                        }
                        _ => out!([])
                      }
                    }
                  }
                }
              }
            }
          }
          _ => out!([])
        }
      }
    }"""
    pattern = pattern.replace("REPLAY", replay).replace("HISTORY", history).replace("RESULT", result)
    return (live_route_entry(name, reader), (reader, "routeGrant", pattern))


def route_intake_guards(*, archive=False, pause_number=None):
    if pause_number is not None:
        name, reader = f"RouteInput{pause_number + 1}", f"routeInput{pause_number + 1}"
        replay = f"routePause{pause_number}"
        history = pause_history_guard(pause_number)
        result = "prior ++ [[facts, request, evidence, attempt, extra]]"
    elif archive:
        name, reader, replay = "RouteOpening", "routeOpening", "routeArchive"
        history = "[seal, _, [_, _, events], _, _]"
        result = "prior ++ [[facts, request, evidence, attempt, extra]]"
    else:
        name, reader, replay = "RouteIntake", "routeIntake", "routeClosed"
        history = "[seal, _, [_, _, events], _]"
        result = "[prior, [facts, request, evidence, attempt, extra]]"
    pattern = """new live in {
      routeInput!(facts, store, job, journal, index, height, *live) |
      for (@view <- live) {
        match view {
          [_, request, evidence, attempt, [[cursor, _], _] ...extra] => {
            new clock, history in {
              if (journal.nth(2) == []) { clock!([facts.nth(2), height]) }
              else { clock!([journal.nth(2).nth(5), journal.nth(2).nth(2)]) } |
              if (evidence == []) { history!([[], journal.nth(1)]) }
              else {
                history!([["Buffered", evidence.nth(0), []],
                          [evidence.nth(0), evidence.nth(1).slice(0, 4), []]])
              } |
              for (@time <- clock; @before <- history) {
                new found in {
                  REPLAY!(["State", ["Turn", ["Rest"]], time.nth(0), ["Past", [cursor]], ["Ready"]],
                               store, before.nth(0), [journal.nth(0), before.nth(1), []], index, height, *found) |
                  for (@prior <- found) {
                    match prior {
                      HISTORY => {
                        if (seal != view.nth(4)) { out!([]) } else {
                          if (events == []) { out!(RESULT) }
                          else {
                            if (events.nth(events.length() - 1).nth(2) > time.nth(1)) { out!([]) }
                            else { out!(RESULT) }
                          }
                        }
                      }
                      _ => out!([])
                    }
                  }
                }
              }
            }
          }
          _ => out!([])
        }
      }
    }"""
    pattern = pattern.replace("REPLAY", replay).replace("HISTORY", history).replace("RESULT", result)
    return (live_route_entry(name, reader), (reader, "routeInput", pattern))


ROUTE_TRACK_PAUSE_GUARD = (
    ("trackFollowing", '"Pause"', """["Pause", [[_, _, "query-send"], _, ["Ask", send, held, owner, _, _]]] => {
        match after {
          ["State", ["Turn", ["Rest"]], ["At", ["Number", nextNumber]],
           ["Past", [["Rested"], ["Did", "send.0", ["OwnerConfirmed",
             ["Accepted", "RUN_ID", ["send.0", "fixture", _, _, ["Number", n], _, _, _], sent],
             hold, decision]] ...tail]], ["Ready"]] => {
            if (send == sent and held == hold and owner == decision and nextNumber == (n + 2)) {
              out!([prior.nth(0), prior.nth(1), prior.nth(2) ++ [["Pause", writer, height]]])
            } else { out!(prior) }
          }
          _ => out!(prior)
        }
      }"""),
)


def route_closed_guards(*, archive=False, pause52=False, pause54=False, pause56=False, pause58=False,
                        pause60=False, pause62=False, pause64=False, pause66=False, pause68=False):
    bound = "index.nth(0) > 1"
    grant = 'grant, ["Unreported", _, _, _, _, attempt], trail'
    if pause68:
        name, contract, replay = "RoutePause68", "routePause68", "routeStart67"
        bound = 'index.nth(0) == 31 and facts.nth(2) == ["At", ["Number", 69]]'
        result = ("[seal, repeated, local, _, older, first, rest, _, early, middle, past, _, "
                  "initial, previous60, journal60, _, first58, previous58, journal58, _, "
                  "first56, previous56, journal56, _, "
                  "first54, previous54, journal54, _, first52, previous52, journal52, _, "
                  f"first50, previous50, journal50, _, [first48, oldest, journal48, _], [{grant}]]")
        intact = "[latest, prior, [number, [], kept], trail] ++ result.slice(0, 37)"
        displaced = ('[latest, prior, [number, job, kept], ["Unknown"], '
                     'seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'early, middle, [past.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'initial, previous60, [journal60.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'first58, previous58, [journal58.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'first56, previous56, [journal56.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'first54, previous54, [journal54.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'first52, previous52, [journal52.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'first50, previous50, [journal50.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[first48, oldest, [journal48.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]]]')
    elif pause66:
        name, contract, replay = "RoutePause66", "routePause66", "routeStart65"
        bound = 'index.nth(0) == 30 and facts.nth(2) == ["At", ["Number", 67]]'
        result = ("[seal, repeated, local, _, older, first, rest, _, early, middle, past, _, "
                  "initial, previous58, journal58, _, first56, previous56, journal56, _, "
                  "first54, previous54, journal54, _, first52, previous52, journal52, _, "
                  f"first50, previous50, journal50, _, [first48, oldest, journal48, _], [{grant}]]")
        intact = "[latest, prior, [number, [], kept], trail] ++ result.slice(0, 33)"
        displaced = ('[latest, prior, [number, job, kept], ["Unknown"], '
                     'seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'early, middle, [past.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'initial, previous58, [journal58.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'first56, previous56, [journal56.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'first54, previous54, [journal54.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'first52, previous52, [journal52.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'first50, previous50, [journal50.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[first48, oldest, [journal48.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]]]')
    elif pause64:
        name, contract, replay = "RoutePause64", "routePause64", "routeStart63"
        bound = 'index.nth(0) == 29 and facts.nth(2) == ["At", ["Number", 65]]'
        result = ("[seal, repeated, local, _, older, first, rest, _, early, middle, past, _, "
                  "initial, previous56, journal56, _, first54, previous54, journal54, _, "
                  "first52, previous52, journal52, _, first50, previous50, journal50, _, "
                  f"[first48, oldest, journal48, _], [{grant}]]")
        intact = "[latest, prior, [number, [], kept], trail] ++ result.slice(0, 29)"
        displaced = ('[latest, prior, [number, job, kept], ["Unknown"], '
                     'seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'early, middle, [past.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'initial, previous56, [journal56.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'first54, previous54, [journal54.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'first52, previous52, [journal52.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'first50, previous50, [journal50.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[first48, oldest, [journal48.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]]]')
    elif pause62:
        name, contract, replay = "RoutePause62", "routePause62", "routeStart61"
        bound = 'index.nth(0) == 28 and facts.nth(2) == ["At", ["Number", 63]]'
        result = ("[seal, repeated, local, _, older, first, rest, _, early, middle, past, _, "
                  "initial, previous54, journal54, _, first52, previous52, journal52, _, "
                  f"first50, previous50, journal50, _, [first48, oldest, journal48, _], [{grant}]]")
        intact = "[latest, prior, [number, [], kept], trail] ++ result.slice(0, 25)"
        displaced = ('[latest, prior, [number, job, kept], ["Unknown"], '
                     'seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'early, middle, [past.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'initial, previous54, [journal54.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'first52, previous52, [journal52.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'first50, previous50, [journal50.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[first48, oldest, [journal48.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]]]')
    elif pause60:
        name, contract, replay = "RoutePause60", "routePause60", "routeStart59"
        bound = 'index.nth(0) == 27 and facts.nth(2) == ["At", ["Number", 61]]'
        result = ("[seal, repeated, local, _, older, first, rest, _, early, middle, past, _, "
                  "initial, previous52, journal52, _, first50, previous50, journal50, _, "
                  f"[first48, oldest, journal48, _], [{grant}]]")
        intact = "[latest, prior, [number, [], kept], trail] ++ result.slice(0, 21)"
        displaced = ('[latest, prior, [number, job, kept], ["Unknown"], '
                     'seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'early, middle, [past.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'initial, previous52, [journal52.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'first50, previous50, [journal50.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[first48, oldest, [journal48.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]]]')
    elif pause58:
        name, contract, replay = "RoutePause58", "routePause58", "routeStart57"
        bound = 'index.nth(0) == 26 and facts.nth(2) == ["At", ["Number", 59]]'
        result = ("[seal, repeated, local, _, older, first, rest, _, early, middle, past, _, "
                  f"initial, previous50, journal50, _, [first48, oldest, journal48, _], [{grant}]]")
        intact = "[latest, prior, [number, [], kept], trail] ++ result.slice(0, 17)"
        displaced = ('[latest, prior, [number, job, kept], ["Unknown"], '
                     'seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'early, middle, [past.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'initial, previous50, [journal50.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[first48, oldest, [journal48.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]]]')
    elif pause56:
        name, contract, replay = "RoutePause56", "routePause56", "routeStart55"
        bound = 'index.nth(0) == 25 and facts.nth(2) == ["At", ["Number", 57]]'
        result = ("[seal, repeated, local, _, older, first, rest, _, early, middle, past, _, "
                  f"[initial, oldest, journal48, _], [{grant}]]")
        intact = "[latest, prior, [number, [], kept], trail] ++ result.slice(0, 13)"
        displaced = ('[latest, prior, [number, job, kept], ["Unknown"], '
                     'seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'early, middle, [past.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[initial, oldest, [journal48.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]]]')
    elif pause54:
        name, contract, replay = "RoutePause54", "routePause54", "routeStart53"
        bound = 'index.nth(0) == 24 and facts.nth(2) == ["At", ["Number", 55]]'
        result = ("[seal, repeated, local, _, older, first, rest, _, "
                  f"[early, oldest, journal48, _], [{grant}]]")
        intact = "[latest, prior, [number, [], kept], trail] ++ result.slice(0, 9)"
        displaced = ('[latest, prior, [number, job, kept], ["Unknown"], '
                     'seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[early, oldest, [journal48.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]]]')
    elif pause52:
        name, contract, replay = "RoutePause52", "routePause52", "routeReservation"
        bound = 'index.nth(0) == 23 and facts.nth(2) == ["At", ["Number", 53]]'
        result = f"[seal, repeated, local, _, [older, first, rest, _], [{grant}]]"
        intact = "[latest, prior, [number, [], kept], trail] ++ result.slice(0, 5)"
        displaced = ('[latest, prior, [number, job, kept], ["Unknown"], '
                     'seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]]]')
    elif archive:
        name, contract, replay = "RouteArchive", "routeArchive", "routeWinner"
        history = "[seal, older, rest, _]"
        intact = "[latest, prior, [number, [], kept], trail, result.nth(3)]"
        displaced = ('[latest, prior, [number, job, kept], ["Unknown"], '
                     '[seal, older, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]]]')
    else:
        name, contract, replay = "RouteClosed", "routeClosed", "routeGrant"
        history = "seal"
        intact = "[latest, prior, [number, [], kept], trail]"
        displaced = '[latest, prior, [number, job, kept], ["Unknown"]]'
    if not (pause52 or pause54 or pause56 or pause58 or pause60 or pause62 or pause64 or pause66 or pause68):
        result = f"[{grant}, {history}]"
    pattern = """if (facts.nth(1) == ["Turn", ["Rest"]] and BOUND) {
      new changed in {
        routeChange!(facts, store, job, journal, index, height, *changed) |
        for (@view <- changed) {
          match view {
            ["Rest", [latest, [number, _, events]], prior] => {
              match [latest, prior] {
                [[[["Checkpoint", _, _, pause], [_, [_, _, [_, _, hold, owner]] ...tail]],
                  [_, count, _, saved, [link, [_, ["ModelNote", [priority, through, claim, recipe], base,
                   ["Context", original, question, rows], offer, _, _], ["helper", sender, sent], [_, debit]]]]],
                 [page, [_, position, head, old, slot]]] => {
                  new selected in {
                    match [job, journal.nth(1)] {
                      [[], []] => selected!([[], []])
                      [[], [[_, source, "query-send"], path,
                       ["Ask", send, held, decision, step, at, ["Pause", writer, when]]]] => {
                        if (source == saved.nth(2)) {
                          if (send == sender and held == hold and decision == owner and writer == pause and
                              not (at < sent) and not (when < at) and not (when > height)) {
                            selected!([[journal.nth(1).nth(0), path, []], [["Ask", step, at], ["Pause", writer, when]]])
                          } else { selected!([]) }
                        } else {
                          if (send != sender and held != hold and decision != owner and writer != pause and
                              not (when > sent)) { selected!([journal.nth(1), []]) } else { selected!([]) }
                        }
                      }
                      [["Buffered", [_, input, _], []], _] => {
                        if (input != saved.nth(2) and input != hold) { selected!([[], events]) } else { selected!([]) }
                      }
                      _ => selected!([])
                    } |
                    for (@choice <- selected) {
                      match choice {
                        [prefix, kept] => {
                          if (head == count and position == (count - 1) and not (index.nth(2).contains(saved.nth(0)))) {
                            new replay in {
                              REPLAY!(["State", ["NoTurn"], ["At", number], ["Past", rows], ["Model", offer.nth(4)]],
                                          original, ["ModelJob", question, priority, through, claim, recipe],
                                          [journal.nth(0), prefix, []],
                                          [position, link, index.nth(2).set("Send", slot.nth(1).nth(2)), debit],
                                          height, *replay) |
                              for (@result <- replay) {
                                match result {
                                  PATTERN => {
                                    if (grant == saved and seal == [page, [height, position, position, old, slot]] and
                                        attempt == [[priority, through, claim, recipe], base,
                                          ["AwaitAnswer", offer.nth(4), ["Context", original, question, rows]]]) {
                                      if (job == []) { out!(INTACT) }
                                      else { out!(DISPLACED) }
                                    } else { out!([]) }
                                  }
                                  _ => out!([])
                                }
                              }
                            }
                          } else { out!([]) }
                        }
                        _ => out!([])
                      }
                    }
                  }
                }
                _ => out!([])
              }
            }
            _ => out!([])
          }
        }
      }
    } else { out!([]) }"""
    return (live_route_entry(name, contract),
            (contract, "routeChange", pattern.replace("REPLAY", replay).replace("PATTERN", result)
             .replace("BOUND", bound)
             .replace("INTACT", intact).replace("DISPLACED", displaced)))


ROUTE_TRACK_FOLLOWING_GUARD = (
    ("trackFollowing", "if", """
        match after {
          ["State", ["NoTurn"], _, ["Past",
           [["Did", "send.0", ["OwnerConfirmed", ["Accepted", "RUN_ID",
              ["send.0", "fixture", event, step, ["Number", n], _, _, _], send], hold, decision]] ...tail]],
           ["Model", ["Number", nextNumber]]] => {
            if (event == input and step == ask and nextNumber == (n + 1)) {
              out!([prior.nth(0), prior.nth(1), ["Ask", send, hold, decision, writer, height]])
            } else { out!(prior) }
          }
          _ => out!(prior)
        }
      }"""),
)


def route_following_guards(*, local=False, archive=False, pause52=False, pause54=False, pause56=False,
                           pause58=False, pause60=False, pause62=False, pause64=False, pause66=False, pause68=False):
    journal = '[input, _, [first, ["Recorded", owner, confirmed]]]'
    bound = "not (when > height)"
    if pause68:
        bound += ' and number == ["Number", 70] and index.nth(0) == 32'
        name, contract, replay = "RouteAsk70", "routeAsk70", "routeSend69"
        prefix = ("latest, repeated, local, evidence, older, earlier, rest, source, "
                  "early, middle, past, original, latest62, previous62, journal62, input62, "
                  "latest60, previous60, journal60, input60, latest58, previous58, journal58, input58, "
                  "latest56, previous56, journal56, input56, latest54, previous54, journal54, input54, "
                  "latest52, previous52, journal52, input52, initial, previous50, journal50, input50, "
                  "prior, grant, head")
        delivery = prefix + ", " + journal
    elif pause66:
        bound += ' and number == ["Number", 68] and index.nth(0) == 31'
        name, contract, replay = "RouteAsk68", "routeAsk68", "routeSend67"
        prefix = ("latest, repeated, local, evidence, older, earlier, rest, source, "
                  "early, middle, past, original, latest60, previous60, journal60, input60, "
                  "latest58, previous58, journal58, input58, latest56, previous56, journal56, input56, "
                  "latest54, previous54, journal54, input54, latest52, previous52, journal52, input52, "
                  "initial, previous50, journal50, input50, prior, grant, head")
        delivery = prefix + ", " + journal
    elif pause64:
        bound += ' and number == ["Number", 66] and index.nth(0) == 30'
        name, contract, replay = "RouteAsk66", "routeAsk66", "routeSend65"
        prefix = ("latest, repeated, local, evidence, older, earlier, rest, source, "
                  "early, middle, past, original, latest58, previous58, journal58, input58, "
                  "latest56, previous56, journal56, input56, latest54, previous54, journal54, input54, "
                  "latest52, previous52, journal52, input52, initial, previous50, journal50, input50, "
                  "prior, grant, head")
        delivery = prefix + ", " + journal
    elif pause62:
        bound += ' and number == ["Number", 64] and index.nth(0) == 29'
        name, contract, replay = "RouteAsk64", "routeAsk64", "routeSend63"
        prefix = ("latest, repeated, local, evidence, older, earlier, rest, source, "
                  "early, middle, past, original, latest56, previous56, journal56, input56, "
                  "latest54, previous54, journal54, input54, latest52, previous52, journal52, input52, "
                  "initial, previous50, journal50, input50, prior, grant, head")
        delivery = prefix + ", " + journal
    elif pause60:
        bound += ' and number == ["Number", 62] and index.nth(0) == 28'
        name, contract, replay = "RouteAsk62", "routeAsk62", "routeSend61"
        prefix = ("latest, repeated, local, evidence, older, earlier, rest, source, "
                  "early, middle, past, original, latest54, previous54, journal54, input54, "
                  "latest52, previous52, journal52, input52, initial, previous50, journal50, input50, "
                  "prior, grant, head")
        delivery = prefix + ", " + journal
    elif pause58:
        bound += ' and number == ["Number", 60] and index.nth(0) == 27'
        name, contract, replay = "RouteAsk60", "routeAsk60", "routeSend59"
        prefix = ("latest, repeated, local, evidence, older, earlier, rest, source, "
                  "early, middle, past, original, latest52, previous52, journal52, input52, "
                  "initial, previous50, journal50, input50, prior, grant, head")
        delivery = prefix + ", " + journal
    elif pause56:
        bound += ' and number == ["Number", 58] and index.nth(0) == 26'
        name, contract, replay = "RouteAsk58", "routeAsk58", "routeSend57"
        prefix = ("latest, repeated, local, evidence, older, earlier, rest, source, "
                  "early, middle, past, original, initial, previous50, journal50, input50, prior, grant, head")
        delivery = prefix + ", " + journal
    elif pause54:
        bound += ' and number == ["Number", 56] and index.nth(0) == 25'
        name, contract, replay = "RouteAsk56", "routeAsk56", "routeSend55"
        prefix = ("latest, repeated, local, evidence, older, earlier, rest, source, "
                  "early, middle, past, original, prior, grant, head")
        delivery = prefix + ", " + journal
    elif pause52:
        bound += ' and number == ["Number", 54] and index.nth(0) == 24'
        name, contract, replay = "RouteAsk54", "routeAsk54", "routeSend53"
        prefix = "latest, repeated, local, evidence, older, earlier, rest, source, prior, grant, head"
        delivery = prefix + ", " + journal
    elif archive:
        bound += ' and number == ["Number", 52] and index.nth(0) == 23'
        name, contract, replay = "RouteAsk52", "routeAsk52", "routeSend"
        prefix = "latest, repeated, local, evidence, prior, grant, head"
        delivery = prefix + ", " + journal
    else:
        name, contract, replay = (("RouteLocal", "routeLocal", "routeTransit") if local else
                                  ("RouteFollowing", "routeFollowing", "routeReceipt"))
        prefix = "grant, head, seal"
        delivery = "grant, head, " + journal + ", seal" if local else prefix + ", " + journal
    pattern = """match facts {
      ["State", ["NoTurn"], _, ["Past", rows], ["Model", number]] => {
        new selected in {
          match [job, journal.nth(2), journal.nth(1)] {
            [[], [a, b, [step, at]], [ref, path, ["Ask", _, _, _, _, _]]] =>
              selected!([step, at, [ref, path, []], [a, b]])
            [[], [a, b, [step, at]], prior] => selected!([step, at, prior, [a, b]])
            [["Buffered", _, []], [], [ref, [a, b, ["Ask", step, at]], []]] =>
              selected!([step, at, [ref, [a, b], []], []])
            _ => selected!([])
          } |
          for (@choice <- selected) {
            match choice {
              [writer, when, trail, marker] => {
                new copy in {
                  copy!(["State", ["Turn", ["Think"]], ["At", number], ["Past", rows], ["Ready"]]) |
                  for (@before <- copy) {
                    new replay, progress in {
                      rewrite!("agent", before, ["Step"], *replay) |
                      trackFollowing!(trail, "Ask", writer, when, [], facts, *progress) |
                      for (@result <- replay; @updated <- progress) {
                        if (result == ["Ask", facts, ["AskModel", number, rows], []] and
                            updated == journal.nth(1) and BOUND) {
                          new checked in {
                            REPLAY!(before, store, job, [journal.nth(0), trail, marker], index, height, *checked) |
                            for (@view <- checked) {
                              match view {
                                [DELIVERY] => {
                                  if (not (when < confirmed)) {
                                    out!([PREFIX, [number, job,
                                          [first, ["Recorded", owner, confirmed], ["Ask", writer, when]]], input])
                                  } else { out!([]) }
                                }
                                _ => out!([])
                              }
                            }
                          }
                        } else { out!([]) }
                      }
                    }
                  }
                }
              }
              _ => out!([])
            }
          }
        }
      }
      _ => out!([])
    }"""
    guarded = pattern.replace("REPLAY", replay).replace("DELIVERY", delivery)
    return (live_route_entry(name, contract),
            (contract, replay, guarded.replace("PREFIX", prefix).replace("BOUND", bound)))


def route_receipt_guards(*, transit=False, archive=False, pause52=False, pause54=False, pause56=False,
                         pause58=False, pause60=False, pause62=False, pause64=False, pause66=False,
                         pause68=False):
    bound = "> 1"
    if pause68 or pause66 or pause64 or pause62:
        if pause68:
            number, bound, width = 69, "== 32", 41
        elif pause66:
            number, bound, width = 67, "== 31", 37
        elif pause64:
            number, bound, width = 65, "== 30", 33
        else:
            number, bound, width = 63, "== 29", 29
        name, contract, replay = f"RouteSend{number}", f"routeSend{number}", f"routeStart{number}"
        extra = lost = ""
        for n in range(number - 7, 56, -2):
            extra += f"latest{n}, previous{n}, journal{n}, _, "
            lost += f'latest{n}, previous{n}, [journal{n}.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
        pattern = ('[seal, repeated, local, _, older, first, rest, _, early, middle, past, _, '
                   f'{extra}latest56, previous56, journal56, _, '
                   'latest54, previous54, journal54, _, '
                   'latest52, previous52, journal52, _, initial, previous50, journal50, _, '
                   '[earliest, oldest, prior, _], [grant, ["Unreported", _, _, _, _, attempt], trail]]')
        intact = f"result.slice(0, {width}) ++ [saved, view.nth(1), [trail, [], proof.nth(2)]]"
        displaced = ('[seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'early, middle, [past.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     f'{lost}latest56, previous56, [journal56.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'latest54, previous54, [journal54.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'latest52, previous52, [journal52.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'initial, previous50, [journal50.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[earliest, oldest, [prior.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]], '
                     'saved, view.nth(1), [["Unknown"], queued, proof.nth(2)]]')
    elif pause60:
        bound = "== 28"
        name, contract, replay = "RouteSend61", "routeSend61", "routeStart61"
        pattern = ('[seal, repeated, local, _, older, first, rest, _, early, middle, past, _, '
                   'latest54, previous54, journal54, _, '
                   'latest52, previous52, journal52, _, initial, previous50, journal50, _, '
                   '[earliest, oldest, prior, _], [grant, ["Unreported", _, _, _, _, attempt], trail]]')
        intact = "result.slice(0, 25) ++ [saved, view.nth(1), [trail, [], proof.nth(2)]]"
        displaced = ('[seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'early, middle, [past.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'latest54, previous54, [journal54.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'latest52, previous52, [journal52.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'initial, previous50, [journal50.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[earliest, oldest, [prior.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]], '
                     'saved, view.nth(1), [["Unknown"], queued, proof.nth(2)]]')
    elif pause58:
        bound = "== 27"
        name, contract, replay = "RouteSend59", "routeSend59", "routeStart59"
        pattern = ('[seal, repeated, local, _, older, first, rest, _, early, middle, past, _, '
                   'latest52, previous52, journal52, _, initial, previous50, journal50, _, '
                   '[earliest, oldest, prior, _], [grant, ["Unreported", _, _, _, _, attempt], trail]]')
        intact = "result.slice(0, 21) ++ [saved, view.nth(1), [trail, [], proof.nth(2)]]"
        displaced = ('[seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'early, middle, [past.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'latest52, previous52, [journal52.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'initial, previous50, [journal50.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[earliest, oldest, [prior.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]], '
                     'saved, view.nth(1), [["Unknown"], queued, proof.nth(2)]]')
    elif pause56:
        bound = "== 26"
        name, contract, replay = "RouteSend57", "routeSend57", "routeStart57"
        pattern = ('[seal, repeated, local, _, older, first, rest, _, early, middle, past, _, '
                   'initial, previous50, journal50, _, [earliest, oldest, prior, _], '
                   '[grant, ["Unreported", _, _, _, _, attempt], trail]]')
        intact = "result.slice(0, 17) ++ [saved, view.nth(1), [trail, [], proof.nth(2)]]"
        displaced = ('[seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'early, middle, [past.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'initial, previous50, [journal50.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[earliest, oldest, [prior.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]], '
                     'saved, view.nth(1), [["Unknown"], queued, proof.nth(2)]]')
    elif pause54:
        bound = "== 25"
        name, contract, replay = "RouteSend55", "routeSend55", "routeStart55"
        pattern = ('[seal, repeated, local, _, older, first, rest, _, early, middle, past, _, '
                   '[initial, oldest, prior, _], [grant, ["Unreported", _, _, _, _, attempt], trail]]')
        intact = "result.slice(0, 13) ++ [saved, view.nth(1), [trail, [], proof.nth(2)]]"
        displaced = ('[seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'early, middle, [past.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[initial, oldest, [prior.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]], '
                     'saved, view.nth(1), [["Unknown"], queued, proof.nth(2)]]')
    elif pause52:
        bound = "== 24"
        name, contract, replay = "RouteSend53", "routeSend53", "routeStart53"
        pattern = ('[seal, repeated, local, _, older, first, rest, _, [early, oldest, prior, _], '
                   '[grant, ["Unreported", _, _, _, _, attempt], trail]]')
        intact = "result.slice(0, 9) ++ [saved, view.nth(1), [trail, [], proof.nth(2)]]"
        displaced = ('[seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     'older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[early, oldest, [prior.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]], '
                     'saved, view.nth(1), [["Unknown"], queued, proof.nth(2)]]')
    elif archive:
        name, contract, replay = "RouteSend", "routeSend", "routeReservation"
        pattern = ('[seal, repeated, local, _, [older, first, rest, _], '
                   '[grant, ["Unreported", _, _, _, _, attempt], trail]]')
        intact = "result.slice(0, 5) ++ [saved, view.nth(1), [trail, [], proof.nth(2)]]"
        displaced = ('[seal, repeated, [local.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"], '
                     '[older, first, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]], '
                     'saved, view.nth(1), [["Unknown"], queued, proof.nth(2)]]')
    elif transit:
        name, contract, replay = "RouteTransit", "routeTransit", "routeWinner"
        pattern = '[grant, ["Unreported", _, _, _, _, attempt], trail, [seal, older, rest, _]]'
        intact = "[saved, view.nth(1), [trail, [], proof.nth(2)], result.nth(3)]"
        displaced = ('[saved, view.nth(1), [["Unknown"], queued, proof.nth(2)], '
                     '[seal, older, [rest.nth(0), ["Unknown"], ["Unknown"]], ["Unknown"]]]')
    else:
        name, contract, replay = "RouteReceipt", "routeReceipt", "routeGrant"
        pattern = '[grant, ["Unreported", _, _, _, _, attempt], trail, seal]'
        intact = "view ++ [[trail, [], proof.nth(2)]]"
        displaced = 'view ++ [[["Unknown"], queued, proof.nth(2)]]'
    return (
        live_route_entry(name, contract),
        (contract, "routeHelper", """if (index.nth(0) %s) {
      new live in {
        routeHelper!(facts, store, job, journal, index, height, *live) |
        for (@view <- live) {
          match view {
            [saved, [_, count, [previous, [_, ["ModelNote", [priority, through, claim, recipe], base,
             ["Context", original, question, rows], offer, _, _], ["helper", sender, sent], [_, debit]]], _, phase],
             [page, [_, position, head, old, slot]]] => {
              new evidence in {
                match [job, journal.nth(2), journal.nth(1)] {
                  [["Held", _, _, _], [[hold, a]], trail] =>
                    evidence!([trail, [], [["Held", hold, a]]])
                  [[], [[hold, a], [owner, b]], trail] =>
                    evidence!([trail, [], [["Held", hold, a], ["Recorded", owner, b]]])
                  [["Buffered", queued, _], [], [ref, events, []]] => {
                    if (ref == queued) { evidence!([[], queued, events]) } else { evidence!([]) }
                  }
                  _ => evidence!([])
                } |
                for (@proof <- evidence) {
                  new checked in {
                    match [phase, proof] {
                      [["Held", winner, hold], [_, queued, [first]]] => {
                        if (winner == sender) { checked!([hold, queued, first, height]) } else { checked!([]) }
                      }
                      [["OwnerConfirmed", winner, hold, owner], [_, queued, [first, ["Recorded", writer, at]]]] => {
                        if (winner == sender and writer == owner and not (at > height)) {
                          checked!([hold, queued, first, at])
                        } else { checked!([]) }
                      }
                      _ => checked!([])
                    } |
                    for (@check <- checked) {
                      match [check, offer.nth(4)] {
                        [[hold, queued, [kind, writer, at], limit], ["Number", n]] => {
                          if (((kind == "Held" and queued == [] and writer == hold) or
                               (kind == "Buffered" and queued == [hold, writer, "query-send"] and
                                writer != hold and writer != saved.nth(2))) and
                              not (at < sent) and not (at > limit) and count == index.nth(0) and
                              head == count and position == (count - 1) and debit == index.nth(3) and
                              index.nth(1) == debit.nth(3) and not (index.nth(2).contains(saved.nth(0)))) {
                            new replay in {
                              %s!(["State", ["NoTurn"], ["At", ["Number", (n + 1)]], ["Past", rows],
                                           ["Model", ["Number", n]]], store,
                                          ["ModelJob", question, priority, through, claim, recipe],
                                          [journal.nth(0), proof.nth(0), []],
                                          [position, previous, index.nth(2).set("Send", slot.nth(1).nth(2)), debit],
                                          height, *replay) |
                              for (@result <- replay) {
                                match result {
                                  %s => {
                                    if (grant == saved and seal == [page, [height, position, position, old, slot]] and
                                        attempt == [[priority, through, claim, recipe], base,
                                          ["AwaitAnswer", offer.nth(4), ["Context", original, question, rows]]]) {
                                      if (queued == []) { out!(%s) }
                                      else { out!(%s) }
                                    } else { out!([]) }
                                  }
                                  _ => out!([])
                                }
                              }
                            }
                          } else { out!([]) }
                        }
                        _ => out!([])
                      }
                    }
                  }
                }
              }
            }
            _ => out!([])
          }
        }
      }
    } else { out!([]) }""" % (bound, replay, pattern, intact, displaced)),
    )


def route_result_guards(*, snapshot=False, archive=False, number=None):
    from .model_body import reports
    spaced, compact = (json.dumps(row).replace('"START_ID"', "start") for row in reports("START_ID"))
    bound = "> 1"
    if number is not None:
        # Independent of the renderer, each consecutive seal adds four fields.
        head = {53: 24, 55: 25, 57: 26, 59: 27, 61: 28, 63: 29, 65: 30, 67: 31, 69: 32}[number]
        bound = f"== {head}"
        prefix = 1 + 4 * (head - 22)
        name, contract, replay = f"RouteResult{number}", f"routeResult{number}", f"routeStart{number}"
        pattern = ('[seal, ' + '_, ' * (prefix - 1) + '[grant, ["Unreported", _, _, _, _, attempt], trail]]')
        receipt = f"result.slice(0, {prefix}) ++ [view.nth(0), saved, view.nth(1).nth(1), trail]"
    elif archive:
        name, contract, replay = "RouteObservation", "routeObservation", "routeReservation"
        pattern = '[seal, _, _, _, _, [grant, ["Unreported", _, _, _, _, attempt], trail]]'
        receipt = "result.slice(0, 5) ++ [view.nth(0), saved, view.nth(1).nth(1), trail]"
    elif snapshot:
        name, contract, replay = "RouteSnapshot", "routeSnapshot", "routeWinner"
        pattern = '[grant, ["Unreported", _, _, _, _, attempt], trail, [seal, _, _, _]]'
        receipt = "[view.nth(0), saved, view.nth(1).nth(1), trail, result.nth(3)]"
    else:
        name, contract, replay = "RouteResult", "routeResult", "routeGrant"
        pattern = '[grant, ["Unreported", _, _, _, _, attempt], trail, seal]'
        receipt = "view ++ [trail]"
    return (
        live_route_entry(name, contract),
        (contract, "routeChange", """if (index.nth(0) %s and journal.nth(2) == []) {
      new live in {
        match [job, index.nth(2).get("Send")] {
          [["Reported" ...tail], []] => routeChange!(facts, store, job, journal, index, height, *live)
          [["Offered", _], []] => routeChange!(facts, store, job, journal, index, height, *live)
          [["Started", _, _], ["helper", _, _]] => routeChange!(facts, store, job, journal, index, height, *live)
          _ => live!([])
        } |
        for (@view <- live) {
          new selected in {
            match view {
              ["Held", [[start, _, _, _, _, _, _], ["Held", _, lost, ["Recorded", _, _, link,
                [_, ["ModelReport", frozen, _, _], [], [_, spent]]], late], _]] => {
                match late {
                  [] => selected!([link, spent, frozen])
                  [_, at, body] => {
                    if (not (at < lost) and not (at > height) and (body == %s or body == %s)) {
                      selected!([link, spent, frozen])
                    } else { selected!([]) }
                  }
                  _ => selected!([])
                }
              }
              [phase, [_, [_, _, [link, [_, ["ModelNote", fields, base, context, offer, _, _],
               _, [_, spent]]], _, [kind, _]], _]] => {
                if ((phase == "Offered" and kind == "Offered") or (phase == "Helper" and kind == "Started")) {
                  selected!([link, spent, [fields, base, ["AwaitAnswer", offer.nth(4), context]]])
                } else { selected!([]) }
              }
              _ => selected!([])
            } |
            for (@choice <- selected) {
              match [choice, view] {
                [[previous, debit, [[priority, through, claim, recipe], _,
                  ["AwaitAnswer", ["Number", n], ["Context", _, question, rows]]]],
                 [_, [saved, _, [page, [_, position, count, old, slot]]]]] => {
                  if (count == index.nth(0) and position == (count - 1) and debit == index.nth(3) and
                      index.nth(1) == debit.nth(3) and not (index.nth(2).contains(saved.nth(0))) and
                      (view.nth(0) != "Held" or facts == ["State", ["NoTurn"], ["At", ["Number", (n + 1)]],
                       ["Past", rows], ["Model", ["Number", n]]])) {
                    new replay in {
                      %s!(["State", ["NoTurn"], ["At", ["Number", (n + 1)]], ["Past", rows],
                                   ["Model", ["Number", n]]], store,
                                  ["ModelJob", question, priority, through, claim, recipe], journal,
                                  [position, previous, index.nth(2).set("Send", slot.nth(1).nth(2)), debit],
                                  height, *replay) |
                      for (@result <- replay) {
                        match result {
                          %s => {
                            if (grant == saved and attempt == choice.nth(2) and
                                seal == [page, [height, position, position, old, slot]]) {
                              out!(%s)
                            } else { out!([]) }
                          }
                          _ => out!([])
                        }
                      }
                    }
                  } else { out!([]) }
                }
                _ => out!([])
              }
            }
          }
        }
      }
    } else { out!([]) }""" % (
            bound, spaced, compact, replay, pattern, receipt)),
    )


ROUTE_GRANT_GUARDS = (
    live_route_entry("RouteGrant", "routeGrant"),
    ("routeGrant", "readClaim", """match [job, facts.nth(4), journal.nth(2), index.nth(2).get("Route")] {
      [["ModelJob", ["Question", input, step], "clientA", through, [client, start, at], recipe],
       ["Model", number], [], [_, _, _, _, [_, _, route], _, _]] => {
        if (((client == "clientA" and route == "East1") or
             (client == "clientB" and route == "West1" and at > through)) and
            not (through < 4) and not (at < (through - 4)) and not (at > height) and
            index.nth(2).get("Route") == [start, number, input, step, [store.nth(1), recipe, route], client, at] and
            index.nth(3) == [input, 1, 2, [step, start], []]) {
          new live, prior in {
            readClaim!(facts, store, job, journal.nth(0), index, step, height, *live) |
            lookupNote!(index, [], *prior) |
            for (@claim <- live; @slot <- prior) {
              match [claim, slot] {
                [["Unreported", _, _, _, _, [_, base, wait]], [_, [_, _, _, [_, spent]]]] => {
                  new replay in {
                    routeInput!(facts, store, ["ModelJob", job.nth(1), "clientA", through, [], recipe],
                                [journal.nth(0), journal.nth(1),
                                 ["ModelAsk", step, (through - 4), ["Request", input], store.nth(1),
                                  ["At", number]]],
                                [index.nth(0), index.nth(1), index.nth(2), spent], height, *replay) |
                    for (@view <- replay) {
                      match view {
                        [_, _, trail, [fields, origin, question], seal] => {
                          if (fields == ["clientA", through, [], recipe] and origin == base and question == wait) {
                            out!([index.nth(2).get("Route"), claim, trail, seal])
                          } else { out!([]) }
                        }
                        _ => out!([])
                      }
                    }
                  }
                }
                _ => out!([])
              }
            }
          }
        } else { out!([]) }
      }
      _ => out!([])
    }"""),
)


ROUTE_INPUT_GUARDS = (
    live_route_entry("RouteInput", "routeInput"),
    ("routeInput", "beforeAsk", """
    new selected in {
      match [facts, job, journal.nth(2)] {
        [_, ["Request", source], []] => selected!([facts, source, journal.nth(1), [], height])
        [["State", ["NoTurn"], _, past, ["Model", number]],
         ["ModelJob", ["Question", source, step], "clientA", _, [], _],
         ["ModelAsk", writer, at, ["Request", event], repair, counter]] => {
          if (writer == step and source == event and source != step and repair == store.nth(1) and
              counter == ["At", number] and not (at < 0) and not (at > height)) {
            new copy, prior, current in {
              copy!(["State", ["Turn", ["Think"]], counter, past, ["Ready"]]) |
              beforeAsk!(journal.nth(1), source, step, at, *prior) |
              queryAttempt!(facts, store, job, journal.nth(0), *current) |
              for (@before <- copy) {
                new replay in {
                  modelStep!("agent", ["Step"], step, before, store, ["Request", source], at, *replay) |
                  for (@previous <- prior; @attempt <- current;
                       @kind, @after, @chosen, @waiting, @effect, @details <- replay) {
                    match [previous, attempt] {
                      [[trail], [_, _, _]] => {
                        if (kind == "Ask" and after == facts and chosen == store and waiting == job and
                            effect == ["Quiet"] and details == []) {
                          selected!([before, source, trail, attempt, at])
                        } else { selected!([]) }
                      }
                      _ => selected!([])
                    }
                  }
                }
              }
            }
          } else { selected!([]) }
        }
        _ => selected!([])
      } |
      for (@choice <- selected) {
        match choice {
          [["State", ["Turn", ["Think"]], counter, ["Past", [["User", "query-send"], cursor]], ["Ready"]],
           source, trail, attempt, limit] => {
            new copy, projected in {
              copy!(["State", ["Turn", ["Rest"]], counter, ["Past", [cursor]], ["Ready"]]) |
              match trail {
                [] => projected!([[], [], []])
                [[_, old, _], [_, _, _, _, _, ["Ask", _, _]], _] => {
                  if (old != source) { projected!([[], trail, []]) } else { projected!([]) }
                }
                [[hold, input, "query-send"], [a, b, c, ["Pause", pause, when], ["Hear", _, resumed]], []] => {
                  if (input == source and not (resumed < when) and not (resumed > limit)) {
                    projected!([["Buffered", trail.nth(0), []], [trail.nth(0), [a, b, c, trail.nth(1).nth(3)], []],
                                journal.nth(1)])
                  } else { projected!([]) }
                }
                _ => projected!([])
              } |
              for (@before <- copy; @prefix <- projected) {
                match prefix {
                  [pending, prior, evidence] => {
                    new checked, found in {
                      rewrite!("agent", before, ["Event", "query-send"], *checked) |
                      routeRest!(before, store, pending, [journal.nth(0), prior, []], index, height, *found) |
                      for (@result <- checked; @view <- found) {
                        match view {
                          [[_, [_, _, _, [_, _, previous, _, _, _, _],
                           [_, [_, ["ModelNote", _, base, ["Context", original, _, _], _, _, _],
                            ["helper", _, sent], _]]]], _] => {
                            if (result == ["Hear", choice.nth(0), ["Quiet"], []] and source != previous and
                                not (sent > limit)) {
                              if (store == original) {
                                match attempt {
                                  [] => out!([facts, ["Request", source], evidence, [], view.nth(0)])
                                  [_, origin, _] => {
                                    if (origin == base) {
                                      out!([facts, ["Request", source], evidence, attempt, view.nth(0)])
                                    } else { out!([]) }
                                  }
                                  _ => out!([])
                                }
                              } else {
                                match [attempt, evidence, original] {
                                  [[], [], [revision, _, _, fallback, rows]] => {
                                    if (fallback != [] and store == [revision + 1, store.nth(1), fallback, [], rows]) {
                                      out!([facts, ["Request", source], [], [], view.nth(0), ["Restored", store]])
                                    } else { out!([]) }
                                  }
                                  _ => out!([])
                                }
                              }
                            } else { out!([]) }
                          }
                          _ => out!([])
                        }
                      }
                    }
                  }
                  _ => out!([])
                }
              }
            }
          }
          _ => out!([])
        }
      }
    }"""),
)


ROUTE_CHANGE_GUARDS = (
    live_route_entry("RouteChange", "routeChange"),
    ("routeChange", "routeRest", """
    new selected, found in {
      match [facts.nth(1), job] {
        [_, ["Reported" ...tail]] => {
          selected!("Held") |
          routeNext!(facts, store, job, journal, index, height, *found)
        }
        [_, ["Offered", _]] => {
          selected!("Offered") |
          routeAnswer!(facts, store, job, journal, index, height, *found)
        }
        [["NoTurn"], _] => {
          selected!("Step") |
          routeStep!(facts, store, job, journal, index, height, *found)
        }
        [["Turn", ["Rest"]], _] => {
          selected!("Rest") |
          routeRest!(facts, store, job, journal, index, height, *found)
        }
        _ => {
          selected!("Helper") |
          routeHelper!(facts, store, job, journal, index, height, *found)
        }
      } |
      for (@phase <- selected; @view <- found) {
        match [phase, view] {
          [_, []] => out!([])
          ["Rest", [[[_, rows], [_, count, _, _, _]], _]] => {
            new prior in {
              routeSealed!(rows, journal.nth(0), index, count - 1, height, *prior) |
              for (@previous <- prior) {
                if (previous != []) { out!([phase, view, previous]) } else { out!([]) }
              }
            }
          }
          _ => out!([phase, view])
        }
      }
    }"""),
)


ROUTE_NEXT_GUARDS = (
    live_route_entry("RouteNext", "routeNext"),
    ("routeNext", "readOutcome", """
        match [index.nth(2).get("Route"), facts.nth(4), facts.nth(3)] {
          [[start, number, input, step, [version, recipe, route], client, called],
           ["Model", n], ["Past", [["User", "query-send"], cursor]]] => {
            if (number == n and version == store.nth(1) and not (called > height) and
                ((client == "clientA" and route == "East1") or (client == "clientB" and route == "West1")) and
                index.nth(3) == [input, 1, 2, [step, start], []]) {
              new found in {
                readOutcome!(facts, store, job, journal.nth(0), index, step, height, *found) |
                for (@view <- found) {
                  new selected in {
                    match view {
                      ["Unreported", _, count, previous, _, frozen] =>
                        selected!([count, previous, frozen, index.nth(2).get("Route")])
                      ["Held", _, lost, ["Recorded", _, count, previous,
                        [_, ["ModelReport", frozen, _, _], _, _]], _] => {
                        if (count > 1 and not (called > lost) and not (lost > height)) {
                          new reserved in {
                            reportRoute!([count], number, input, step, version, frozen.nth(0), *reserved) |
                            for (@saved <- reserved) { selected!([count - 1, previous, frozen, saved]) }
                          }
                        } else { selected!([]) }
                      }
                      _ => selected!([])
                    } |
                    for (@choice <- selected) {
                      match choice {
                        [position, link, [["clientA", through, claim, encoding], base, wait], grant] => {
                          if (grant == index.nth(2).get("Route") and claim == [client, start, called] and
                              not (4 > through) and not ((through - 4) > called) and
                              (client == "clientA" or called > through) and
                              encoding == recipe and wait == ["AwaitAnswer", number,
                                ["Context", store, ["Question", input, step], facts.nth(3).nth(1)]]) {
                            new prior in {
                              routeSealed!(facts.nth(3).nth(1), journal.nth(0), index, position, height, *prior) |
                              for (@sealed <- prior) {
                                match sealed {
                                  [[checkpoint, _], [_, _, _, [first, _, source, ask, _, _, _],
                                   [_, [_, ["ModelNote", _, original, _, _, _, _], _, _]]]] => {
                                    if (cursor == checkpoint and link == [ask, first] and source != input and base == original) {
                                      out!([grant, view, sealed])
                                    } else { out!([]) }
                                  }
                                  _ => out!([])
                                }
                              }
                            }
                          } else { out!([]) }
                        }
                        _ => out!([])
                      }
                    }
                  }
                }
              }
            } else { out!([]) }
          }
          _ => out!([])
        }"""),
)


ROUTE_SEALED_GUARDS = (
    ("entry", '"RouteSealed"', """["RUN_ID", ["RouteSealed", position]] => {
        for (@actor <- role) { if (actor == "runner") {
        for (@facts, _, _, @journal <<- cell & @index <<- archive) {
        new result in { routeSealed!(facts.nth(3).nth(1), journal.nth(0), index, position, height, *result) |
        for (@record <- result) { reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "RouteSealed",
        "effect": ["Quiet"], "details": [*actual.toString(), record]}) } } } } else {
        reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "Ignored", "effect": ["Quiet"], "details": []}) } } }"""),
    ("routeSealed", CONFIRMATION, """
        match position { Int => {
        if (position > 0 and not (position > index.nth(0)) and past.length() > 0) {
        new loaded, found in {
        readPage!(past, past.nth(past.length() - 1), *loaded) |
        routeHistory!(index, position, height, *found) |
        for (@page <- loaded; @history <- found) {
        match [page, history] {
        [[["Checkpoint", current, total, _],
        [["Rested"], ["Did", "send.0", ["OwnerConfirmed", accepted, _, _]],
        ["Did", "open_tasks", result], ["User", "query-send"], ["Checkpoint", prior, size, _]]],
        [_, _, _, _, [_, [_, ["ModelNote", _, _, ["Context", _, _, rows],
        ["send.0", "fixture", _, _, _, _, note, value], _, noted],
        ["helper", winner, sent], [_, [_, 1, 2, _, []]]]]]] => {
        if (current == (prior + 1) and total == (size + 4) and result == value and
        rows == [["User", "query-send"], page.nth(1).nth(4)] and
        not (sent < noted) and not (sent > height) and
        accepted == ["Accepted", "RUN_ID", history.nth(4).nth(1).nth(1).nth(4), winner]) {
        new checked in {
        replayPaused!(decisions, history.nth(4).nth(1).nth(1), *checked) |
        for (@saved <<- @[*confirmations, note, winner]) {
        for (@valid <- checked) {
        if (valid and saved == page.nth(1).nth(1)) { out!([page, history]) }
        else { out!([]) }
        } }
        } } else { out!([]) }
        } _ => out!([])
        } }
        } } else { out!([]) }
        } _ => out!([])
        }"""),
)


ROUTE_AFTER_GUARDS = (
    live_route_entry("RouteAfter", "routeAfter"),
    ("routeAfter", "routeOutcome", """
    match [job, index, index.nth(2).get("Send")] {
      [["Started", offer, winner], [count, [step, start], records, debit], ["helper", sender, claimed]] => {
        if (sender == winner and not (claimed > height) and not (records.contains(start))) {
          new replay in {
            routeOutcome!(facts, store, ["Offered", offer], journal,
                          [count, [step, start], records.set("Send", []), debit], height, *replay) |
            for (@result <- replay) {
              match result {
                [saved, [at, position, [previous, [ask, record, [], body]], adopted, ["Offered", _]] ...history] => {
                  if (not (record.nth(6) > claimed)) {
                    out!([saved, [at, position, [previous, [ask, record, records.get("Send"), body]],
                                  adopted, job]] ++ history)
                  } else { out!([]) }
                }
                _ => out!([])
              }
            }
          }
        } else { out!([]) }
      }
      [["Released" ...rest], _, []] => {
        new checked in {
          routeDecision!(facts, store, job, journal, index, height, *checked) |
          for (@view <- checked) {
            match view {
              [_, _, [[at, _, count, previous, [_, ["ModelReport", frozen, _, _], [], _],
                       decision, late, ["Released"]], _]] => {
                outcomePrefix!(store, journal, index, height,
                               [at, count, [previous, view.nth(2).nth(0).nth(4)], ["Released", decision, late]],
                               frozen, *out)
              }
              _ => out!([])
            }
          }
        }
      }
      _ => out!([])
    }"""),
)


ROUTE_OUTCOME_GUARDS = (
    live_route_entry("RouteOutcome", "routeOutcome"),
    ("routeOutcome", "routeOffer", """
    new current in {
      match job {
        ["Offered", _] => routeOffer!(facts, store, job, journal, index, height, *current)
        ["Reported" ...rest] => routeHold!(facts, store, job, journal, index, height, *current)
        _ => current!([])
      } |
      for (@view <- current) {
        match view {
          [_, [_, _, [_, [_, ["ModelNote", fields, base, context, offer, _, _], [], _]], _, _]] => {
            new replay in {
              replayPaused!(journal.nth(0), view.nth(1).nth(2).nth(1).nth(1), *replay) |
              for (@ok <- replay) {
                if (ok) {
                  outcomePrefix!(store, journal, index, height, view.nth(1),
                                 [fields, base, ["AwaitAnswer", offer.nth(4), context]], *out)
                } else { out!([]) }
              }
            }
          }
          [_, at, count, [_, [_, ["ModelReport", frozen, _, _], [], _]], late, _] => {
            outcomePrefix!(store, journal, index, height, [at, count, view.nth(3), ["Held", late]], frozen, *out)
          }
          _ => out!([])
        }
      }
    }"""),
    ("outcomePrefix", "routeStarted", """
    match [head.nth(2), frozen] {
      [[[old, first], [_, _, [], [_, debit]]],
       [[priority, through, claim, recipe], _, ["AwaitAnswer", ["Number", n], ["Context", _, question, past]]]] => {
        if (index.nth(0) > 6 and debit == index.nth(3)) {
          new prior in {
            lookupNote!(index, [index.nth(0) - 1, old, first], *prior) |
            for (@slot <- prior) {
              match slot {
                [_, [_, _, ["helper", _, _], _]] => {
                  new replay in {
                    routeStarted!(["State", ["NoTurn"], ["At", ["Number", (n + 1)]], ["Past", past],
                                   ["Model", ["Number", n]]], store,
                                  ["ModelJob", question, priority, through, claim, recipe], journal,
                                  [index.nth(0) - 1, [old, first], index.nth(2).set("Send", slot.nth(1).nth(2)), debit],
                                  height, *replay) |
                    for (@result <- replay) {
                      match result {
                        [saved, [_, _, _, _, _, attempt] ...history] => {
                          if (attempt == frozen) { out!([saved, head] ++ history) }
                          else { out!([]) }
                        }
                        _ => out!([])
                      }
                    }
                  }
                }
                _ => out!([])
              }
            }
          }
        } else { out!([]) }
      }
      _ => out!([])
    }"""),
)


ROUTE_STARTED_GUARDS = (
    live_route_entry("RouteStarted", "routeStarted"),
    ("routeStarted", "spendConfirmation", """
    match [job, facts.nth(4), journal.nth(2), index.nth(2).get("Route")] {
      [["ModelJob", ["Question", input, step], "clientA", through, [client, start, at], recipe],
       ["Model", number], [], [_, _, _, _, [_, _, route], _, _]] => {
        if (((client == "clientA" and route == "East1") or
             (client == "clientB" and route == "West1" and at > through)) and
            not (through < 4) and not (at < (through - 4)) and not (at > height) and
            index.nth(2).get("Route") ==
              [start, number, input, step, [store.nth(1), recipe, route], client, at]) {
          new live in {
            spendConfirmation!(facts, store, job, journal, index, height, *live) |
            for (@result <- live) {
              match result {
                [["Unreported", _, _, _, _, [_, base, wait]],
                 [_, [_, _, _, [_, spent]]], _] => {
                  new replay in {
                    routeAsked!(facts, store, ["ModelJob", job.nth(1), "clientA", through, [], recipe],
                                [journal.nth(0), journal.nth(1),
                                 ["ModelAsk", step, (through - 4), ["Request", input], store.nth(1),
                                  ["At", number]]],
                                [index.nth(0), index.nth(1), index.nth(2), spent], height, *replay) |
                    for (@view <- replay) {
                      match view {
                        [[fields, origin, question] ...history] => {
                          if (fields == ["clientA", through, [], recipe] and origin == base and question == wait) {
                            out!([index.nth(2).get("Route"), result.nth(0)] ++ history)
                          } else { out!([]) }
                        }
                        _ => out!([])
                      }
                    }
                  }
                }
                _ => out!([])
              }
            }
          }
        } else { out!([]) }
      }
      _ => out!([])
    }"""),
)


ROUTE_ASKED_GUARDS = (
    live_route_entry("RouteAsked", "routeAsked"),
    ("entry", "trackFollowing", """
        trackFollowing!(decisions.nth(1), kind, *actual.toString(), height, details, after, *progress)"""),
    ("trackFollowing", "match", """
        match [kind, prior] {
          ["LateAnswer", _] => out!(prior)
          ["Ask", [[_, input, "query-send"], [_, _, _, _, _, ["Ask", ask, _]], []]] => {"""),
    ("routeAsked", "modelStep", """
        match [facts, job, journal.nth(2)] {
          [["State", ["NoTurn"], _, past, ["Model", number]],
           ["ModelJob", ["Question", source, step], "clientA", _, [], _],
           ["ModelAsk", writer, at, ["Request", event], repair, counter]] => {
            if (writer == step and source == event and source != step and repair == store.nth(1) and
                counter == ["At", number] and not (at < 0) and not (at > height)) {
              new copy, prior in {
                copy!(["State", ["Turn", ["Think"]], counter, past, ["Ready"]]) |
                beforeAsk!(journal.nth(1), source, step, at, *prior) |
                for (@before <- copy; @previous <- prior) { match previous {
                  [trail] => { new current, replay, loaded in {
                    queryAttempt!(facts, store, job, journal.nth(0), *current) |
                    modelStep!("agent", ["Step"], step, before, store, ["Request", source], at, *replay) |
                    routeHeard!(before, store, ["Request", source], [journal.nth(0), trail, []],
                                index, height, *loaded) |
                    for (@attempt <- current; @kind, @after, @chosen, @waiting, @effect, @details <- replay;
                         @history <- loaded) {
                      match [attempt, history] {
                        [[_, base, _], [_, _, _, [_, _, _, _, [_, [_, ["ModelNote", _, origin,
                          ["Context", original, _, _], _, _, _], ["helper", _, sent], _]]], _]] => {
                          if (kind == "Ask" and after == facts and chosen == store and waiting == job and
                              effect == ["Quiet"] and details == [] and base == origin and
                              store == original and not (sent > at)) {
                            out!([attempt] ++ history)
                          } else { out!([]) }
                        }
                        _ => out!([])
                      }
                    }
                  } }
                  _ => out!([])
                } }
              }
            } else { out!([]) }
          }
          _ => out!([])
        }"""),
    ("beforeAsk", "input", """
        match trail {
          [] => out!([[]])
          [[hold, input, "query-send"], [a, b, c, d, ["Hear", resumed, heard], ["Ask", writer, when]], result] => {
            if (input == source) {
              if (writer == step and when == at and not (heard > at) and result == []) {
                out!([[trail.nth(0), [a, b, c, d, ["Hear", resumed, heard]], []]])
              } else { out!([]) }
            } else {
              if (writer != step) { out!([trail]) } else { out!([]) }
            }
          }
          _ => out!([])
        }"""),
)


ROUTE_HEARD_GUARDS = (
    live_route_entry("RouteHeard", "routeHeard"),
    ("routeHeard", "rewrite", """
        match [facts, job, index] {
          [["State", ["Turn", ["Think"]], ["At", ["Number", n]],
            ["Past", [["User", "query-send"], cursor]], ["Ready"]],
           ["Request", source], [_, _, _, [previous, 2, 2, _, []]]] => {
            if (source != previous) {
              new copy, checked, loaded in {
                copy!(["State", ["Turn", ["Rest"]], ["At", ["Number", n]], ["Past", [cursor]], ["Ready"]]) |
                for (@before <- copy) {
                  rewrite!("agent", before, ["Event", "query-send"], *checked) |
                  routePaused!(before, store, [], journal, index, height, *loaded) |
                  for (@step <- checked; @history <- loaded) {
                    if (step == ["Hear", facts, ["Quiet"], []] and history != []) {
                      new selected in {
                        heardBuffer!(journal.nth(1), source, history, height, *selected) |
                        for (@result <- selected) {
                          match result {
                            [trail] => out!([[facts, job, trail]] ++ history)
                            _ => out!([])
                          }
                        }
                      }
                    } else { out!([]) }
                  }
                }
              }
            } else { out!([]) }
          }
          _ => out!([])
        }"""),
    ("heardBuffer", "trail", """
        match history {
          [[["Checkpoint", _, _, pause], [_, ["Did", "send.0", ["OwnerConfirmed", _, hold, owner]] ...rest]],
           _, [_, _, _, _, [_, [_, _, ["helper", _, sent], _]]], _] => {
            match trail {
              [] => out!([[]])
              [[_, old, _], [_, _, _, ["Pause", prior, _], _, ["Ask", _, _]], _] => {
                if (old != source and prior != pause) { out!([[]]) } else { out!([]) }
              }
              [[ref, input, "query-send"], [["Buffered", writer, a], ["Recorded", decision, b],
               ["Ask", _, c], ["Pause", sealed, d], ["Hear", _, e]], []] => {
                if (ref == hold and input == source and writer == source and decision == owner and
                    sealed == pause and not (a < sent) and not (b < a) and not (c < b) and
                    not (d < c) and not (e < d) and not (e > height)) {
                  out!([trail])
                } else { out!([]) }
              }
              _ => out!([])
            }
          }
          _ => out!([])
        }"""),
)


ROUTE_PAUSED_GUARDS = (
    live_route_entry("RoutePaused", "routePaused"),
    ("routePaused", CONFIRMATION, """
        match [facts, job, index] {
        [["State", ["Turn", ["Rest"]], ["At", ["Number", n]], ["Past", [cursor]], ["Ready"]],
        [], [count, [ask, start], _, [input, 2, 2, key, []]]] => {
        if (count > 4 and key == [ask, start]) {
        new loaded, found in {
        readPage!([cursor], cursor, *loaded) |
        routePair!(facts, store, job, journal, index, count, height, *found) |
        for (@page <- loaded; @pair <- found) {
        match [page, pair] {
        [[["Checkpoint", position, total, _],
        [["Rested"], ["Did", "send.0", ["OwnerConfirmed", accepted, _, _]],
        ["Did", "open_tasks", result], ["User", "query-send"], ["Checkpoint", prior, size, _]]],
        [_, [_, _, _, _, [_, [_, ["ModelNote", _, _, ["Context", _, _, past],
        ["send.0", "fixture", _, _, ["Number", answered], _, note, value], _, _],
        ["helper", winner, _], [_, debit]]]], _]] => {
        if (position == (prior + 1) and total == (size + 4) and
        n == (position + count + 10) and n == (answered + 2) and
        debit == index.nth(3) and result == value and
        past == [["User", "query-send"], page.nth(1).nth(4)] and
        accepted == ["Accepted", "RUN_ID", pair.nth(1).nth(4).nth(1).nth(1).nth(4), winner]) {
        new checked in {
        replayPaused!(journal.nth(0), pair.nth(1).nth(4).nth(1).nth(1), *checked) |
        for (@saved <<- @[*confirmations, note, winner]) {
        for (@valid <- checked) {
        if (valid and saved == page.nth(1).nth(1)) { out!([page] ++ pair) }
        else { out!([]) }
        } }
        } } else { out!([]) }
        } _ => out!([])
        } }
        } } else { out!([]) }
        } _ => out!([])
        }"""),
    ("replayPaused", "sendStep", """
        match record {
        ["ModelNote", _, base, ["Context", store, question, past], offer, prediction, _] => {
        new copy, adopted, replayed in {
        copy!(["State", ["NoTurn"], ["At", ["Number", (offer.nth(4).nth(1) + 1)]],
        ["Past", past], ["Model", offer.nth(4)]]) |
        for (@before <- copy) {
        queryAttempt!(before, store, question, decisions, *adopted) |
        sendStep!("helper", ["Answer", offer.nth(4), ["Wants", "open_tasks"]], offer.nth(6),
        before, store, question, *replayed) |
        for (@current <- adopted; @kind, @after, @chosen, @waiting, @effect, @details <- replayed) {
        out!(current == [[], base, ["AwaitAnswer", offer.nth(4), ["Context", store, question, past]]] and
        kind == "Note" and chosen == store and waiting == ["Offered", offer] and effect == ["Quiet"] and
        details == [store.nth(1), offer.nth(7), prediction] and
        after == ["State", ["Turn", ["Think"]], before.nth(2),
        ["Past", [["Did", "open_tasks", offer.nth(7)]] ++ past], ["Ready"]])
        } }
        } }
        _ => out!(false)
        }"""),
)


ROUTE_RESTART_GUARDS = (
    live_route_entry("RouteRestart", "routeRestart", "NoReply"),
    live_route_entry("RouteNote", "routeRestart", "Noted"),
    ("readRelease", '"Noted"', """
        "Noted" => { new live in {
        match job {
        ["Offered", _] => live!(true)
        ["Started", _, _] => live!(true)
        ["Held", _, _, _] => live!(true)
        [] => live!(journal.nth(2) != [])
        _ => live!(false) } |
        for (@active <- live) { match index {
        [count, key, _, [_, 2, 2, grant, []]] => {
        if (active and count > 1 and key == grant) {
            priorRelease!(facts, store, job, index, count, height, journal, *out)
        } else { out!([]) } }
        _ => out!([]) } } } }"""),
    ("readDelivery", "expected", """new phase, expected in {
        expected!([["Did", "open_tasks", offer.nth(7)]] ++ past) |
        for (@noted <- expected) {
        if (facts.nth(3) == ["Past", noted]) {
          if (store == original and index.nth(1) == [step, start]) {
            match [job, delivery] {
              [["Offered", current], []] => {
                if (current == offer) { phase!(["Offered"]) } else { phase!([]) } }
              [_, ["helper", winner, _]] => { match job {
                ["Started", current, writer] => {
                  if (current == offer and writer == winner) { phase!(["Started", winner]) }
                  else { phase!([]) } }
                ["Held", current, writer, hold] => {
                  if (current == offer and writer == winner) { phase!(["Held", winner, hold]) }
                  else { phase!([]) } }"""),
    ("findConfirmation", "tail", """[["Did", "send.0", ["OwnerConfirmed",
        ["Accepted", "RUN_ID", sent, writer], hold, decision]] ...tail] => {
        if (tail == noted and sent == offer and writer == winner) {
          out!(["OwnerConfirmed", winner, hold, decision]) } else { out!([]) } }"""),
    ("checkedRelease", "sendStep", """not ((through - 4) < closed) and not (called < (through - 4)) and
        (client == priority or priority == "Either" or called > through)) {
        new copy, repair, replayed in {
        copy!(["State", ["NoTurn"], ["At", ["Number", (n + 2)]],
              ["Past", past], ["Model", ["Number", (n + 1)]]], ["Question", offer.nth(2), step]) |
        for (@before, @question <- copy) {
        queryAttempt!(before, store, question, journal.nth(0), *repair) |
        sendStep!("helper", ["Answer", offer.nth(4), ["Wants", "open_tasks"]], offer.nth(6),
                  before, store, question, *replayed) |
        for (@current <- repair; @kind, @after, @chosen, @waiting, @effect, @details <- replayed) {
        match current { [[], origin, _] => {
        if (origin == base and chosen == store and kind == "Note" and effect == ["Quiet"] and
            after == ["State", ["Turn", ["Think"]], before.nth(2),
                      ["Past", [["Did", "open_tasks", offer.nth(7)]] ++ past], ["Ready"]] and
            waiting == ["Offered", offer] and details == [store.nth(1), offer.nth(7), prediction]) {
        out!(release) } else { out!([]) } }"""),
    ("afterDelivery", "sent", """[["Offered"], [], []] => out!(before)
        [["Started", _], [], ["helper", _, sent]] =>
        out!(before and not (sent < noted) and not (height < sent))"""),
    ("readRelease", '"NoReply"', """
        "NoReply" => {
        match [index, job] {
        [[count, key, _, budget], ["Reported", input, step, start, _, _, ["NoReply"], _, _]] => {
          if (count > 1 and key == [step, start] and budget == [input, 2, 2, key, []]) {
            priorRelease!(facts, store, job, index, count, height, journal, *out)
          } else { out!([]) } }
        _ => out!([]) } }"""),
    ("reportRoute", "saved", """for (@saved <<- @[*routes, pair]) {
        match [fields, saved] {
        [["clientA", _, [client, start, at], recipe], [_, _, _, _, [_, _, route], _, _]] => {
          if (((client == "clientA" and route == "East1") or (client == "clientB" and route == "West1")) and
              saved == [start, number, input, step, [repair, recipe, route], client, at]) {
            out!(saved) } else { out!([]) } }
        _ => out!([]) } }"""),
    ("routeRestart", "readRelease", """match index {
        [count, _, records, _] => {
        if (count > 4 and records.contains("Route")) {
          new found in {
          readRelease!(facts, store, job, index, target, height, journal, *found) |
          for (@release <- found) { match release {
            [_, [position, step, _], _, _,
             [_, ["ModelReport", [fields, _, ["AwaitAnswer", ["Number", n],
                ["Context", _, ["Question", input, _], _]]], _, _], _, _], _, _,
             [kind, ask, assignment ...rest]] => {
              if ((target == "NoReply" and kind == "Reported" and rest.length() == 4) or
                  (target == "Noted" and kind == "Noted" and rest.length() == 7)) {
              new first, second, previous in {
                reportRoute!([position], ["Number", n], input, step, store.nth(1), fields, *first) |
                reportRoute!([count], ["Number", (n + 1)], input, ask, store.nth(1), assignment, *second) |
                withPrior!(facts, store, job, journal, index, release, height, *previous) |
                for (@original <- first; @current <- second; @result <- previous) {
                  if (original != [] and current != [] and current == records.get("Route") and result != []) {
                    out!([original, current, result]) } else { out!([]) } } } } else { out!([]) } }
            _ => out!([]) } } }
        } else { out!([]) } } _ => out!([]) }"""),
)


ROUTE_DECISION_GUARDS = (
    live_route_entry("RouteDecision", "routeDecision"),
    ("checkedRelease", "origin", """[_, origin, _] => {
        if (origin == base and step != old and not ((through - 4) < closed)"""),
    ("withPrior", "priorDelivery", PRIOR_MATCH),
    ("spendPrior", "resolvedNote", """new found in {
        resolvedNote!(facts, store, job, index, target, height, journal.nth(2), *found) |
        for (@release <- found) { withPrior!(facts, store, job, journal, index, release, height, *out) } }"""),
    ("routeFresh", "spendPast", """new current in {
        spendPast!(facts, store, job, journal, index, height, *current) |
        for (@view <- current) { match view {
        [_, _, [_, _, _, _, _, _, _, ["Archived" ...answer]]] => { new found in {
        withPrior!(facts, store, job, journal, index, view.nth(2), height, *found) |
        for (@result <- found) { match result {
        [_, pair] => out!(view ++ [pair]) _ => out!([]) } } } } _ => out!([]) } } }"""),
    ("routeDecision", "checkedRelease", """match index {
        [count, [step, start], records, _] => {
        if (count > 3 and records.contains(start) and records.contains("Route")) {
        new selected, checked, found in { selected!([count]) |
        checkedRelease!(facts, store, job, index, [count, step, start], height, journal, *checked) |
        for (@release <- checked) { withPrior!(facts, store, job, journal, index, release, height, *found) } |
        for (@pair <- selected) { for (@saved <<- @[*routes, pair]) { for (@result <- found) {
        match [saved, records.get("Route"), result] {
          [[_, _, _, _, [_, _, route], _, _], [_, _, _, _, [_, _, current], _, _],
           [[_, _, _, _, [_, ["ModelReport", [["clientA", _, [client, _, called], recipe],
             _, ["AwaitAnswer", ["Number", n], ["Context", _, ["Question", input, _], _]]],
             _, _], _, _], _, _, phase], _]] => {
          if (((client == "clientA" and route == "East1") or (client == "clientB" and route == "West1")) and
              saved == [start, ["Number", n], input, step, [store.nth(1), recipe, route], client, called]) {
            new valid in { match phase {
              ["Released"] => valid!(records.get("Route") == saved)
              ["Ask", _, ["clientA", _, [], _], _] => valid!(records.get("Route") == saved)
              ["Ask", ask, ["clientA", _, [who, winner, at], encoding], _] =>
                valid!(ask != step and winner != start and not (at > height) and
                       ((who == "clientA" and current == "East1") or (who == "clientB" and current == "West1")) and
                       records.get("Route") == [winner, ["Number", (n + 1)], input, ask,
                                                 [store.nth(1), encoding, current], who, at])
              _ => valid!(false) } |
              for (@ok <- valid) {
                if (ok) { out!([saved, records.get("Route"), result]) } else { out!([]) }
              } }
          } else { out!([]) } }
          _ => out!([]) } } } } }
        } else { out!([]) } } _ => out!([]) }"""),
)


ROUTE_HOLD_GUARDS = (
    live_route_entry("RouteHold", "routeHold"),
    ("routeHold", "lookupNote", """match [job, index] {
        [["Reported", input, step, start, report, lost, ["NoReply"], [client, through, recipe], late],
         [count, key, records, debit]] => {
          if (count > 3 and key == [step, start] and debit == [input, 1, 2, key, []] and
              not (records.contains(start)) and not (lost > height)) {
            new selected, loaded, live in { selected!([count]) |
            lookupNote!(index, [], *loaded) |
            queryAttempt!(facts, store, ["Question", input, step], journal.nth(0), *live) |
            for (@pair <- selected) { for (@saved <<- @[*routes, pair]) {
            for (@slot <- loaded; @current <- live) { match [saved, slot, current] {
              [[_, _, _, _, [_, _, route], _, called], [[old, first], entry], [[], base, wait]] => {
                if (((client == "clientA" and route == "East1") or (client == "clientB" and route == "West1")) and
                    not (called > lost) and saved == records.get("Route") and
                    saved == [start, wait.nth(1), input, step, [store.nth(1), recipe, route], client, called] and
                    entry == [step, ["ModelReport", [["clientA", through, [client, start, called], recipe],
                              base, wait], report, lost], [], [["NoReply"], debit]]) {
                  new prior in { priorDelivery!(facts, store, job, index, count - 1, old, first, called,
                                                height, journal.nth(2), [], *prior) |
                  for (@latest <- prior) { match latest {
                    [_, [position, _, _], _, _, _, _, _, ["Archived" ...rest]] => {
                      if (position == (count - 2)) { out!([saved, height, count, slot, late, latest]) }
                      else { out!([]) } }
                    _ => out!([]) } } }
                } else { out!([]) } }
              _ => out!([]) } } } } }
          } else { out!([]) } } _ => out!([]) }"""),
)

ROUTE_OFFER_GUARDS = (
    live_route_entry("RouteOffer", "routeOffer"),
    ("routeOffer", "routeHistory", """match job { ["Offered", _] => {
        new routed, live in {
          routeHistory!(index, index.nth(0), height, *routed) |
          repairLink!(index, journal.nth(0), facts, store, job, [], height, true, *live) |
          for (@view <- routed; @head <- live) { match [view, head] {
            [[_, _, _, saved, slot], [_, _, current, _, ["Offered", _]]] => {
              if (saved == index.nth(2).get("Route") and slot == current) {
                out!([saved, head])
              } else { out!([]) } }
            _ => out!([]) } } } } _ => out!([]) }"""),
)

ROUTE_CLAIM_GUARDS = (
    live_route_entry("RouteClaim", "routeClaim"),
    ("routeClaim", "spendConfirmation", """match [job, facts.nth(4), index.nth(2).get("Route")] {
        [["ModelJob", ["Question", input, step], "clientA", _, [client, start, at], recipe],
         ["Model", number], [_, _, _, _, [_, _, route], _, _]] => {
        if (((client == "clientA" and route == "East1") or (client == "clientB" and route == "West1")) and
            not (at > height) and index.nth(2).get("Route") ==
            [start, number, input, step, [store.nth(1), recipe, route], client, at]) {
        new found in { spendConfirmation!(facts, store, job, journal, index, height, *found) |
        for (@view <- found) { match view {
        [["Unreported", _, count, [ask, win], _, _], [[reportStep, reportStart], entry], confirmed] => {
        new previous in { spendPrior!(facts, store, job, journal, index, [count - 1, reportStep, reportStart], height, *previous) |
        for (@pair <- previous) { match pair {
        [release, prior] => { new joined in {
        archivedPair!(release, [height, [count, ask, win], count, [reportStep, reportStart], entry, confirmed], *joined) |
        for (@latest <- joined) { if (latest == []) { out!([]) }
        else { out!([index.nth(2).get("Route"), view.nth(0), latest, prior]) } } } }
        _ => out!([]) } } } } _ => out!([]) } } } } else { out!([]) } } _ => out!([]) }"""),
)

ROUTE_FRESH_BODY = (
    ("routeFresh", "spendPast", """new current in {
        spendPast!(facts, store, job, journal, index, height, *current) |
        for (@view <- current) { match view {
        [_, _, [_, [position, _, _], _, [step, start],
         [_, ["ModelReport", [[_, _, [_, _, called], _], _, _], _, lost], _, _], _, _,
         ["Archived" ...answer]]] => {
""" + PRIOR_PAIR_GUARD + """
        out!(view ++ [pair]) } else { out!([]) } } _ => out!([])
        } } } } else { out!([]) } } _ => out!([]) } } }"""),
)

ROUTE_PAIR_GUARDS = (
    ("entry", '"RoutePair"', """["RUN_ID", ["RoutePair", position]] => {
        for (@actor <- role) { if (actor == "runner") {
        for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
        new result in { routePair!(facts, store, job, journal, index, position, height, *result) |
        for (@record <- result) { reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "RoutePair",
        "effect": ["Quiet"], "details": [*actual.toString(), record]}) } } } } else {
        reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "Ignored", "effect": ["Quiet"], "details": []}) } } }"""),
    ("routePair", ROUTE, """new later in {
        match position { Int => {
        if (position > 4) { routeHistory!(index, position, height, *later) } else { later!([]) }
        } _ => later!([]) } | for (@view <- later) { match view {
        [_, _, _, [winner, number, input, step, [repair, _, _], _, _],
        [[old, first], [_, ["ModelNote", [_, through, _, _], origin, context, _, _, noted],
        ["helper", _, sent], [_, [_, 2, 2, _, _]]]]] => {
        if (old != step and first != winner and not (sent < noted) and not (sent > height)) {
        new found in {
        spendPrior!(facts, store, job, journal, index, [position - 1, old, first], height, *found) |
        for (@records <- found) { match records {
        [[_, _, _, _, [_, ["ModelReport", [[_, _, [client, _, at], recipe], base,
        ["AwaitAnswer", ["Number", n], ["Context", original, ["Question", event, _], past]]],
        _, _], _, _], [_, closed, _], _, ["Archived"]], _] => {
        if (input == event and repair == original.nth(1) and origin == base and
        number == ["Number", (n + 1)] and not (closed > (through - 4)) and
        context == ["Context", original, ["Question", event, step], past]) {
        new selected in { selected!([position - 1]) | for (@pair <- selected) {
        for (@saved <<- @[*routes, pair]) { match saved {
        [_, _, _, _, [_, _, route], _, _] => {
        if (((client == "clientA" and route == "East1") or (client == "clientB" and route == "West1")) and
        saved == [first, ["Number", n], input, old, [repair, recipe, route], client, at]) {
          out!([saved, view, records])
        } else { out!([]) } } _ => out!([]) } } } } } else { out!([]) }
        } _ => out!([]) } } } } else { out!([]) } } _ => out!([]) } } }"""),
)

ROUTE_RELEASE_GUARDS = (
    ("entry", '"RouteRelease"', """["RUN_ID", ["RouteRelease", position]] => {
        for (@actor <- role) { if (actor == "runner") {
        for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
        new result in { routeRelease!(facts, store, job, journal, index, position, height, *result) |
        for (@record <- result) { reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "RouteRelease",
        "effect": ["Quiet"], "details": [*actual.toString(), record]}) } } } } else {
        reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "Ignored", "effect": ["Quiet"], "details": []}) } } }"""),
    ("routeRelease", ROUTE, """match position { Int => {
        if (position > 0 and position < index.nth(0)) {
        new selected in { selected!([position]) | for (@pair <- selected) {
        for (@saved <<- @[*routes, pair]) { match saved {
        [start, number, input, step, [repair, recipe, route], client, at] => {
        new found in { resolvedNote!(facts, store, job, index, [position, step, start],
        height, journal.nth(2), *found) | for (@release <- found) { match release {
        [_, _, count, _, [_, ["ModelReport", [[priority, through, claim, encoding], _,
        ["AwaitAnswer", n, ["Context", [_, version, _, _, _], ["Question", event, _], _]]],
        report, lost], [], [["NoReply"], debit]], decision, late, ["Archived"]] => {
        if (((client == "clientA" and route == "East1") or (client == "clientB" and route == "West1")) and
        claim == [client, start, at] and encoding == recipe and
        input == event and number == n and repair == version and not (at > lost)) {
        out!([height, position, count, saved, ["NoReply", [priority, through, claim, encoding],
        report, lost, debit], decision, late, ["Archived"]])
        } else { out!([]) } } _ => out!([]) } } } } _ => out!([]) } } } }
        } else { out!([]) } } _ => out!([]) }"""),
)

# A walk can inspect one key per command. Keep both reads on the same
# snapshot and distinguish a report with no release proof from a Note.
ROUTE_WALK_GUARDS = (
    ("entry", '"RouteWalk"', """["RUN_ID", ["RouteWalk", target]] => {
        for (@actor <- role) { if (actor == "runner") {
        for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
        new result in { routeWalk!(facts, store, job, journal, index, target, height, *result) |
        for (@record <- result) { reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "RouteWalk",
        "effect": ["Quiet"], "details": [*actual.toString(), record]}) } } } } else {
        reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "Ignored", "effect": ["Quiet"], "details": []}) } } }"""),
    ("routeWalk", "selected", """new selected, loaded in {
        match target { [] => selected!([index.nth(0)] ++ index.nth(1)) _ => selected!(target) } |
        lookupNote!(index, target, *loaded) |
        for (@pin <- selected; @entry <- loaded) { match [pin, entry] {
        [[0], []] => { if (target == [] and index.nth(0) == 0) {
            out!([height, 0, [], [], ["Empty"]]) } else { out!([]) } }
        [[position, step, start], [previous, [ask, ["ModelNote", [_, _, [_, grant, _], _],
          _, _, _, _, noted], _, [["HTTP", "200", _, winner, _, _], [_, _, 2, key, _]]]]] => {
          if (ask == step and grant == start and start == winner and key == [step, start] and
              not (noted > height)) {
            out!([height, index.nth(0), pin, previous, ["Note", noted]])
          } else { out!([]) } }
        [[position, step, start], [previous, [ask, ["ModelReport", [[_, _, [_, grant, _], _],
          _, _], report, lost], [], [body, [_, used, 2, key, _]]]]] => {
          if (ask == step and grant == start and key == [step, start] and
              (used == 1 or used == 2) and not (lost > height)) {
            match body { ["NoReply"] => { new checked in {
              routeRelease!(facts, store, job, journal, index, position, height, *checked) |
              for (@release <- checked) {
                out!([height, index.nth(0), pin, previous, ["NoReply", report, lost, used, release]])
              } } }
              ["HTTP", "402", "7b226572726f72223a2022696e73756666696369656e7420637265646974227d"] =>
                out!([height, index.nth(0), pin, previous, ["Refused", report, lost]])
              _ => out!([]) } } else { out!([]) } }
        _ => out!([]) } } }"""),
)

SPEND_INTERRUPTED_GUARDS = (
    ("entry", '"SpendInterrupted"', """["RUN_ID", ["SpendInterrupted"]] => {
        for (@actor <- role) { if (actor == "runner") {
        for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
        new result in { spendInterrupted!(facts, store, job, journal, index, height, *result) |
        for (@record <- result) { reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "SpendInterrupted",
        "effect": ["Quiet"], "details": [*actual.toString(), record]}) } } } } else {
        reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "Ignored", "effect": ["Quiet"], "details": []}) } } }"""),
    ("spendInterrupted", "anchor", """new anchor in { match [job, index] {
        [["ModelJob", ["Question", input, step], _, _, [_, start, _], _],
         [count, [old, first], _, [event, 2, 2, grant, []]]] => {
        if (input == event and grant == [step, start]) {
        new live in { queryAttempt!(facts, store, job, journal.nth(0), *live) |
        for (@opened <- live) { match opened {
        [_, base, _] => anchor!([[count, old, first], base]) _ => anchor!([])
        } } } } else { anchor!([]) } }
        [["Reported", input, step, start, _, _, ["NoReply"], _, _],
         [count, key, _, [event, 2, 2, grant, []]]] => {
        if (input == event and grant == [step, start] and key == grant) {
        new head in { lookupNote!(index, [], *head) | for (@slot <- head) { match slot {
        [[old, first], [_, ["ModelReport", [_, base, _], _, _], [], [["NoReply"], _]]] =>
        anchor!([[count - 1, old, first], base]) _ => anchor!([])
        } } } } else { anchor!([]) } } _ => anchor!([]) } |
        for (@pin <- anchor) { match pin {
        [target, base] => { new found in {
        spendPrior!(facts, store, job, journal, index, target, height, *found) |
        for (@pair <- found) { match pair {
        [[_, _, _, _, [_, ["ModelReport", [_, origin, _], _, _], _, _], _, _, _], _] => {
        if (origin == base) { out!(pair) } else { out!([]) } }
        _ => out!([]) } } } } _ => out!([])"""),
)


SPEND_RECHECK_GUARDS = (
    ("entry", '"SpendRecheck"', """["RUN_ID", ["SpendRecheck"]] => {
        for (@actor <- role) { if (actor == "runner") {
        for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
        new result in { spendRecheck!(facts, store, job, journal, index, height, *result) |
        for (@record <- result) { reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "SpendRecheck",
        "effect": ["Quiet"], "details": [*actual.toString(), record]}) } } } } else {
        reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "Ignored", "effect": ["Quiet"], "details": []}) } } }"""),
    ("spendRecheck", "match", """match [job, index] {
        [["ModelJob", ["Question", input, step], _, _, [_, start, _], _],
         [count, [old, first], _, [event, 2, 2, grant, []]]] => {
        if (input == event and grant == [step, start] and old != step and first != start) {
        new live, found in {
        queryAttempt!(facts, store, job, journal.nth(0), *live) |
        resolvedNote!(facts, store, job, index, [count, old, first], height, journal.nth(2), *found) |
        for (@opened <- live; @release <- found) { match [opened, release] {
        [[_, base, _], [_, _, _, _, [_, ["ModelReport", [_, origin, _], _, _], _, _],
         _, _, ["Ask", _, _, _]]] => {
        if (origin == base) { out!(release) } else { out!([]) } }
        _ => out!([]) } } } } else { out!([]) } } _ => out!([]) }"""),
)


# On the SpendOutcome copy, Inspect must see the same history and job
# installed together at Hear. Reply arity alone also accepts the old job.
SPEND_INTAKE_GUARDS = (
    ("sendStep", '"Event"', """["agent", ["Event", n, writer, "query-send"], ["Turn", ["Rest"]]] => {
        if (job == [] and n == facts.nth(2).nth(1) and writer == store.nth(1) and store.nth(2) != []) {
          hear!(facts, store, ["Request", identity], "query-send", *out)
        } else { decline!(facts, store, job, *out) } }"""),
    ("sendStep", '"Request"', """["Request", input] => { match [actor, signal] {
        ["agent", ["Step"]] => taskStep!(actor, signal, identity, facts, store, ["Question", input, identity], *out)
        _ => decline!(facts, store, job, *out) } }"""),
    ("bufferReply", "match", """match [actor, signal, job] {
        ["agent", ["Buffer", ref, "query-send"], ["Held", _, _, hold]] => {
          if (ref == hold and store.nth(3) != []) {
            out!("Buffered", facts, store, ["Buffered", [hold, identity, "query-send"], job],
                 ["Quiet"], [hold, identity, "query-send"])
          } else { decline!(facts, store, job, *out) } }
        ["agent", ["Resume", saved], ["Buffered", [_, input, "query-send"], []]] => {
          if (saved == job.nth(1) and facts.nth(1) == ["Turn", ["Rest"]] and facts.nth(4) == ["Ready"]) {
            hear!(facts, store, ["Request", input], "query-send", *out)
          } else { decline!(facts, store, job, *out) } }
        _ => bufferStep!(actor, signal, identity, facts, store, job, *out) }"""),
    ("hear", "rewrite", """rewrite!("agent", facts, ["Event", event], *answer) |
        for (@step <- answer) { out!("Hear", step.nth(1), store, job, ["Quiet"], []) }"""),
    ("entry", "sealPast", """if (kind == "Pause") {
        sealPast!(after, *actual.toString(), *sealed)
        } else { sealed!([after, details]) } |
        for (@records <- updated; @trail <- progress; @steps <- tracked; @saved <- sealed) {
          cell!(saved.nth(0), chosen, waiting, [records, trail, steps]) |
          reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": kind, "state": [saved.nth(0), chosen, waiting],
                  "effect": effect, "details": saved.nth(1)}) }"""),
    ("entry", '"Inspect"', """["RUN_ID", ["Inspect"]] => {
        for (@actor <- role) { for (@facts, @active, @pending, _ <<- cell) {
          if (actor == "runner") {
            reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "Observed", "state": [facts, active, pending],
                    "effect": ["Quiet"], "details": [*actual.toString()]}) }"""),
    # Check the two reads that corroborate the first Ask after Hear.
    ("entry", '"QueryAttempt"', """["RUN_ID", ["QueryAttempt"]] => {
        for (@actor <- role) { if (actor == "runner" or actor == "clientA" or actor == "clientB") {
          for (@facts, @store, @job, @decisions <<- cell & @index <<- archive) {
            new result in {
              confirmModel!(actor, facts, store, job, decisions.nth(0), index, height, *result) |
              for (@record <- result) {
                reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "QueryAttempt", "effect": ["Quiet"],
                        "details": [*actual.toString(), height, record]}) } } } }"""),
    ("queryAttempt", "match", """match pending {
        ["ModelJob", question, preferred, through, claim, recipe] => unpack!(question, [preferred, through, claim, recipe])
        _ => unpack!(pending, []) } |
        for (@job, @start <- unpack) { match [job, facts, store] {"""),
    ("queryAttempt", '"Adopted"', """match decisions.get(ticket) {
        [command, adoption, "Adopted", [previous, base], active] => {
          if (command == ["Decide", ticket, check, mode] and adoption == writer and
              active == [revision, writer] and revision == (previous + 1) and
              ((previous == 1 and base == origin) or (previous > 1 and base != origin))) {
            result!([base, ["AwaitAnswer", n, ["Context", store, job, facts.nth(3).nth(1)]]])
          } else { result!(["Incomplete"]) } }"""),
    ("queryAttempt", "wait", """for (@record <- result) { match record {
        [base, wait] => out!([start, base, wait])
        _ => out!(record) } }"""),
    ("entry", '"Decision"', """["RUN_ID", ["Decision", ticket]] => {
        for (@actor <- role) { if (actor == "runner") {
          for (_, _, _, @decisions <<- cell) { new found in {
            if (decisions.nth(0).contains(ticket)) { found!(decisions.nth(0).get(ticket)) }
            else { found!([]) } |
            for (@record <- found) {
              reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "Decision", "effect": ["Quiet"],
                      "details": [*actual.toString(), ticket, record]}) } } } }"""),
)


SPEND_OUTCOME_GUARDS = (
    ("entry", '"SpendOutcome"', """["RUN_ID", ["SpendOutcome"]] => {
        for (@actor <- role) { if (actor == "runner") {
        for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
        new result in { spendOutcome!(facts, store, job, journal, index, height, *result) |
        for (@record <- result) { reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "SpendOutcome",
        "effect": ["Quiet"], "details": [*actual.toString(), record]}) } } } } else {
        reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "Ignored", "effect": ["Quiet"], "details": []}) } } }"""),
    ("spendOutcome", "match", """match index {
        [count, [step, start], _, [event, 2, 2, grant, []]] => {
        if (count > 4 and grant == [step, start]) {
        new head in { lookupNote!(index, [], *head) | for (@slot <- head) { match slot {
        [[old, first], [_, _, _, [_, debit]]] => {
        if (old != step and first != start and debit == index.nth(3)) {
        new found in {
        spendPrior!(facts, store, job, journal, index, [count - 1, old, first], height, *found) |
        for (@pair <- found) { match pair {
        [[_, _, _, _, _, _, _, [kind, ask, [_, _, [_, winner, _], _], spent ...rest]], _] => {
        if ((kind == "Noted" or kind == "Reported") and grant == [ask, winner] and spent == debit) {
        out!(pair) } else { out!([]) } }
        _ => out!([]) } } } } else { out!([]) } }
        _ => out!([]) } } } } else { out!([]) } } _ => out!([]) }"""),
    ("releasePhase", "answeredAgain", """if (check) {
        answeredAgain!(facts, store, job, index, key, input, base, original, past, n, height, steps, *out)
        } else { out!(["Archived"]) }"""),
    ("answeredAgain", "readDelivery", """readDelivery!(facts, store, job, index, [], height, *found) |
        for (@view <- found) { match view {
        [_, _, _, link, [step, ["ModelNote", [priority, through, [client, start, called], recipe],
         origin, context, ["send.0", "fixture", event, ask, number, repair, writer, value],
         prediction, noted], delivery, [["HTTP", "200", prefix, winner, first, tail], debit]], status] => {
        if (link == previous and origin == base and store == original and
            context == ["Context", original, ["Question", input, step], past] and
            event == input and ask == step and number == ["Number", (n + 1)] and
            repair == store.nth(1) and start == winner and index.nth(1) == [step, start] and
            debit == [input, 2, 2, [step, start], []] and debit == index.nth(3) and
            facts.nth(0) == "State" and facts.nth(3).nth(0) == "Past" and
            not (noted < called) and not (height < noted)) {
        new checked in {
        afterDelivery!(facts, job, status, steps, delivery, past, n, noted, height, *checked) |
        for (@valid <- checked) { if (valid) {
        out!(["Noted", step, [priority, through, [client, start, called], recipe], debit,
              ["send.0", "fixture", event, ask, number, repair, writer, value], prediction,
              noted, ["HTTP", "200", prefix, winner, first, tail], delivery, steps])
        } else { out!([]) } }"""),
)


SPEND_PAGE_GUARDS = (
    ("entry", '"SpendPage"', """["RUN_ID", ["SpendPage", pin, page]] => {
        for (@actor <- role) { if (actor == "runner") {
        for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
        new result in { spendPage!(facts, store, job, journal, index, pin, page, height, *result)"""),
    ("spendPage", "match", """match [facts.nth(4), job] {
        [["Model", number], ["ModelJob", ["Question", input, step], "clientA", _, [], recipe]] => {
        if (pin == [number, input, step, [store.nth(1), recipe]]) {
        new loaded in { match page {
        ["RepairPage", cursor, target] => repairPage!(facts.nth(3).nth(1), index, journal.nth(0), cursor, target,
            height, facts, store, job, journal.nth(2), *loaded)
        ["PastPair", target] => pastPair!(index, target, height, *loaded)
        ["PastPage", cursor] => readPage!(facts.nth(3).nth(1), cursor, *loaded)
        _ => loaded!([]) } | for (@value <- loaded) { out!([number, step] ++ value) }
        } } else { out!([]) } } _ => out!([]) }"""),
)

SPEND_CONFIRMATION_ENTRY = (
    ("entry", '"SpendConfirmation"', """["SpendConfirmation"]] => { for (@actor <- role) { if (actor == "runner") {
        for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
        new result in { spendConfirmation!(facts, store, job, journal, index, height, *result)"""),
)
SPEND_CONFIRMATION_BODY = (
    ("spendConfirmation", "readClaim", """match [job, index] {
        [["ModelJob", ["Question", input, step], "clientA", _, [_, start, _], _],
         [count, [old, first], _, debit]] => {
        if (count > 5 and old != step and first != start and debit == [input, 1, 2, [step, start], []]) {
        new live, loaded in {
        readClaim!(facts, store, job, journal.nth(0), index, step, height, *live) |
        lookupNote!(index, [], *loaded) | for (@claim <- live; @slot <- loaded) { match [claim, slot] {
        [["Unreported", _, _, _, _, [_, base, ["AwaitAnswer", ["Number", n],
          ["Context", [4, _, _, _, _], _, [["User", "query-send"], ["Checkpoint", page, _, _]]]]]],
         [_, [ask, ["ModelNote", [_, _, [_, won, _], _], origin, ["Context", original, _, _],
          ["send.0", "fixture", source, ref, ["Number", answered], _, note, _], _, _],
          ["helper", winner, _], [_, spent]]]] => {
        if (n == (page + count + 10) and n == (answered + 2) and input != source and
            old == ask and old == ref and first == won and origin == base and original == store and
            spent == [source, 2, 2, [old, first], []]) {
        for (@saved <<- @[*confirmations, note, winner]) { match saved {
            ["Did", "send.0", ["OwnerConfirmed", accepted, hold, owner]] => {
            if (accepted == ["Accepted", "RUN_ID", slot.nth(1).nth(1).nth(4), winner]) {
            out!([claim, slot, ["OwnerConfirmed", winner, hold, owner]])
            } else { out!([]) } } _ => out!([]) } } } else { out!([]) }
        } _ => out!([]) } } } } else { out!([]) } } _ => out!([]) }"""),
)

# Before requires the exact head. Continue uses the same pinned debit
# after a later append. In both cases the caller needs the actual reply.
SPEND_HISTORY_ROUTE = """["ReleaseHistory", %s]] => { for (@actor <- role) {
    if (actor == "runner") { for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
    new result in { releaseBefore!(facts, store, job, index, %s, height, journal.nth(2), *result) |
    for (@record <- result) {
    reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "ReleaseHistory", "effect": ["Quiet"],
            "details": [*actual.toString(), record]}) } } } } else {
    reply!({HEIGHT_FIELD "run": "RUN_ID", "kind": "Ignored", "effect": ["Quiet"], "details": []}) } } }"""

SPEND_GUARDS = (
    ("entry", '"SpendPast"', """["SpendPast"]] => { for (@actor <- role) { if (actor == "runner") {
        for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
        new result in { spendPast!(facts, store, job, journal, index, height, *result)"""),
    ("spendPast", "queryAttempt", """queryAttempt!(facts, store, job, journal.nth(0), *live) |
        for (@attempt <- live) { match [attempt, journal.nth(2), index] {
        [[["clientA", through, [], _], base, ["AwaitAnswer", ["Number", n],
        ["Context", [4, repair, _, _, _], ["Question", input, step], [["User", "query-send"], cursor]]]],
        ["ModelAsk", writer, at, ["Request", event], active, counter], [count, [ask, start], _, [source, 2, 2, key, []]]] => {
        if (input == event and input != source and step == writer and active == repair and
            counter == ["At", ["Number", n]] and through == (at + 4) and not (at > height) and
            count > 5 and key == [ask, start]) { new loaded, found in {
        readPage!(facts.nth(3).nth(1), cursor, *loaded) | lookupNote!(index, [], *found) |
        for (@page <- loaded; @slot <- found) { match [page, slot] {"""),
    ("spendPast", CONFIRMATION, """match [page, slot] {
        [[["Checkpoint", position, total, _],
          [["Rested"], ["Did", "send.0", ["OwnerConfirmed", accepted, hold, owner]],
           ["Did", "open_tasks", result], ["User", "query-send"], ["Checkpoint", prior, size, _]]],
         [[old, first], [_, ["ModelNote", _, origin, ["Context", original, _, past],
           ["send.0", "fixture", _, _, ["Number", answered], _, note, value], _, _],
           ["helper", winner, sent], [_, debit]]]] => {
        if (position == (prior + 1) and total == (size + 4) and not (position > count) and
        n == (position + count + 10) and n == (answered + 2) and not (sent > at) and
        origin == base and original == store and result == value and debit == index.nth(3) and
        past == [["User", "query-send"], page.nth(1).nth(4)] and
        accepted == ["Accepted", "RUN_ID", slot.nth(1).nth(1).nth(4), winner]) {
        new previous, joined in { resolvedNote!(facts, store, job, index, [count - 1, old, first],
        height, journal.nth(2), *previous) | for (@saved <<- @[*confirmations, note, winner]) {
        for (@release <- previous) { if (saved == page.nth(1).nth(1)) {
        archivedPair!(release, [height, [count, ask, start], count, slot.nth(0),
            slot.nth(1), ["OwnerConfirmed", winner, hold, owner]], *joined)
        } else { joined!([]) } } } | for (@pair <- joined) {
        if (pair == []) { out!([]) } else { out!([attempt, page, pair]) }"""),
    # ModelClaim brackets recovery of a saved answer. A recorded Note
    # or a hold must never be presented as the original live debit.
    ("entry", "readOutcome", """["ModelClaim", target]] => { for (@actor <- role) {
        if (actor == "runner") { for (@facts, @store, @job, @decisions <<- cell & @index <<- archive) {
        new result in { readOutcome!(facts, store, job, decisions.nth(0), index, target, height, *result)"""),
    ("readOutcome", "readClaim", """readClaim!(facts, store, job, decisions, index, target, height, *found) |
        for (@view <- found) { match job {
        ["Reported", input, ask, start, report, lost, ["NoReply"], assignment, late] =>"""),
    ("readOutcome", '"Held"', """if (target == ask and step == ask and winner == start and
        question == ["Question", input, ask] and assignment == [client, through, recipe] and
        writer == report and at == lost and index.nth(1) == [ask, start] and debit == index.nth(3)) {
        out!(["Held", report, lost, view, late]) } else { out!([]) }
        } _ => out!([]) } } } } _ => out!(view)"""),
    ("readClaim", "archived", """new archived in { match [index.nth(1), job, index.nth(3)] {
        [[step, _], ["ModelJob", _, _, _, [_, _, _], _], [_, 2, _, _, _]] => archived!(false, step == target)
        [[step, _], _, _] => archived!(step == target, false)
        _ => archived!(false, false) } | for (@saved, @predecessor <- archived) { if (saved)"""),
    ("readClaim", "queryAttempt", """match [job, index.nth(3)] {
        [["ModelJob", ["Question", input, ask], _, _, [_, start, _], _], [event, _, _, grant, _]] => {
        if ((ask == target or predecessor) and event == input and grant == [ask, start]) {
        new live in { queryAttempt!(facts, store, job, decisions, *live) |
        for (@record <- live) { match record { [_, _, _] =>
        linkClaim!(index, index.nth(0), index.nth(1), index.nth(3),
            ["Unreported", height, index.nth(0), index.nth(1), index.nth(3), record], *out)
        _ => out!([]) } } } } else { out!([]) }"""),
    ("linkClaim", "match", """match debit { [_, 1, 2, _, []] => out!(current)"""),
    ("entry", '"ModelHistory"', """["ModelHistory", target]] => { for (@actor <- role) {
        if (actor == "runner") { for (@index <<- archive) { new result in { new loaded in {
        lookupNote!(index, target, *loaded) | for (@entry <- loaded) { match entry {
        [previous, [ref, record, delivery, body]] => result!([height, target, index.nth(0), previous, entry.nth(1)])"""),
    ("entry", '"ReleaseHistory"', """["ReleaseHistory", target]] => { for (@actor <- role) {
        if (actor == "runner") { for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
        new result in { resolvedNote!(facts, store, job, index, target, height, journal.nth(2), *result)"""),
    ("entry", '"Before"', SPEND_HISTORY_ROUTE % ('"Before", anchor', "anchor, 0, false")),
    ("entry", '"Continue"', SPEND_HISTORY_ROUTE % ('"Continue", minimum, cursor', "cursor, minimum, true")),
    ("releaseBefore", "lookupNote", """match [index, target, minimum] {
        [[count, [ask, grant], _, _], [Int, String, String], Int] => { new head, checked in {
        if (target.nth(0) > 2 and ((again and target.nth(0) < minimum and not (minimum > count)) or
            (again == false and target == [count, ask, grant]))) {
        lookupNote!(index, target, *head) } else { head!([]) } |
        for (@entry <- head) { match entry {
        [[nextStep, first], [step, ["ModelNote", [_, through, [_, start, called], _], base,
          ["Context", original, ["Question", event, writer], past], [_, _, _, _, number, _, _, _], _, at], _,
          [["HTTP", "200", _, winner, _, _], debit]]] => {
        if (writer == step and target.nth(2) == start and start == winner and
            not (height < at) and not (at < called)) {
        if (debit == [event, 1, 2, [step, start], []]) { checked!([nextStep, first, called]) }"""),
    ("releaseBefore", "priorDelivery", """for (@link <- checked) { match link {
        [nextStep, first, called] =>
        priorDelivery!(facts, store, job, index, target.nth(0) - 1, nextStep, first, called, height, steps, [], *out)"""),
    ("priorDelivery", "archivedPair", """if (step == writer and step == ask and start == grant and start == winner and
        send == sender and not (noted < called) and not (sent < noted) and not (until < sent)) {
        if (debit == [input, 2, 2, [step, start], []]) { new prior, checked in {
        resolvedNote!(facts, store, job, index, [position - 1, old, first], height, steps, *prior) |
        for (@release <- prior) { archivedPair!(release, delivery, *checked) } |
        for (@pair <- checked) { if (pair == [] or path == []) { out!(pair) }"""),
    ("archivedPair", "if", """if (slot == (position + 1) and link == [ask, original] and
        step == writer and grant == start and start == winner and base == origin and
        context == ["Context", repair, ["Question", input, step], past] and event == input and
        question == step and number == ["Number", (n + 1)] and revision == repair.nth(1) and
        debit == [input, 2, 2, [step, start], []] and send == sender and
        not (noted < called) and not (sent < noted) and not (height < sent)) {
        out!([height, release.nth(1), count, previous, release.nth(4), decision, late,
        ["Archived", step, [priority, through, [client, start, called], recipe], debit,
        ["send.0", "fixture", event, question, number, revision, note, value], prediction, noted,
        ["HTTP", "200", prefix, winner, head, tail], ["helper", send, sent], delivery.nth(5)]])"""),
    ("resolvedNote", "lookupNote", """lookupNote!(index, target, *found) |
        for (@entry <- found) { match [target, entry] { [[position, step, key], [previous, [ask, ["ModelReport",
        [[_, through, [client, start, _], recipe], base, ["AwaitAnswer", ["Number", n],
        ["Context", original, ["Question", input, question], past]]], report, lost], [], [["NoReply"], debit]]]] => {
        if (key == start and step == ask and question == ask and
            debit == [input, 1, 2, [ask, start], []] and index.nth(2).contains(start)) {
        match index.nth(2).get(start) { ["Superseded", [owner, at, command], late, assignment] => {
        if (command == ["SupersedeModel", ["Number", n], input, ask, original.nth(1), start, report, "owner"] and
            assignment == [client, through, recipe] and not (at < lost) and not (height < at)) {
        new phase in { releasePhase!(facts, store, job, index, index.nth(0) - position, base,
            original, past, n, [ask, start], input, report, owner, height, steps, *phase) |
        for (@current <- phase) { if (current == []) { out!([]) } else {
            out!([height, target, index.nth(0), previous, entry.nth(1), [owner, at, command], late, current])"""),
    ("releasePhase", "readSuccessor", """[0, ["ModelJob" ...rest]] => {
        if (index.nth(1) == key and store == original and facts.nth(3) == ["Past", past] and
            facts.nth(4) == ["Model", ["Number", (n + 1)]]) {
        readSuccessor!(input, [input, 1, 2, key, []], index.nth(3), job, *out) } else { out!([]) }"""),
    ("readSuccessor", "expected", """new expected in { match claim {
        [] => expected!(debit) [_, winner, _] => expected!([input, 2, 2, [step, winner], []])
        _ => expected!([]) } | for (@spent <- expected) {
        if (event == input and spent != [] and spent == budget) {
        out!(["Ask", step, [priority, through, claim, recipe], budget]) } else { out!([]) }"""),
    ("entry", '"ModelAsk"', """match [kind, waiting] { ["Ask", ["ModelJob" ...rest]] =>
        tracked!(["ModelAsk", *actual.toString(), height, job, store.nth(1), facts.nth(2)])
        _ => trackDelivery!(decisions.nth(2), kind, *actual.toString(), height, *tracked)"""),
    ("entry", "checkSpend", """[_, ["StartModel", _, _, _, _]] => { new ready in {
        checkSpend!(facts, store, job, decisions, height, *ready) | for (@valid <- ready) {
        if (valid) { govern!(actor, signal, *actual.toString(), facts, store, job, height, *result) }
        else { decline!(facts, store, job, *result) }"""),
    ("checkSpend", "queryAttempt", """queryAttempt!(facts, store, job, journal.nth(0), *live) |
        for (@attempt <- live) { for (@index <<- archive) { match [attempt, journal.nth(2)] {
        [[[_, through, [], _], _, ["AwaitAnswer", number, ["Context", _, ["Question", input, step], _]]],
         ["ModelAsk", writer, at, prior, repair, counter]] => {
        if (writer == step and (at + 4) == through and not (at > height) and
            repair == store.nth(1) and counter == ["At", number]) { match prior {"""),
    ("checkSpend", '"Released"', """["Released", event, ask, start, report, owner] => {
        if (event == input and ask != step and index.nth(1) == [ask, start] and
            index.nth(3) == [input, 1, 2, [ask, start], []] and index.nth(2).contains(start)) {
        match index.nth(2).get(start) { ["Superseded", [decision, closed,
            ["SupersedeModel", ["Number", n], source, old, base, first, lost, "owner"]], _, _] =>
        out!(decision == owner and not (closed > at) and number == ["Number", (n + 1)] and
             source == input and old == ask and base == repair and first == start and lost == report)
        _ => out!(false) } } else { out!(false) }"""),
)


class Processes:
    def __init__(self, source):
        self.tokens = [s for s in TOKEN.findall(source) if not s.startswith("//")]
        self.signatures = {}
        self.assumptions = set()
        self.calls = TopologicalSorter()
        self.auth = {"*actual==*reply", "pk.bytesToHex()", "envelope"}

    def check_values(self, channel, args, *, delivery):
        """Check the fields used by matches without defaults, under the original bindings."""
        if channel == "cell" and len(args) == STORES["cell"]:
            if delivery:
                require(args in (["facts", "store", "waiting", "decisions"], ["facts", "store", "job", "decisions"]),
                        "unexpected delivery store")
            else:
                require(args[1] == "chosen", "unexpected successor store")
        elif channel == "archive" and "writeNote" in self.signatures:
            value, writes = args[0], INDEX_WRITES
            if "reserveModel" in self.signatures:
                writes = SEND_WRITES if self.sealed_sends else POSITION_WRITES
                value = re.sub(r"spent\+1,[1-9][0-9]*,", "spent+1,LIMIT,", value)
                if self.name == "reserveModel" and "spendRoute" in self.signatures:
                    writes = {("reserveModel", "index"), ("reserveModel",
                        '[index.nth(0),index.nth(1),index.nth(2).set("Route",details),'
                        '[input,spent+1,LIMIT,[ask,details.nth(0)],summary]]')}
                if "resolvedNote" in self.signatures and self.name == "putResolution":
                    # A resolution may add evidence by Start, never move
                    # the head or reclaim a unit from the allowance.
                    writes = {("putResolution",
                               "[index.nth(0),index.nth(1),index.nth(2).set(start,outcome),index.nth(3)]")}
            require(("startDelivery" if delivery else self.name, value) in writes, "unexpected Note index write")
        elif channel == "peekNote":
            field = "index" if self.sealed_sends else "index.nth(2)"
            params = (["[position]", "key", field] if "reserveModel" in self.signatures
                      else ["pair", "delivery"])
            require(self.name == "lookupNote" and args[:-1] == params, "unindexed Note peek")
        elif channel == "readRecorded":
            target = {"priorDelivery": "[position,step,start]", "pastPair": "[position-1,old,grant]",
                      "repairLink": "[position-1,old,grant]"}
            require(self.name in target and args == ["index", target[self.name], "height", "*found"],
                    "unexpected historical confirmation lookup")
        elif channel in self.signatures:
            for param, value in zip(self.signatures[channel], args):
                if param == "@store":
                    # Sealed projections replay the grant with its pre-rollback store.
                    sealed = (self.name, channel) in (
                        ("routeClosed", "routeGrant"), ("routeArchive", "routeWinner"),
                        ("routePause52", "routeReservation"), ("routePause54", "routeStart53"),
                        ("routePause56", "routeStart55"), ("routePause58", "routeStart57"),
                        ("routePause60", "routeStart59"), ("routePause62", "routeStart61"),
                        ("routePause64", "routeStart63"), ("routePause66", "routeStart65"),
                        ("routePause68", "routeStart67"))
                    expected = "original" if sealed else "store"
                    require(value == expected or (self.name == "taskStep" and (channel, value) in STORE_WRITES),
                            f"unexpected store for {channel}")
                elif param == "@index" and "reserveModel" in self.signatures:
                    # A delayed answer checks the prefix ending just before
                    # its NoReply. No caller can enlarge the snapshot.
                    # After Start, replay the open Ask with the head's
                    # archived debit. Count, key and map stay identical.
                    # A first outcome has sealed the preceding helper.
                    # Restore it only for replay on the shorter prefix.
                    expected = {
                        # Undo only the observed helper claim for the private offer check.
                        ("routeHelper", "routeAnswer"):
                            '[count,index.nth(1),index.nth(2).set("Send",[]),index.nth(3)]',
                        ("routeAfter", "routeOutcome"): '[count,[step,start],records.set("Send",[]),debit]',
                        ("outcomePrefix", "routeStarted"):
                            '[index.nth(0)-1,[old,first],index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("resolveStep", "readDebit"): "[index.nth(0)-1,previous,index.nth(2),debit]",
                        ("routeStarted", "routeAsked"): "[index.nth(0),index.nth(1),index.nth(2),spent]",
                        ("routeStart69", "routePause68"):
                            '[index.nth(0),index.nth(1),index.nth(2).set("Route",old),spent]',
                        ("routeStart67", "routePause66"):
                            '[index.nth(0),index.nth(1),index.nth(2).set("Route",old),spent]',
                        ("routeStart65", "routePause64"):
                            '[index.nth(0),index.nth(1),index.nth(2).set("Route",old),spent]',
                        ("routeStart63", "routePause62"):
                            '[index.nth(0),index.nth(1),index.nth(2).set("Route",old),spent]',
                        ("routeStart61", "routePause60"):
                            '[index.nth(0),index.nth(1),index.nth(2).set("Route",old),spent]',
                        ("routeStart59", "routePause58"):
                            '[index.nth(0),index.nth(1),index.nth(2).set("Route",old),spent]',
                        ("routeStart57", "routePause56"):
                            '[index.nth(0),index.nth(1),index.nth(2).set("Route",old),spent]',
                        ("routeStart55", "routePause54"):
                            '[index.nth(0),index.nth(1),index.nth(2).set("Route",old),spent]',
                        ("routeStart53", "routePause52"):
                            '[index.nth(0),index.nth(1),index.nth(2).set("Route",old),spent]',
                        ("routeReservation", "routeArchive"):
                            '[index.nth(0),index.nth(1),index.nth(2).set("Route",old),spent]',
                        ("routeWinner", "routeClosed"):
                            '[index.nth(0),index.nth(1),index.nth(2).set("Route",old),spent]',
                        ("routePause68", "routeStart67"):
                            '[position,link,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routePause66", "routeStart65"):
                            '[position,link,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routePause64", "routeStart63"):
                            '[position,link,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routePause62", "routeStart61"):
                            '[position,link,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routePause60", "routeStart59"):
                            '[position,link,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routePause58", "routeStart57"):
                            '[position,link,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routePause56", "routeStart55"):
                            '[position,link,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routePause54", "routeStart53"):
                            '[position,link,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routePause52", "routeReservation"):
                            '[position,link,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeArchive", "routeWinner"):
                            '[position,link,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeClosed", "routeGrant"):
                            '[position,link,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeSend69", "routeStart69"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeSend67", "routeStart67"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeSend65", "routeStart65"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeSend63", "routeStart63"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeSend61", "routeStart61"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeSend59", "routeStart59"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeSend57", "routeStart57"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeSend55", "routeStart55"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeSend53", "routeStart53"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeSend", "routeReservation"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeTransit", "routeWinner"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeReceipt", "routeGrant"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeResult69", "routeStart69"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeResult67", "routeStart67"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeResult65", "routeStart65"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeResult63", "routeStart63"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeResult61", "routeStart61"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeResult59", "routeStart59"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeResult57", "routeStart57"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeResult55", "routeStart55"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeResult53", "routeStart53"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeObservation", "routeReservation"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeSnapshot", "routeWinner"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeResult", "routeGrant"):
                            '[position,previous,index.nth(2).set("Send",slot.nth(1).nth(2)),debit]',
                        ("routeGrant", "routeInput"): "[index.nth(0),index.nth(1),index.nth(2),spent]",
                    }.get((self.name, channel), "index")
                    require(value == expected, f"unexpected Note index for {channel}")
                elif param == "@rows":
                    require(value == ("tail" if channel == self.name else "rows"), f"unexpected rows for {channel}")
                elif param == "@tests":
                    expected = 'tail' if channel == self.name else '[["open","Yes"],["done","No"],["waiting",want]]'
                    require(value == expected, "unexpected test pairs")
        elif len(args) == 6:
            # Includes the Recalled result built in entry without a govern call.
            require(args[2] in ("store", "chosen") or
                    (self.name == "taskStep" and (channel, args[2]) in STORE_WRITES), "unexpected result store")

    def take(self, expected=None):
        require(self.pos < len(self.tokens), "unexpected end of process")
        token = self.tokens[self.pos]
        self.pos += 1
        require(expected is None or token == expected, f"expected {expected}, found {token}")
        return token

    def until(self, stop):
        """Read one expression or pattern, ignoring nested delimiters and quoted text."""
        start = self.pos
        stack = []
        while stack or self.tokens[self.pos] not in stop:
            token = self.take()
            require(token not in ("!", "Nil", "contract", "for", "new", "match", "if"),
                    f"unexpected process in value near {token}")
            if token in CLOSE:
                stack.append(CLOSE[token])
            elif token in CLOSE.values():
                require(stack and stack.pop() == token, "unbalanced delimiters")
        return "".join(self.tokens[start:self.pos])

    def arguments(self, end):
        values = []
        while True:
            arg = self.until((",", end))
            require(arg, "empty argument")
            values.append(arg)
            if self.take() == end:
                return values

    def check(self):
        # All contracts in this kernel are top-level siblings. Collect their
        # signatures first, so a call can also target a later definition.
        bodies = {}
        for index, token in enumerate(self.tokens):
            if token != "contract":
                continue
            self.pos = index + 1
            name = self.take()
            self.take("(")
            args = self.arguments(")")
            self.take("=")
            require(name not in bodies and args[-1] == ("reply" if name == "entry" else "out")
                    and all(re.fullmatch(r"@\w+", a) for a in args[:-1]), f"unexpected signature of {name}")
            self.signatures[name] = args
            bodies[name] = self.pos
        require("entry" in bodies and "govern" in bodies, "missing controller")
        paged = "spendPage" in bodies
        interrupted = "spendInterrupted" in bodies
        recheck = "spendRecheck" in bodies
        outcome = "spendOutcome" in bodies
        routed = "spendRoute" in bodies
        historical = "routeHistory" in bodies
        fresh = "routeFresh" in bodies
        claimed = "routeClaim" in bodies
        offered = "routeOffer" in bodies
        held = "routeHold" in bodies
        decision = "routeDecision" in bodies
        restart = "routeRestart" in bodies
        require(restart == ("reportRoute" in bodies) and (not restart or decision),
                "route restart needs both reservations and the shared pair lookup")
        paired = "routePair" in bodies
        paused = "routePaused" in bodies
        heard = "routeHeard" in bodies
        asked = "routeAsked" in bodies
        started = "routeStarted" in bodies
        routed_outcome = "routeOutcome" in bodies
        after = "routeAfter" in bodies
        sealed = "routeSealed" in bodies
        following = "routeNext" in bodies
        local_step = "routeStep" in bodies
        route_input = "routeInput" in bodies
        receipt = "routeReceipt" in bodies
        local_ask = "routeFollowing" in bodies
        archive = "routeArchive" in bodies
        opening = "routeOpening" in bodies
        reservation = "routeReservation" in bodies
        observation = "routeObservation" in bodies
        send = "routeSend" in bodies
        ask52 = "routeAsk52" in bodies
        pause52 = "routePause52" in bodies
        input53 = "routeInput53" in bodies
        start53 = "routeStart53" in bodies
        result53 = "routeResult53" in bodies
        send53 = "routeSend53" in bodies
        ask54 = "routeAsk54" in bodies
        pause54 = "routePause54" in bodies
        input55 = "routeInput55" in bodies
        start55 = "routeStart55" in bodies
        result55 = "routeResult55" in bodies
        send55 = "routeSend55" in bodies
        ask56 = "routeAsk56" in bodies
        pause56 = "routePause56" in bodies
        input57 = "routeInput57" in bodies
        start57 = "routeStart57" in bodies
        result57 = "routeResult57" in bodies
        send57 = "routeSend57" in bodies
        ask58 = "routeAsk58" in bodies
        pause58 = "routePause58" in bodies
        input59 = "routeInput59" in bodies
        start59 = "routeStart59" in bodies
        result59 = "routeResult59" in bodies
        send59 = "routeSend59" in bodies
        ask60 = "routeAsk60" in bodies
        pause60 = "routePause60" in bodies
        input61 = "routeInput61" in bodies
        start61 = "routeStart61" in bodies
        result61 = "routeResult61" in bodies
        send61 = "routeSend61" in bodies
        ask62 = "routeAsk62" in bodies
        pause62 = "routePause62" in bodies
        input63 = "routeInput63" in bodies
        start63 = "routeStart63" in bodies
        result63 = "routeResult63" in bodies
        send63 = "routeSend63" in bodies
        ask64 = "routeAsk64" in bodies
        pause64 = "routePause64" in bodies
        input65 = "routeInput65" in bodies
        start65 = "routeStart65" in bodies
        result65 = "routeResult65" in bodies
        send65 = "routeSend65" in bodies
        ask66 = "routeAsk66" in bodies
        pause66 = "routePause66" in bodies
        input67 = "routeInput67" in bodies
        start67 = "routeStart67" in bodies
        result67 = "routeResult67" in bodies
        send67 = "routeSend67" in bodies
        ask68 = "routeAsk68" in bodies
        pause68 = "routePause68" in bodies
        input69 = "routeInput69" in bodies
        start69 = "routeStart69" in bodies
        result69 = "routeResult69" in bodies
        send69 = "routeSend69" in bodies
        ask70 = "routeAsk70" in bodies
        require(not ask70 or send69, "local Ask at 70 needs the confirmed delivery and twelve seals")
        require(not send69 or result69, "delivery at 69 needs the outcome and twelve seals")
        require(not result69 or start69, "outcome at 69 needs Start and twelve seals")
        require(not start69 or input69, "Start at 69 needs the input and twelve seals")
        require(not input69 or pause68, "input at 69 needs all twelve seals")
        require(not pause68 or ask68, "Pause 68 needs the local Ask and eleven seals")
        require(not ask68 or send67, "local Ask at 68 needs the confirmed delivery and eleven seals")
        require(not send67 or result67, "delivery at 67 needs the outcome and eleven seals")
        require(not result67 or start67, "outcome at 67 needs Start and eleven seals")
        require(not start67 or input67, "Start at 67 needs the input and eleven seals")
        require(not input67 or pause66, "input at 67 needs all eleven seals")
        require(not pause66 or ask66, "Pause 66 needs the local Ask and ten seals")
        require(not ask66 or send65, "local Ask at 66 needs the confirmed delivery and ten seals")
        require(not send65 or result65, "delivery at 65 needs the outcome and ten seals")
        require(not result65 or start65, "outcome at 65 needs Start and ten seals")
        require(not start65 or input65, "Start at 65 needs the input and ten seals")
        require(not input65 or pause64, "input at 65 needs all ten seals")
        require(not pause64 or ask64, "Pause 64 needs the local Ask and nine seals")
        require(not ask64 or send63, "local Ask at 64 needs the confirmed delivery and nine seals")
        require(not send63 or result63, "delivery at 63 needs the outcome and nine seals")
        require(not result63 or start63, "outcome at 63 needs Start and nine seals")
        require(not start63 or input63, "Start at 63 needs the input and nine seals")
        require(not input63 or pause62, "input at 63 needs all nine seals")
        require(not pause62 or ask62, "Pause 62 needs the local Ask and eight seals")
        require(not ask62 or send61, "local Ask at 62 needs the confirmed delivery and eight seals")
        require(not send61 or result61, "delivery at 61 needs the outcome and eight seals")
        require(not result61 or start61, "outcome at 61 needs Start and eight seals")
        require(not start61 or input61, "Start at 61 needs the input and eight seals")
        require(not input61 or pause60, "input at 61 needs all eight seals")
        require(not pause60 or ask60, "Pause 60 needs the local Ask and seven seals")
        require(not ask60 or send59, "local Ask at 60 needs the confirmed delivery and seven seals")
        require(not send59 or result59, "delivery at 59 needs the outcome and seven seals")
        require(not result59 or start59, "outcome at 59 needs Start and seven seals")
        require(not start59 or input59, "Start at 59 needs the input and seven seals")
        require(not input59 or pause58, "input at 59 needs all seven seals")
        require(not pause58 or ask58, "Pause 58 needs the local Ask and six seals")
        require(not ask58 or send57, "local Ask at 58 needs the confirmed delivery and six seals")
        require(not send57 or result57, "delivery at 57 needs the outcome and six seals")
        require(not result57 or start57, "outcome at 57 needs Start and six seals")
        require(not start57 or input57, "Start at 57 needs the input and six seals")
        require(not input57 or pause56, "input at 57 needs all six seals")
        require(not pause56 or ask56, "Pause 56 needs the local Ask and five seals")
        require(not ask56 or send55, "local Ask at 56 needs the confirmed delivery and five seals")
        require(not send55 or result55, "delivery at 55 needs the outcome and five seals")
        require(not result55 or start55, "outcome at 55 needs Start and five seals")
        require(not start55 or input55, "Start at 55 needs the input and five seals")
        require(not input55 or pause54, "input at 55 needs all five seals")
        require(not pause54 or ask54, "Pause 54 needs the local Ask and four seals")
        require(not ask54 or send53, "local Ask at 54 needs the confirmed delivery and four seals")
        require(not send53 or result53, "delivery at 53 needs the outcome and four seals")
        require(not result53 or start53, "outcome at 53 needs Start and four seals")
        require(not start53 or input53, "Start at 53 needs the input and four seals")
        require(not input53 or pause52, "input at 53 needs all four seals")
        require(not pause52 or ask52, "Pause 52 needs the local Ask and three seals")
        require(not ask52 or send, "local Ask at 52 needs the confirmed delivery and three seals")
        require(not send or observation, "delivery at 51 needs the outcome and three seals")
        require(not observation or reservation, "observation needs the reservation and three seals")
        require(not reservation or opening, "reservation needs the opening and archive readers")
        require(not opening or archive, "opening needs all three sealed turns")
        local = "routeLocal" in bodies
        require(not archive or local, "archive needs the local Ask and earlier seals")
        transit = "routeTransit" in bodies
        require(not local or transit, "local Ask at 50 needs the confirmed delivery and both seals")
        snapshot = "routeSnapshot" in bodies
        require(not transit or snapshot, "delivery after 49 needs the extended history")
        winner = "routeWinner" in bodies
        require(not snapshot or winner, "snapshot needs the winner and both seals")
        intake = "routeIntake" in bodies
        require(not winner or intake, "winner needs the input and sealed turn readers")
        closed = "routeClosed" in bodies
        require(not intake or closed, "new input needs the preceding closed turn")
        require(not closed or local_ask, "closed turn needs the following Ask and journal")
        require(not local_ask or receipt, "local Ask needs the delivery and input replay")
        result = "routeResult" in bodies
        require(not receipt or result, "delivery needs the outcome and grant readers")
        grant = "routeGrant" in bodies
        require(not result or grant, "result needs the private grant replay")
        require(not grant or route_input, "grant needs the input projection")
        change = "routeChange" in bodies
        require(not route_input or (change and asked), "input needs the change reader and Ask projection")
        rest = "routeRest" in bodies
        require(not change or rest, "change needs the Rest reader")
        require(not rest or local_step, "Rest needs the sealed history and Step reader")
        helper = "routeHelper" in bodies
        require(not local_step or helper, "local Step needs the confirmed delivery replay")
        answered = "routeAnswer" in bodies
        require(not helper or (answered and "readDelivery" in bodies), "helper needs the answer and delivery readers")
        require(not answered or (following and offered), "answer needs the live offer and sealed prefix")
        require(not following or (sealed and restart), "next grant needs the sealed turn and reservation check")
        require(not sealed or (paused and historical), "sealed read needs the tool replay and historical route")
        require(not after or (routed_outcome and decision), "missing outcome or release check after the first debit")
        require(routed_outcome == ("outcomePrefix" in bodies) and (not routed_outcome or (started and held)),
                "outcome read requires the started replay and both live outcomes")
        require(not started or (asked and claimed), "started read needs the open Ask and claim checks")
        require(asked == ("beforeAsk" in bodies) and (not asked or heard),
                "asked read requires the heard replay and buffer projection")
        require(heard == ("heardBuffer" in bodies) and (not heard or paused),
                "heard read requires the paused pair and buffer check")
        require(paused == ("replayPaused" in bodies) and (not paused or paired),
                "paused read requires the archived pair and private replay")
        released = "routeRelease" in bodies
        walk = "routeWalk" in bodies
        if (historical or fresh or claimed or offered or held or decision or paired or released or walk
                or ROUTE in self.tokens):
            require(decision == ("withPrior" in bodies) and (not decision or held),
                    "route decision needs the shared pair lookup and routed hold")
            require(not held or (offered and "priorDelivery" in bodies), "route hold needs the prior turn")
            require(not offered or (claimed and "repairLink" in bodies), "route offer needs the live repair head")
            require(not claimed or (fresh and "spendConfirmation" in bodies and "spendPrior" in bodies),
                    "route claim needs both confirmed turns")
            require(not walk or released, "route walk needs release comparison")
            require(routed and historical and "routes" in self.tokens[:self.tokens.index("in")]
                    and SEND in self.tokens and self.tokens.count(ROUTE) == 2 + paired + released + held + decision + restart
                    and self.tokens.count("routeHistory") == 3 + paired + offered + sealed
                    and self.signatures["routeHistory"] ==
                    ["@index", "@position", "@height", "out"], "unexpected route history")
        if (paged or interrupted or recheck or outcome or routed
                or {"checkSpend", "spendPast", "spendConfirmation", "spendPrior"} & bodies.keys()):
            require(self.tokens.count("checkSpend") == 3 and self.tokens.count("spendPast") == 3 + fresh
                    and "readRecorded" in bodies, "unexpected Spend routes")
            run = self.tokens[self.tokens.index('"Accepted"', bodies["readRecorded"]) + 2]
            guards = SPEND_GUARDS
            if paged:
                require(self.tokens.count("spendPage") == 3 and self.signatures["spendPage"] ==
                        ["@facts", "@store", "@job", "@journal", "@index", "@pin", "@page", "@height", "out"],
                        "unexpected Spend page route")
                guards += SPEND_PAGE_GUARDS
            if "spendPrior" in bodies:
                require(paged and self.tokens.count("spendPrior") == 3 + interrupted + outcome + paired + claimed
                        and self.signatures["spendPrior"] ==
                        ["@facts", "@store", "@job", "@journal", "@index", "@target", "@height", "out"],
                        "unexpected Spend prior route")
                guards += SPEND_PRIOR_GUARDS
                if not decision:
                    guards += SPEND_PRIOR_BODY
            if interrupted:
                require("spendPrior" in bodies and self.tokens.count("spendInterrupted") == 3 + routed and
                        self.signatures["spendInterrupted"] == self.signatures["spendPast"],
                        "unexpected interrupted Spend route")
                guards += SPEND_INTERRUPTED_GUARDS
            if recheck:
                require(interrupted and self.tokens.count("spendRecheck") == 3 and
                        self.signatures["spendRecheck"] == self.signatures["spendInterrupted"],
                        "unexpected Spend recheck route")
                guards += SPEND_RECHECK_GUARDS
            if outcome:
                require(recheck and self.tokens.count("spendOutcome") == 3 + routed and
                        self.signatures["spendOutcome"] == self.signatures["spendRecheck"],
                        "unexpected Spend outcome route")
                guards += SPEND_OUTCOME_GUARDS + SPEND_INTAKE_GUARDS
            if routed:
                require(outcome and self.tokens.count("spendRoute") == 3 and
                        self.signatures["spendRoute"] == self.signatures["spendOutcome"],
                        "unexpected route record reader")
                guards += SPEND_ROUTE_GUARDS
                if historical:
                    guards += ROUTE_HISTORY_GUARDS
                if fresh:
                    require(self.tokens.count("routeFresh") == 3 and
                            self.signatures["routeFresh"] == self.signatures["spendPast"],
                            "unexpected fresh route reader")
                    guards += (live_route_entry("RouteFresh", "routeFresh"),)
                    if not decision:
                        guards += ROUTE_FRESH_BODY
                if claimed:
                    require(self.tokens.count("routeClaim") == 3 and
                            self.signatures["routeClaim"] == self.signatures["spendPast"],
                            "unexpected route claim reader")
                    guards += ROUTE_CLAIM_GUARDS
                if offered:
                    require(self.tokens.count("routeOffer") == 3 + routed_outcome + answered and
                            self.signatures["routeOffer"] == self.signatures["spendPast"],
                            "unexpected route offer reader")
                    guards += ROUTE_OFFER_GUARDS
                if held:
                    require(self.tokens.count("routeHold") == 3 + routed_outcome and
                            self.signatures["routeHold"] == self.signatures["spendPast"],
                            "unexpected route hold reader")
                    guards += ROUTE_HOLD_GUARDS
                if decision:
                    require(self.tokens.count("routeDecision") == 3 + after and
                            self.signatures["routeDecision"] == self.signatures["spendPast"],
                            "unexpected route decision reader")
                    require(self.tokens.count("withPrior") == 5 + restart and self.signatures["withPrior"] ==
                            ["@facts", "@store", "@job", "@journal", "@index", "@release", "@height", "out"],
                            "unexpected shared prior lookup")
                    guards += ROUTE_DECISION_GUARDS
                if restart:
                    require(self.tokens.count("routeRestart") == 4 and
                            self.signatures["routeRestart"] == self.signatures["spendPrior"] and
                            self.tokens.count("reportRoute") == 4 + following and self.signatures["reportRoute"] ==
                            ["@pair", "@number", "@input", "@step", "@repair", "@fields", "out"],
                            "unexpected routed restart")
                    guards += ROUTE_RESTART_GUARDS
                if paired:
                    require(self.tokens.count("routePair") == 3 + paused and self.signatures["routePair"] ==
                            ["@facts", "@store", "@job", "@journal", "@index", "@position", "@height", "out"],
                            "unexpected route pair reader")
                    guards += ROUTE_PAIR_GUARDS
                if paused:
                    require(self.tokens.count("routePaused") == 3 + heard and
                            self.signatures["routePaused"] == self.signatures["spendPast"] and
                            self.tokens.count("replayPaused") == 3 + routed_outcome + sealed + answered
                            and self.signatures["replayPaused"] ==
                            ["@decisions", "@record", "out"],
                            "unexpected paused route reader")
                    guards += ROUTE_PAUSED_GUARDS
                if heard:
                    require(self.tokens.count("routeHeard") == 3 + asked and
                            self.signatures["routeHeard"] == self.signatures["spendPast"] and
                            self.tokens.count("heardBuffer") == 3 and self.signatures["heardBuffer"] ==
                            ["@trail", "@source", "@history", "@height", "out"],
                            "unexpected heard route reader")
                    guards += ROUTE_HEARD_GUARDS
                if asked:
                    require(self.tokens.count("routeAsked") == 3 + started and
                            self.signatures["routeAsked"] == self.signatures["spendPast"] and
                            self.tokens.count("beforeAsk") == 3 + route_input and self.signatures["beforeAsk"] ==
                            ["@trail", "@source", "@step", "@at", "out"],
                            "unexpected open Ask reader")
                    guards += ROUTE_ASKED_GUARDS
                if started:
                    require(self.tokens.count("routeStarted") == 3 + routed_outcome and
                            self.signatures["routeStarted"] == self.signatures["spendPast"],
                            "unexpected started route reader")
                    guards += ROUTE_STARTED_GUARDS
                if routed_outcome:
                    require(self.tokens.count("routeOutcome") == 3 + after and
                            self.signatures["routeOutcome"] == self.signatures["spendPast"] and
                            self.tokens.count("outcomePrefix") == 4 + after and self.signatures["outcomePrefix"] ==
                            ["@store", "@journal", "@index", "@height", "@head", "@frozen", "out"],
                            "unexpected routed outcome replay")
                    guards += ROUTE_OUTCOME_GUARDS
                if after:
                    require(self.tokens.count("routeAfter") == 3 and
                            self.signatures["routeAfter"] == self.signatures["spendPast"],
                            "unexpected reader after helper Start or release")
                    guards += ROUTE_AFTER_GUARDS
                if sealed:
                    require(self.tokens.count("routeSealed") == 3 + following + answered + rest + change and
                            self.signatures["routeSealed"] ==
                            ["@past", "@decisions", "@index", "@position", "@height", "out"],
                            "unexpected sealed route reader")
                    guards += ROUTE_SEALED_GUARDS
                if following:
                    require(self.tokens.count("routeNext") == 3 + change and
                            self.signatures["routeNext"] == self.signatures["spendPast"],
                            "unexpected reader for the next grant")
                    guards += ROUTE_NEXT_GUARDS
                if answered:
                    require(self.tokens.count("routeAnswer") == 3 + helper + change and
                            self.signatures["routeAnswer"] == self.signatures["spendPast"],
                            "unexpected reader for the offered answer")
                    guards += route_answer_guards()
                if helper:
                    helper_reads = (local_step + change + receipt + transit + send +
                                    send53 + send55 + send57 + send59 + send61 + send63 + send65 + send67 + send69)
                    require(self.tokens.count("routeHelper") == 3 + helper_reads and
                            self.signatures["routeHelper"] == self.signatures["spendPast"],
                            "unexpected helper reader")
                    guards += ROUTE_HELPER_GUARDS
                if local_step:
                    require(self.tokens.count("routeStep") == 3 + change and
                            self.signatures["routeStep"] == self.signatures["spendPast"],
                            "unexpected reader after the local Step")
                    guards += ROUTE_STEP_GUARDS
                if rest:
                    require(self.tokens.count("routeRest") == 3 + change + route_input and
                            self.signatures["routeRest"] == self.signatures["spendPast"],
                            "unexpected reader at Rest")
                    guards += ROUTE_REST_GUARDS
                if change:
                    outcomes = (result + snapshot + observation + result53 + result55 + result57 +
                                result59 + result61 + result63 + result65 + result67 + result69)
                    pauses = closed + archive + pause52 + pause54 + pause56 + pause58 + pause60 + pause62 + pause64 + pause66 + pause68
                    require(self.tokens.count("routeChange") == 3 + 3 * outcomes + pauses and
                            self.signatures["routeChange"] == self.signatures["spendPast"],
                            "unexpected reader for a later outcome")
                    guards += ROUTE_CHANGE_GUARDS
                if route_input:
                    uses = 3 + grant + intake + opening + input53 + input55 + input57 + input59 + input61 + input63 + input65 + input67 + input69
                    require(self.tokens.count("routeInput") == uses and
                            self.signatures["routeInput"] == self.signatures["spendPast"],
                            "unexpected input reader")
                    guards += ROUTE_INPUT_GUARDS
                if grant:
                    starts = start53 + start55 + start57 + start59 + start61 + start63 + start65 + start67 + start69
                    readers = result + receipt + closed + winner + reservation + starts
                    require(self.tokens.count("routeGrant") == 3 + readers and
                            self.signatures["routeGrant"] == self.signatures["spendPast"],
                            "unexpected grant reader")
                    guards += ROUTE_GRANT_GUARDS
                if result:
                    require(self.tokens.count("routeResult") == 3 and
                            self.signatures["routeResult"] == self.signatures["spendPast"],
                            "unexpected outcome and journal reader")
                    guards += route_result_guards()
                if receipt:
                    require(self.tokens.count("routeReceipt") == 3 + local_ask and
                            self.signatures["routeReceipt"] == self.signatures["spendPast"],
                            "unexpected delivery and journal reader")
                    guards += route_receipt_guards()
                if local_ask:
                    require(self.tokens.count("routeFollowing") == 3 and
                            self.signatures["routeFollowing"] == self.signatures["spendPast"],
                            "unexpected local Ask and journal reader")
                    guards += ROUTE_TRACK_FOLLOWING_GUARD + route_following_guards()
                if closed:
                    require(self.tokens.count("routeClosed") == 3 + intake + winner and
                            self.signatures["routeClosed"] == self.signatures["spendPast"],
                            "unexpected reader after Pause")
                    guards += ROUTE_TRACK_PAUSE_GUARD + route_closed_guards()
                if intake:
                    require(self.tokens.count("routeIntake") == 3 and
                            self.signatures["routeIntake"] == self.signatures["spendPast"],
                            "unexpected input and closed turn reader")
                    guards += route_intake_guards()
                if winner:
                    require(self.tokens.count("routeWinner") == 3 + snapshot + transit + archive and
                            self.signatures["routeWinner"] == self.signatures["spendPast"],
                            "unexpected winner and sealed turn reader")
                    guards += route_winner_guards()
                if snapshot:
                    require(self.tokens.count("routeSnapshot") == 3 and
                            self.signatures["routeSnapshot"] == self.signatures["spendPast"],
                            "unexpected outcome and sealed turn reader")
                    guards += route_result_guards(snapshot=True)
                if transit:
                    require(self.tokens.count("routeTransit") == 3 + local and
                            self.signatures["routeTransit"] == self.signatures["spendPast"],
                            "unexpected delivery and sealed turn reader")
                    guards += route_receipt_guards(transit=True)
                if local:
                    require(self.tokens.count("routeLocal") == 3 and
                            self.signatures["routeLocal"] == self.signatures["spendPast"],
                            "unexpected local Ask and sealed turn reader")
                    guards += route_following_guards(local=True)
                if archive:
                    require(self.tokens.count("routeArchive") == 3 + opening + reservation and
                            self.signatures["routeArchive"] == self.signatures["spendPast"],
                            "unexpected three-seal reader")
                    guards += route_closed_guards(archive=True)
                if opening:
                    require(self.tokens.count("routeOpening") == 3 and
                            self.signatures["routeOpening"] == self.signatures["spendPast"],
                            "unexpected input and three-seal reader")
                    guards += route_intake_guards(archive=True)
                if reservation:
                    require(self.tokens.count("routeReservation") == 3 + observation + send + pause52 and
                            self.signatures["routeReservation"] == self.signatures["spendPast"],
                            "unexpected grant and three-seal reader")
                    guards += route_winner_guards(archive=True)
                if observation:
                    require(self.tokens.count("routeObservation") == 3 and
                            self.signatures["routeObservation"] == self.signatures["spendPast"],
                            "unexpected outcome and three-seal reader")
                    guards += route_result_guards(archive=True)
                if send:
                    require(self.tokens.count("routeSend") == 3 + ask52 and
                            self.signatures["routeSend"] == self.signatures["spendPast"],
                            "unexpected delivery and three-seal reader")
                    guards += route_receipt_guards(archive=True)
                if ask52:
                    require(self.tokens.count("routeAsk52") == 3 and
                            self.signatures["routeAsk52"] == self.signatures["spendPast"],
                            "unexpected local Ask and three-seal reader")
                    guards += route_following_guards(archive=True)
                if pause52:
                    require(self.tokens.count("routePause52") == 3 + input53 + start53 and
                            self.signatures["routePause52"] == self.signatures["spendPast"],
                            "unexpected four-seal reader")
                    guards += route_closed_guards(pause52=True)
                if input53:
                    require(self.tokens.count("routeInput53") == 3 and
                            self.signatures["routeInput53"] == self.signatures["spendPast"],
                            "unexpected input and four-seal reader")
                    guards += route_intake_guards(pause_number=52)
                if start53:
                    require(self.tokens.count("routeStart53") == 3 + result53 + send53 + pause54 and
                            self.signatures["routeStart53"] == self.signatures["spendPast"],
                            "unexpected grant and four-seal reader")
                    guards += route_winner_guards(pause_number=52)
                if result53:
                    require(self.tokens.count("routeResult53") == 3 and
                            self.signatures["routeResult53"] == self.signatures["spendPast"],
                            "unexpected outcome and four-seal reader")
                    guards += route_result_guards(number=53)
                if send53:
                    require(self.tokens.count("routeSend53") == 3 + ask54 and
                            self.signatures["routeSend53"] == self.signatures["spendPast"],
                            "unexpected delivery and four-seal reader")
                    guards += route_receipt_guards(pause52=True)
                if ask54:
                    require(self.tokens.count("routeAsk54") == 3 and
                            self.signatures["routeAsk54"] == self.signatures["spendPast"],
                            "unexpected local Ask and four-seal reader")
                    guards += route_following_guards(pause52=True)
                if pause54:
                    require(self.tokens.count("routePause54") == 3 + input55 + start55 and
                            self.signatures["routePause54"] == self.signatures["spendPast"],
                            "unexpected five-seal reader")
                    guards += route_closed_guards(pause54=True)
                if input55:
                    require(self.tokens.count("routeInput55") == 3 and
                            self.signatures["routeInput55"] == self.signatures["spendPast"],
                            "unexpected input and five-seal reader")
                    guards += route_intake_guards(pause_number=54)
                if start55:
                    require(self.tokens.count("routeStart55") == 3 + result55 + send55 + pause56 and
                            self.signatures["routeStart55"] == self.signatures["spendPast"],
                            "unexpected grant and five-seal reader")
                    guards += route_winner_guards(pause_number=54)
                if result55:
                    require(self.tokens.count("routeResult55") == 3 and
                            self.signatures["routeResult55"] == self.signatures["spendPast"],
                            "unexpected outcome and five-seal reader")
                    guards += route_result_guards(number=55)
                if send55:
                    require(self.tokens.count("routeSend55") == 3 + ask56 and
                            self.signatures["routeSend55"] == self.signatures["spendPast"],
                            "unexpected delivery and five-seal reader")
                    guards += route_receipt_guards(pause54=True)
                if ask56:
                    require(self.tokens.count("routeAsk56") == 3 and
                            self.signatures["routeAsk56"] == self.signatures["spendPast"],
                            "unexpected local Ask and five-seal reader")
                    guards += route_following_guards(pause54=True)
                if pause56:
                    require(self.tokens.count("routePause56") == 3 + input57 + start57 and
                            self.signatures["routePause56"] == self.signatures["spendPast"],
                            "unexpected six-seal reader")
                    guards += route_closed_guards(pause56=True)
                if input57:
                    require(self.tokens.count("routeInput57") == 3 and
                            self.signatures["routeInput57"] == self.signatures["spendPast"],
                            "unexpected input and six-seal reader")
                    guards += route_intake_guards(pause_number=56)
                if start57:
                    require(self.tokens.count("routeStart57") == 3 + result57 + send57 + pause58 and
                            self.signatures["routeStart57"] == self.signatures["spendPast"],
                            "unexpected grant and six-seal reader")
                    guards += route_winner_guards(pause_number=56)
                if result57:
                    require(self.tokens.count("routeResult57") == 3 and
                            self.signatures["routeResult57"] == self.signatures["spendPast"],
                            "unexpected outcome and six-seal reader")
                    guards += route_result_guards(number=57)
                if send57:
                    require(self.tokens.count("routeSend57") == 3 + ask58 and
                            self.signatures["routeSend57"] == self.signatures["spendPast"],
                            "unexpected delivery and six-seal reader")
                    guards += route_receipt_guards(pause56=True)
                if ask58:
                    require(self.tokens.count("routeAsk58") == 3 and
                            self.signatures["routeAsk58"] == self.signatures["spendPast"],
                            "unexpected local Ask and six-seal reader")
                    guards += route_following_guards(pause56=True)
                if pause58:
                    require(self.tokens.count("routePause58") == 3 + input59 + start59 and
                            self.signatures["routePause58"] == self.signatures["spendPast"],
                            "unexpected seven-seal reader")
                    guards += route_closed_guards(pause58=True)
                if input59:
                    require(self.tokens.count("routeInput59") == 3 and
                            self.signatures["routeInput59"] == self.signatures["spendPast"],
                            "unexpected input and seven-seal reader")
                    guards += route_intake_guards(pause_number=58)
                if start59:
                    require(self.tokens.count("routeStart59") == 3 + result59 + send59 + pause60 and
                            self.signatures["routeStart59"] == self.signatures["spendPast"],
                            "unexpected grant and seven-seal reader")
                    guards += route_winner_guards(pause_number=58)
                if result59:
                    require(self.tokens.count("routeResult59") == 3 and
                            self.signatures["routeResult59"] == self.signatures["spendPast"],
                            "unexpected outcome and seven-seal reader")
                    guards += route_result_guards(number=59)
                if send59:
                    require(self.tokens.count("routeSend59") == 3 + ask60 and
                            self.signatures["routeSend59"] == self.signatures["spendPast"],
                            "unexpected delivery and seven-seal reader")
                    guards += route_receipt_guards(pause58=True)
                if ask60:
                    require(self.tokens.count("routeAsk60") == 3 and
                            self.signatures["routeAsk60"] == self.signatures["spendPast"],
                            "unexpected local Ask and seven-seal reader")
                    guards += route_following_guards(pause58=True)
                if pause60:
                    require(self.tokens.count("routePause60") == 3 + input61 + start61 and
                            self.signatures["routePause60"] == self.signatures["spendPast"],
                            "unexpected eight-seal reader")
                    guards += route_closed_guards(pause60=True)
                if input61:
                    require(self.tokens.count("routeInput61") == 3 and
                            self.signatures["routeInput61"] == self.signatures["spendPast"],
                            "unexpected input and eight-seal reader")
                    guards += route_intake_guards(pause_number=60)
                if start61:
                    require(self.tokens.count("routeStart61") == 3 + result61 + send61 + pause62 and
                            self.signatures["routeStart61"] == self.signatures["spendPast"],
                            "unexpected grant and eight-seal reader")
                    guards += route_winner_guards(pause_number=60)
                if result61:
                    require(self.tokens.count("routeResult61") == 3 and
                            self.signatures["routeResult61"] == self.signatures["spendPast"],
                            "unexpected outcome and eight-seal reader")
                    guards += route_result_guards(number=61)
                if send61:
                    require(self.tokens.count("routeSend61") == 3 + ask62 and
                            self.signatures["routeSend61"] == self.signatures["spendPast"],
                            "unexpected delivery and eight-seal reader")
                    guards += route_receipt_guards(pause60=True)
                if ask62:
                    require(self.tokens.count("routeAsk62") == 3 and
                            self.signatures["routeAsk62"] == self.signatures["spendPast"],
                            "unexpected local Ask and eight-seal reader")
                    guards += route_following_guards(pause60=True)
                if pause62:
                    require(self.tokens.count("routePause62") == 3 + input63 + start63 and
                            self.signatures["routePause62"] == self.signatures["spendPast"],
                            "unexpected nine-seal reader")
                    guards += route_closed_guards(pause62=True)
                if input63:
                    require(self.tokens.count("routeInput63") == 3 and
                            self.signatures["routeInput63"] == self.signatures["spendPast"],
                            "unexpected input and nine-seal reader")
                    guards += route_intake_guards(pause_number=62)
                if start63:
                    require(self.tokens.count("routeStart63") == 3 + result63 + send63 + pause64 and
                            self.signatures["routeStart63"] == self.signatures["spendPast"],
                            "unexpected grant and nine-seal reader")
                    guards += route_winner_guards(pause_number=62)
                if result63:
                    require(self.tokens.count("routeResult63") == 3 and
                            self.signatures["routeResult63"] == self.signatures["spendPast"],
                            "unexpected outcome and nine-seal reader")
                    guards += route_result_guards(number=63)
                if send63:
                    require(self.tokens.count("routeSend63") == 3 + ask64 and
                            self.signatures["routeSend63"] == self.signatures["spendPast"],
                            "unexpected delivery and nine-seal reader")
                    guards += route_receipt_guards(pause62=True)
                if ask64:
                    require(self.tokens.count("routeAsk64") == 3 and
                            self.signatures["routeAsk64"] == self.signatures["spendPast"],
                            "unexpected local Ask and nine-seal reader")
                    guards += route_following_guards(pause62=True)
                if pause64:
                    require(self.tokens.count("routePause64") == 3 + input65 + start65 and
                            self.signatures["routePause64"] == self.signatures["spendPast"],
                            "unexpected ten-seal reader")
                    guards += route_closed_guards(pause64=True)
                if input65:
                    require(self.tokens.count("routeInput65") == 3 and
                            self.signatures["routeInput65"] == self.signatures["spendPast"],
                            "unexpected input and ten-seal reader")
                    guards += route_intake_guards(pause_number=64)
                if start65:
                    require(self.tokens.count("routeStart65") == 3 + result65 + send65 + pause66 and
                            self.signatures["routeStart65"] == self.signatures["spendPast"],
                            "unexpected grant and ten-seal reader")
                    guards += route_winner_guards(pause_number=64)
                if result65:
                    require(self.tokens.count("routeResult65") == 3 and
                            self.signatures["routeResult65"] == self.signatures["spendPast"],
                            "unexpected outcome and ten-seal reader")
                    guards += route_result_guards(number=65)
                if send65:
                    require(self.tokens.count("routeSend65") == 3 + ask66 and
                            self.signatures["routeSend65"] == self.signatures["spendPast"],
                            "unexpected delivery and ten-seal reader")
                    guards += route_receipt_guards(pause64=True)
                if ask66:
                    require(self.tokens.count("routeAsk66") == 3 and
                            self.signatures["routeAsk66"] == self.signatures["spendPast"],
                            "unexpected local Ask and ten-seal reader")
                    guards += route_following_guards(pause64=True)
                if pause66:
                    require(self.tokens.count("routePause66") == 3 + input67 + start67 and
                            self.signatures["routePause66"] == self.signatures["spendPast"],
                            "unexpected eleven-seal reader")
                    guards += route_closed_guards(pause66=True)
                if input67:
                    require(self.tokens.count("routeInput67") == 3 and
                            self.signatures["routeInput67"] == self.signatures["spendPast"],
                            "unexpected input and eleven-seal reader")
                    guards += route_intake_guards(pause_number=66)
                if start67:
                    require(self.tokens.count("routeStart67") == 3 + result67 + send67 + pause68 and
                            self.signatures["routeStart67"] == self.signatures["spendPast"],
                            "unexpected grant and eleven-seal reader")
                    guards += route_winner_guards(pause_number=66)
                if result67:
                    require(self.tokens.count("routeResult67") == 3 and
                            self.signatures["routeResult67"] == self.signatures["spendPast"],
                            "unexpected outcome and eleven-seal reader")
                    guards += route_result_guards(number=67)
                if send67:
                    require(self.tokens.count("routeSend67") == 3 + ask68 and
                            self.signatures["routeSend67"] == self.signatures["spendPast"],
                            "unexpected delivery and eleven-seal reader")
                    guards += route_receipt_guards(pause66=True)
                if ask68:
                    require(self.tokens.count("routeAsk68") == 3 and
                            self.signatures["routeAsk68"] == self.signatures["spendPast"],
                            "unexpected local Ask and eleven-seal reader")
                    guards += route_following_guards(pause66=True)
                if pause68:
                    require(self.tokens.count("routePause68") == 3 + input69 + start69 and
                            self.signatures["routePause68"] == self.signatures["spendPast"],
                            "unexpected reader for Pause 68")
                    guards += route_closed_guards(pause68=True)
                if input69:
                    require(self.tokens.count("routeInput69") == 3 and
                            self.signatures["routeInput69"] == self.signatures["spendPast"],
                            "unexpected input and twelve-seal reader")
                    guards += route_intake_guards(pause_number=68)
                if start69:
                    require(self.tokens.count("routeStart69") == 3 + result69 + send69 and
                            self.signatures["routeStart69"] == self.signatures["spendPast"],
                            "unexpected reader for Start at 69")
                    guards += route_winner_guards(pause_number=68)
                if result69:
                    require(self.tokens.count("routeResult69") == 3 and
                            self.signatures["routeResult69"] == self.signatures["spendPast"],
                            "unexpected outcome and twelve-seal reader")
                    guards += route_result_guards(number=69)
                if send69:
                    require(self.tokens.count("routeSend69") == 3 + ask70 and
                            self.signatures["routeSend69"] == self.signatures["spendPast"],
                            "unexpected delivery and twelve-seal reader")
                    guards += route_receipt_guards(pause68=True)
                if ask70:
                    require(self.tokens.count("routeAsk70") == 3 and
                            self.signatures["routeAsk70"] == self.signatures["spendPast"],
                            "unexpected local Ask and twelve-seal reader")
                    guards += route_following_guards(pause68=True)
                if released:
                    require(paired and self.tokens.count("routeRelease") == 3 + walk and
                            self.signatures["routeRelease"] == self.signatures["routePair"],
                            "unexpected released route reader")
                    guards += ROUTE_RELEASE_GUARDS
                if walk:
                    require(self.tokens.count("routeWalk") == 3 and self.signatures["routeWalk"] ==
                            ["@facts", "@store", "@job", "@journal", "@index", "@target", "@height", "out"],
                            "unexpected route walk reader")
                    guards += ROUTE_WALK_GUARDS
            if "spendConfirmation" in bodies:
                require(self.tokens.count("spendConfirmation") == 3 + started and
                        self.signatures["spendConfirmation"] == self.signatures["spendPast"],
                        "unexpected Spend confirmation route")
                guards += SPEND_CONFIRMATION_BODY
                if not claimed:
                    guards += SPEND_CONFIRMATION_ENTRY
            # seeded_copy includes execution height in every reply.
            height_field = '"height": height,' if '"height"' in self.tokens else ""
            for name, token, pattern in guards:
                require(name in bodies, f"missing Spend contract {name}")
                expected = TOKEN.findall(pattern.replace('"RUN_ID"', run).replace("HEIGHT_FIELD", height_field))
                start = self.tokens.index(token, bodies[name]) - expected.index(token)
                require(self.tokens[start:start + len(expected)] == expected, f"unexpected Spend guard in {name}")
        self.sealed_sends = SEND in self.tokens
        if self.sealed_sends:
            require("sends" in self.tokens[:self.tokens.index("in")]
                    and {"reserveModel", "writeNote", "peekNote", "sealPast"} <= bodies.keys()
                    and self.tokens.count(SEND) == 2, "unexpected send channels")
            # The head must never wait for an immutable predecessor slot.
            for name, pattern in (
                ("writeNote", '''prior!(index.nth(0)) |
                    for (@pair <- slot; @budget <- counted; @position <- prior) {
                    @[*notes, pair]!([key, index.nth(1), record, [body, index.nth(3)]]) |
                    archive!([pair.nth(0), key, index.nth(2).set("Send", []), budget]) |
                    if (position > 0) {
                        @[*sends, position]!([index.nth(1), index.nth(2).get("Send")])'''),
                ("peekNote", '''if (key == actualKey) {
                    new selected, result in {
                      selected!(pair.nth(0)) | for (@position <- selected) {
                        if (position < index.nth(0)) {
                          for (@saved <<- @[*sends, position]) { result!(saved) }
                        } else { result!([index.nth(1), index.nth(2).get("Send")]) }
                      } | for (@claim <- result) { match claim {
                        [target, delivery] => {
                          if (target == key) { out!([previous, [key.nth(0), record, delivery, body]]) }'''),
            ):
                if historical and name == "writeNote":
                    pattern = pattern.replace("archive!(", '@[*routes, pair]!(index.nth(2).get("Route")) | archive!(')
                expected = TOKEN.findall(pattern)
                start = self.tokens.index(SEND, bodies[name]) - expected.index(SEND)
                require(self.tokens[start:start + len(expected)] == expected, f"unexpected {name} send guard")
        if "readDelivery" in bodies:
            require(self.signatures.get("findConfirmation") == ["@past", "@noted", "@offer", "@winner", "out"],
                    "unexpected confirmation parameters")
            start = bodies["findConfirmation"]
            require(self.tokens[start:start + len(CONFIRMATION_SLICE)] == CONFIRMATION_SLICE,
                    "findConfirmation: expected a bounded suffix")
        if "sealPast" in bodies or PAGE in self.tokens:
            require("pages" in self.tokens[:self.tokens.index("in")]
                    and {"pastInfo", "sealPast", "readPage"} <= bodies.keys()
                    and self.tokens.count("sealPast") == 3
                    and self.tokens.count("readPage") == 3 + sealed + len(
                        {"repairPage", "spendPast", "spendPage", "routePaused"} & bodies.keys())
                    and self.tokens.count(PAGE) == 2, "unexpected Past page channels")
            for name, token, pattern in (
                ("entry", "sealPast", 'if (kind == "Pause") { sealPast!(after, *actual.toString(), *sealed) }'),
                ("pastInfo", '"Checkpoint"', """match past.nth(past.length() - 1) {
                    ["Checkpoint", position, total, _] => out!([position, total + (past.length() - 1)])
                    _ => out!([0, past.length()]) }"""),
                ("priorDelivery", "pastInfo", """pastInfo!(past, *measured) |
                    for (@info <- measured) {
                        append!([target, [old, first], [priority, through, [client, grant, called], recipe],
                               base, original, input, info.nth(1), offer, prediction, noted,"""),
                ("sealPast", PAGE, '''next!(info.nth(0) + 1, ["Checkpoint", info.nth(0) + 1, info.nth(1), writer])
                    } | for (@position, @cursor <- next) {
                    @[*pages, position]!([cursor, after.nth(3).nth(1)])'''),
                ("readPage", PAGE, """selected!(target.nth(1)) | for (@position <- selected) {
                    if (position > 0 and not (position > info.nth(0))) {
                        for (@page <<- @[*pages, position]) {
                            if (page.nth(0) == target) { out!(page) } else { out!([]) }"""),
            ):
                expected = TOKEN.findall(pattern)
                start = self.tokens.index(token, bodies[name]) - expected.index(token)
                require(self.tokens[start:start + len(expected)] == expected, f"unexpected {name} page guard")
        if "saveConfirmation" in bodies or CONFIRMATION in self.tokens:
            require("confirmations" in self.tokens[:self.tokens.index("in")]
                    and "confirmStep" in bodies and "priorDelivery" in bodies
                    and self.signatures.get("saveConfirmation") == ["@note", "@winner", "@row", "out"]
                    and self.signatures.get("readRecorded") == ["@index", "@target", "@height", "out"]
                    and self.tokens.count("saveConfirmation") == 3
                    and self.tokens.count("readRecorded") == 3 + len({"pastPair", "repairLink"} & bodies.keys())
                    and self.tokens.count(CONFIRMATION) == 2 + sealed + helper + len(
                        {"repairPage", "spendPast", "spendConfirmation", "routePaused"} & bodies.keys()),
                    "unexpected confirmation channels")
            start = bodies["saveConfirmation"]
            writer = TOKEN.findall("{ @[*confirmations, note, winner]!(row) | out!(true) }")
            require(self.tokens[start:start + len(writer)] == writer, "unexpected confirmation row")
            for name, operation, pattern in (("confirmStep", "saveConfirmation", SAVE_ROW),
                                             ("readRecorded", CONFIRMATION, READ_ROW)):
                start = self.tokens.index(operation, bodies[name]) - pattern.index(operation)
                require(self.tokens[start:start + len(pattern)] == pattern, f"unexpected {name} confirmation guard")
            start = self.tokens.index("if", self.tokens.index(CONFIRMATION, bodies["readRecorded"]))
            require(self.tokens[start:start + len(MATCH_ROW)] == MATCH_ROW, "expected the same offer and send writer")
        if "pastPair" in bodies:
            require({"readRecorded", "sealPast"} <= bodies.keys() and self.tokens.count("pastPair") == 3 + paged,
                    "unexpected Past pair channels")
            for name, token, pattern in (
                ("entry", "pastPair", "for (@index <<- archive) { new result in { pastPair!(index, target, height, *result)"),
                ("pastPair", "lookupNote", """if (position > 3 and not (position > index.nth(0))) {
                    new loaded in { lookupNote!(index, target, *loaded)"""),
                ("pastPair", "readRecorded", """debit == [event, 1, 2, key, []]) { new found in {
                    readRecorded!(index, [position - 1, old, grant], height, *found)"""),
            ):
                expected = TOKEN.findall(pattern)
                start = self.tokens.index(token, bodies[name]) - expected.index(token)
                require(self.tokens[start:start + len(expected)] == expected, f"unexpected {name} pair lookup")
        if "repairClaim" in bodies or "repairPage" in bodies:
            require({"repairRelease", "readRelease", "priorRelease", "checkedRelease", "checkedReport"} <= bodies.keys()
                    and self.tokens.count("repairRelease") == 3 and self.tokens.count("readRelease") == 3 + restart
                    and self.signatures["repairRelease"] == ["@facts", "@store", "@job", "@journal",
                                                             "@index", "@height", "out"],
                    "unexpected repair release channels")
            require({"readClaim", "repairClaim", "repairPage", "repairReturn", "repairHold",
                     "releasedAttempt", "resumeRelease"} <= bodies.keys()
                    and self.tokens.count("wakeStep") == 3
                    and self.tokens.count("repairClaim") == 4 and self.tokens.count("repairReturn") == 3
                    and self.tokens.count("repairHold") == 3
                    and self.signatures["repairHold"] == self.signatures["repairClaim"]
                    and self.signatures["repairClaim"] == ["@facts", "@store", "@job", "@decisions",
                                                          "@index", "@height", "out"]
                    and self.signatures["repairReturn"] == ["@facts", "@store", "@job", "@decisions",
                                                           "@index", "@target", "@height", "out"],
                    "unexpected repair claim channels")
            # The measured copy allows one report without a Pause. The
            # longer walk uses the archive and page counters together.
            # Select one set of guards for the entire controller. A mix
            # can answer every peek yet lose the next released question.
            selection = self.tokens.index("selected", bodies["repairRelease"])
            separate = self.tokens[self.tokens.index("match", selection) + 1] == "job"
            if separate:
                selector = """match job {
                    ["Released" ...rest] => selected!("Released")
                    ["ModelJob", _, "clientA", _, _, _] => selected!("Ask")
                    ["Reported", _, _, _, _, _, ["NoReply"], _, _] => selected!("NoReply")"""
                report = """[_, [position, _, _], _, _, [_, ["ModelReport",
                    [["clientA", through, [client, _, called], recipe], _, ["AwaitAnswer", number, _]],
                    _, lost], _, _], _, _, phase] => {
                    if (not (page > position) and number == ["Number", (page + position + 9)] and"""
                claim = 'not (page > (count + 1)) and facts.nth(4) == ["Model", ["Number", (page + count + 10)]]'
                hold = 'not (page > count) and facts.nth(4) == ["Model", ["Number", (page + count + 9)]]'
                page = "not (number > (position + 1))"
                pair = "not (number > position)"
                question = 'questionNumber == ["Number", (prior + position + 9)] and'
            else:
                selector = """match [index.nth(0) - page, job] {
                    [0, ["Released" ...rest]] => selected!("Released")
                    [0, ["ModelJob", _, "clientA", _, _, _]] => selected!("Ask")
                    [1, ["Reported", _, _, _, _, _, ["NoReply"], _, _]] => selected!("NoReply")"""
                report = """[_, _, _, _, [_, ["ModelReport", [["clientA", through, [client, _, called], recipe],
                    _, _], _, lost], _, _], _, _, phase] => { if ("""
                claim = """(page == (count + 1) or
                    (page == count and facts.nth(4) == ["Model", ["Number", (page + page + 10)]]))"""
                hold = """(page == count or
                    ((page + 1) == count and facts.nth(4) == ["Model", ["Number", (page + page + 10)]]))"""
                page = "(number == position or number == (position + 1))"
                pair = "number == position"
                question = ""
            for name, token, pattern in (
                ("entry", '"RepairRelease"', """["RepairRelease"]] => { for (@actor <- role) { if (actor == "runner") {
                    for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
                    new result in { repairRelease!(facts, store, job, journal, index, height, *result)"""),
                ("repairRelease", "page", """["Checkpoint", page, _, _]]]] => {
                    if (page > 4 and """ + ("not (page > index.nth(0)) and " if separate else "") + "height <"),
                ("repairRelease", "selected", """new selected, checked in { """ + selector + """
                      _ => selected!([])
                    } | for (@target <- selected) {
                      if (target == []) { checked!([]) }
                      else { readRelease!(facts, store, job, index, target, height, journal, *checked) }
                    } | for (@release <- checked) { match release { """ + report + '((recipe == "Spaced1"'),
                ("priorRelease", "lookupNote", """lookupNote!(index, [], *current) |
                    for (@entry <- current) { match entry { [[old, first], _] =>
                    checkedRelease!(facts, store, job, index, [count - 1, old, first], height, journal, *out)"""),
                ("checkedRelease", "releasedAttempt", """releasedAttempt!(facts, store, job, journal.nth(0), *prior) |
                    for (@attempt <- prior) { if (attempt == [[], base, wait])"""),
                ("checkedRelease", "queryAttempt", "queryAttempt!(facts, store, job, journal.nth(0), *resumed)"),
                ("checkedRelease", "checkedReport", "checkedReport!(facts, store, journal.nth(0), index.nth(2), release, *out)"),
                ("checkedReport", "queryAttempt", """queryAttempt!(before, store, ["Question", input, step], decisions, *checked) |
                    for (@attempt <- checked) { if (attempt == [[], base, ["AwaitAnswer", ["Number", (n + 1)],
                    ["Context", store, ["Question", input, step], past]]])"""),
                ("entry", "resumeRelease", """["agent", ["ResumeModel", _, _, _, _, _]] =>
                    resumeRelease!(actor, signal, *actual.toString(), facts, store, job, decisions.nth(0), height, *result)"""),
                ("resumeRelease", "releasedAttempt", """releasedAttempt!(facts, store, job, decisions, *prior) |
                    for (@attempt <- prior) { match attempt {
                    [[], _, _] => wakeStep!(actor, signal, identity, facts, store, job, height, *out)
                    _ => decline!(facts, store, job, *out) } }"""),
                ("entry", '"RepairClaim"', """["RepairClaim"]] => { for (@actor <- role) { if (actor == "runner") {
                    for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
                    new result in { repairClaim!(facts, store, job, journal.nth(0), index, height, *result)"""),
                ("repairClaim", "debit", """["Checkpoint", page, _, _]]], [count, [old, prior], _, debit]] => {
                    if (count > 3 and """ + claim + """ and
                    old != step and prior != start and
                    debit == [input, 1, 2, [step, start], []] and
                    (client == "clientA" or (client == "clientB" and at > through)) and
                    not (4 > through) and not ((through - 4) > at) and not (at > height)"""),
                ("repairClaim", "readClaim", """{ readClaim!(facts, store, job, decisions, index, step, height, *out)
                    } else { out!([]) }"""),
                ("entry", '"RepairHold"', """["RepairHold"]] => { for (@actor <- role) { if (actor == "runner") {
                    for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
                    new result in { repairHold!(facts, store, job, journal.nth(0), index, height, *result)"""),
                ("repairHold", "debit", """["Checkpoint", page, _, _]]], [count, key, saved, debit]] => {
                    if (count > 4 and """ + hold + """ and
                    key == [step, start] and
                    debit == [input, 1, 2, key, []] and not (saved.contains(start)) and not (lost > height)"""),
                ("repairHold", "lookupNote", """lookupNote!(index, [], *found) |
                    queryAttempt!(facts, store, ["Question", input, step], decisions, *current) |
                    for (@slot <- found; @live <- current) { match [slot, live] {
                    [[[old, prior], [ask, ["ModelReport", [fields, base, wait], writer, at],
                    [], [["NoReply"], spent]]], [[], origin, question]] => {
                    match fields { ["clientA", window, [who, winner, called], encoding] => {
                    if (ask == step and old != step and prior != start and spent == debit and
                    base == origin and wait == question and writer == report and at == lost and
                    [who, window, encoding] == [client, through, recipe] and winner == start and
                    (client == "clientA" or (client == "clientB" and called > through)) and
                    not (4 > through) and not ((through - 4) > called) and not (called > lost)) {
                    out!(["Held", height, count, [old, prior], debit, [fields, base, wait], report, lost, late])"""),
                ("entry", '"RepairReturn"', """["RepairReturn", target]] => {
                    for (@actor <- role) { if (actor == "runner") {
                    for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
                    new result in { repairReturn!(facts, store, job, journal.nth(0), index, target, height, *result)"""),
                ("repairReturn", "repairClaim", """match target { [Int, String, String] => {
                    if (target.nth(0) == (index.nth(0) + 1)) {
                      match index.nth(3) { [_, 1, 2, [step, start], []] => {
                        if (target == [index.nth(0) + 1, step, start]) {
                          repairClaim!(facts, store, job, decisions, index, height, *out)
                        } else { out!([]) }
                      } _ => out!([]) }
                    } else { repairLink!(index, decisions, facts, store, job, target, height, true, *out) }
                    } _ => out!([]) }"""),
            ):
                expected = TOKEN.findall(pattern)
                start = self.tokens.index(token, bodies[name]) - expected.index(token)
                require(self.tokens[start:start + len(expected)] == expected, f"unexpected {name} guard near {token}")
            require({"repairLink", "readPage", "saveConfirmation"} <= bodies.keys()
                    and self.tokens.count("repairPage") == 3 + paged, "unexpected repair page channels")
            for name, token, pattern in (
                ("entry", "repairPage", """["RepairPage", cursor, target]] => {
                    for (@actor <- role) { if (actor == "runner") {
                    for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
                    new result in { repairPage!(facts.nth(3).nth(1), index, journal.nth(0), cursor, target, height,
                        facts, store, job, journal.nth(2), *result)"""),
                ("repairPage", "readPage", """match target {
                    [] => selected!([index.nth(0)] ++ index.nth(1))
                    [Int, String, String] => selected!(target) _ => selected!([]) } |
                    readPage!(past, cursor, *loaded) |
                    for (@pin <- selected; @page <- loaded) { match [pin, page] {
                    [[position, step, start], [["Checkpoint", number, total, _], rows]] => {
                    if (position > 3 and not (position > index.nth(0)) and """ + page + ") { match rows {"),
                ("repairPage", "decisions", """if (number == (position + 1) and decisions.contains(ticket)) {
                    out!([height, index.nth(0), pin, page, ["Lesson", decisions.get(ticket)]])"""),
                ("repairPage", "lookupNote", """["User", "query-send"], ["Checkpoint", prior, size, _]] => {
                    new found in { lookupNote!(index, pin, *found) | for (@slot <- found) { match slot {"""),
                ("repairPage", CONFIRMATION, """["send.0", "fixture", source, ref, """ +
                    ("questionNumber" if separate else "_") + """, active, note, answer], _, noted],
                    ["helper", winner, sent], [["HTTP", "200", _, writer, _, _], debit]]] => {
                    if (step == ask and step == question and step == ref and source == event and
                    start == won and start == writer and """ + question + """
                    ((not (index.nth(2).contains(slot.nth(0).nth(1))) and
                              debit == [event, 1, 2, [step, start], []]) or
                    (""" + pair + """ and debit == [event, 2, 2, [step, start], []])) and
                    (client == "clientA" or (client == "clientB" and at > through)) and
                    not (4 > through) and not ((through - 4) > at) and
                    not (at > noted) and not (noted > sent) and not (sent > height) and
                    (prior + 1) == number and total == (size + 4) and root == rows.nth(4) and
                    active == repair and answer == value) {
                    for (@saved <<- @[*confirmations, note, winner]) {
                    if (saved == rows.nth(1) and saved == ["Did", "send.0", ["OwnerConfirmed", ["Accepted","""),
            ):
                expected = TOKEN.findall(pattern)
                start = self.tokens.index(token, bodies[name]) - expected.index(token)
                require(self.tokens[start:start + len(expected)] == expected, "unexpected repair page guard")
            start = self.tokens.index('"Accepted"', self.tokens.index(CONFIRMATION, bodies["repairPage"]))
            # Use the installation's run, already embedded by readRecorded.
            run = self.tokens[self.tokens.index('"Accepted"', bodies["readRecorded"]) + 2]
            tail = TOKEN.findall(f'"Accepted", {run}, slot.nth(1).nth(1).nth(4), winner], hold, owner]]) '
                                 """{ if (debit.nth(1) == 1) {
                                   out!([height, index.nth(0), pin, page, ["Delivery", slot]])
                                 } else { match slot.nth(0) {
                                   [old, first] => { new priorReport, joined in {
                                     resolvedNote!(facts, store, job, index,
                                       [position - 1, old, first], height, steps, *priorReport) |
                                     for (@release <- priorReport) {
                                       archivedPair!(release, [height, pin, index.nth(0), slot.nth(0), slot.nth(1),
                                         ["OwnerConfirmed", winner, hold, owner]], *joined)
                                     } | for (@pair <- joined) {
                                       if (pair == []) { out!([]) } else {
                                         out!([height, index.nth(0), pin, page, ["Successor", pair]])
                                       }
                                     }
                                   } }
                                   _ => out!([])
                                 } } }""")
            require(self.tokens[start:start + len(tail)] == tail, "unexpected repair confirmation")
        if "repairLink" in bodies:
            require("pastPair" in bodies and self.tokens.count("repairLink") == 5 + offered
                    and self.signatures["repairLink"] == ["@index", "@decisions", "@facts", "@store", "@job",
                                                          "@target", "@height", "@singleNote", "out"],
                    "unexpected repair channels")
            # On the repair copy both lookups follow the actual holder of
            # the preceding grant. Its priority window belongs to its Ask.
            for name in ("pastPair", "repairLink"):
                offset = bodies[name]
                for token, pattern in (
                    ("started", '["clientA", through, [client, start, started], _], ' +
                     ("base" if name == "pastPair" else "restored")),
                    ("priorClient", '["clientA", priorThrough, [priorClient, won, priorStart], _]'),
                    ("priorNote", '[], priorNote], ["helper", _, sent]'),
                    ("priorStart", """(priorClient == "clientA" or (priorClient == "clientB" and priorStart > priorThrough)) and
                        not (4 > priorThrough) and not ((priorThrough - 4) > priorStart) and not (priorStart > priorNote) and
                        not (priorNote > sent) and not (sent > height) and"""),
                ):
                    expected = TOKEN.findall(pattern)
                    start = self.tokens.index(token, offset) - expected.index(token)
                    require(self.tokens[start:start + len(expected)] == expected, f"unexpected {name} earlier claim")
                    offset = start + len(expected)
            for name, token, pattern in (
                ("entry", '"RepairLink"', """["RepairLink", target]] => { for (@actor <- role) { if (actor == "runner") {
                    for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
                    new result in { repairLink!(index, journal.nth(0), facts, store, job, target, height, false, *result)"""),
                ("entry", '"RepairHead"', """["RepairHead"]] => { for (@actor <- role) { if (actor == "runner") {
                    for (@facts, @store, @job, @journal <<- cell & @index <<- archive) {
                    new result in { repairLink!(index, journal.nth(0), facts, store, job, [], height, true, *result)"""),
                ("repairLink", "lookupNote", """match target {
                    [] => selected!(index.nth(0), index.nth(1))
                    [Int, String, String] => selected!(target.nth(0), [target.nth(1), target.nth(2)])
                    _ => selected!(0, []) } |
                    lookupNote!(index, target, *loaded) |
                    for (@position, @key <- selected; @current <- loaded)"""),
                ("pastPair", "noted", '[], noted], ["helper", _, claimed]'),
                ("pastPair", "debit", """[["HTTP", "200", _, writer, _, _], debit]]] => {
                    if (key == [step, start] and step == ask and step == ref and input == event and
                        (client == "clientA" or (client == "clientB" and started > through)) and
                        not (4 > through) and not ((through - 4) > started) and not (started > noted) and
                        not (noted > claimed) and not (claimed > height) and"""),
                ("repairLink", "if", """if (position > 4 and (position != index.nth(0) or key == index.nth(1)) and
                    key == [step, start] and step == ask and step == ref and
                    (client == "clientA" or (client == "clientB" and started > through)) and
                    not (4 > through) and not ((through - 4) > started) and not (started > noted) and
                    not (noted > height) and event == input and active == repair and repair == owner and start == writer and
                    debit == [event, 1, 2, [step, start], []] and (mode == "Augment" or mode == "Replace") and
                    decisions.contains(ticket)) {"""),
                ("repairLink", "phase", """new phase in { match delivery {
                    [] => { if (position == index.nth(0) and key == index.nth(1) and debit == index.nth(3) and
                        job == ["Offered", current.nth(1).nth(1).nth(4)] and
                        store == current.nth(1).nth(1).nth(3).nth(1) and
                        facts == ["State", ["Turn", ["Think"]], ["At", ["Number", n + 1]],
                          ["Past", [["Did", "open_tasks", value], ["User", "query-send"],
                                    ["Checkpoint", page, total, pause]]], ["Ready"]]) {
                      phase!(true, [job]) } else { phase!(false, []) } }
                    ["helper", sender, claimed] => {
                      if (noted > claimed or claimed > height) { phase!(false, []) }
                      else { match [singleNote and position == index.nth(0), job] {
                        [true, ["Offered", _]] => phase!(false, [])
                        [true, ["Started", offer, winner]] =>
                          phase!(offer == current.nth(1).nth(1).nth(4) and winner == sender, [])
                        [true, ["Held", offer, winner, _]] =>
                          phase!(offer == current.nth(1).nth(1).nth(4) and winner == sender, [])
                        [true, ["Buffered", [buffered, _, _], ["Held", offer, winner, hold]]] =>
                          phase!(offer == current.nth(1).nth(1).nth(4) and winner == sender and buffered == hold, [])
                        _ => phase!(job != ["Offered", current.nth(1).nth(1).nth(4)], [])
                      } }
                    }
                    _ => phase!(false, [])
                    } | for (@valid, @witness <- phase) { match [valid, singleNote] {
                      [true, true] => {
                        if (decisions.get(ticket) == [["Decide", ticket, test, mode], repair,
                            "Adopted", [3, restored], [4, repair]]) {
                          out!([height, position, current, decisions.get(ticket)] ++ witness)
                        } else { out!([]) }
                      }
                      [true, false] => { new found in {"""),
                ("repairLink", "readRecorded", """readRecorded!(index, [position - 1, old, grant], height, *found) |
                    for (@prior <- found) { match prior { [_, _, _, [_, _], [before,"""),
                ("repairLink", "out", """if (decisions.get(first) == [["Decide", first, checked, "Replace"], previous,
                    "Adopted", [1, origin], [2, previous]] and decisions.get(ticket) == [["Decide", ticket, test, mode],
                    repair, "Adopted", [3, restored], [4, repair]]) {
                    out!([height, index.nth(0), current, confirmation, decisions.get(first),
                          decisions.get(ticket), target] ++ witness)"""),
            ):
                expected = TOKEN.findall(pattern)
                offset = self.tokens.index("readRecorded", bodies[name]) if token == "out" else bodies[name]
                start = self.tokens.index(token, offset) - expected.index(token)
                require(self.tokens[start:start + len(expected)] == expected, f"unexpected {name} repair lookup")
        if "checkDelivery" in bodies:
            start = bodies["checkDelivery"]
            require(self.signatures["checkDelivery"] == ["@actor", "@offer", "@identity", "@height", "out"],
                    "unexpected delivery parameters")
            require(self.tokens[start:start + len(DELIVERY_PEEK)] == DELIVERY_PEEK, "expected joint delivery peek")
            start = self.tokens.index("prepared", bodies["entry"]) - DELIVERY_COMMIT.index("prepared")
            # The private name is fresh in this route. Verify its producer
            # and the only continuation allowed to consume the two stores.
            require(self.tokens[start:start + len(DELIVERY_COMMIT)] == DELIVERY_COMMIT,
                    "expected checked delivery join")
            self.delivery_join = start + DELIVERY_COMMIT.index("for", DELIVERY_COMMIT.index("match"))
        first = self.tokens.index("contract")
        if NOTE in self.tokens:
            require("notes" in self.tokens[:self.tokens.index("in")] and NOTE_IO.keys() <= bodies.keys(),
                    "missing private Note channels")
        if "reserveModel" in bodies:
            field = "@index" if self.sealed_sends else "@deliveries"
            require(self.signatures.get("lookupNote") == ["@index", "@target", "out"]
                    and self.signatures.get("peekNote") == ["@pair", "@key", field, "out"],
                    "unexpected positional Note parameters")
            start = bodies["lookupNote"]
            lookup = TOKEN.findall(POSITION_LOOKUP.replace("index.nth(2)", "index")
                                   if self.sealed_sends else POSITION_LOOKUP)
            require(self.tokens[start:start + len(lookup)] == lookup,
                    "lookupNote: expected a bounded positional peek")
        for channel, count in STORES.items():
            if channel in self.tokens:
                self.pos = self.tokens.index(channel, self.tokens.index("in"), first) + 1
                self.take("!")
                self.take("(")
                args = self.arguments(")")
                require(len(args) == count, f"wrong initial {channel} arity")
                if channel == "cell":
                    require(args[1] == INITIAL_STORE, "unexpected initial store")
                if channel == "archive" and "writeNote" in bodies:
                    initial = "[0,[],{},[]]" if "reserveModel" in bodies else "[[],{}]"
                    require(args == [initial], "unexpected initial Note index")
        for name, start in bodies.items():
            self.pos, self.name = start, name
            try:
                reply = "reply" if name == "entry" else "out"
                paths = self.block((), {reply: reply})
                self.take("}" if name == "entry" else "|")
                for path in paths:
                    check_path(path, name)
            except (ValueError, IndexError) as error:
                raise ValueError(f"{name}: {error}") from error
        require(not self.auth, "missing entry guard")
        self.calls.prepare()
        return self.assumptions

    def block(self, waits, names):
        self.take("{")
        paths = self.process(waits, names)
        while self.tokens[self.pos] == "|":
            self.take()
            other = self.process(waits, names)
            paths = {left + right for left in paths for right in other}
        self.take("}")
        return paths

    def process(self, waits, names):
        token = self.tokens[self.pos]
        delivery = (self.name == "entry" and "checkDelivery" in self.signatures
                    and names.get("prepared") in waits)
        if delivery:
            require(self.pos == self.delivery_join or token in ("match", "{", "if", "cell", "archive", "reply"),
                    "unexpected delivery wait or call")
        if token == "{":
            return self.block(waits, names)
        self.take()
        if token == "new":
            local = self.arguments("in")
            reserved = set(names).union(STORES, self.signatures, SYSTEM, {"notes", "confirmations", "pages", "sends"})
            require(len(set(local)) == len(local) and not reserved.intersection(local),
                    "shadowed channel")
            # Sibling new scopes can use the same spelling for different channels.
            fresh = {name: f"{name}@{self.pos}" for name in local}
            return self.block(waits, names | fresh)
        if token == "if":
            self.take("(")
            test = self.until((")",))
            self.take(")")
            yes = self.block(waits, names)
            self.take("else")
            if self.name == "entry" and test == "*actual==*reply" and test in self.auth:
                self.auth.remove(test)
                self.take("{")
                self.take("Nil")
                self.take("}")
                return yes
            return yes | self.block(waits, names)
        if token == "match":
            subject = self.until(("{",))
            self.take("{")
            patterns, paths = [], set()
            while self.tokens[self.pos] != "}":
                pattern = self.until(("=>",))
                patterns.append(pattern)
                self.take("=>")
                if (self.name == "entry" and subject in ("pk.bytesToHex()", "envelope")
                        and subject in self.auth and pattern == "_"):
                    self.auth.remove(subject)
                    self.take("Nil")  # invalid signer or envelope, before any take
                    require(self.tokens[self.pos] == "}", "authorization default must be last")
                else:
                    paths.update(self.process(waits, names))
            self.take("}")
            require(paths, "no answering arms")
            if self.name == "entry" and subject == "envelope" and "checkDelivery" in self.signatures:
                # Match order matters. The generic command takes the cell
                # immediately. Only distinct command tags may precede Start.
                generic = re.fullmatch(r'\[("[^"]+"),signal\]', patterns[-2])
                require(len(patterns) >= 3 and generic and patterns[-3] == f'[{generic[1]},["Start",offer]]'
                        and all(re.match(r'\["[^"]+",\["(?!Start")', p) for p in patterns[:-3]),
                        "expected delivery Start before the general command")
            if patterns[-1] != "_":
                key = self.name, subject
                require(SHAPES.get(key) == tuple(patterns), f"missing catch-all for {subject}")
                self.assumptions.add(key)
            return paths
        if token == "for":
            self.take("(")
            reads, dependencies = [], []
            while True:
                args = self.until(("<-", "<<-")).split(",")
                require(all(re.fullmatch(r"_|actual|@[a-zA-Z]\w*", a) and a not in ("@true", "@false")
                            for a in args), "unsupported receive pattern")
                op, name = self.take(), self.take()
                require(name in names or name in STORES or name in PRIVATE, f"unknown input {name}")
                if "reserveModel" in self.signatures:
                    if name == "archive" or "@index" in args:
                        require(name == "archive" and args == ["@index"], "unexpected Note index binding")
                    if self.name == "writeNote" and (name == "slot" or "@pair" in args):
                        require(name == "slot" and args == ["@pair"], "unexpected Note slot binding")
                if name == "cell" and op == "<-" and len(args) == STORES["cell"]:
                    require(args[1] == "@store", "unexpected store binding")
                if len(args) == 6:
                    require(args[2] == "@chosen", "unexpected result binding")
                reads.append((names.get(name, name), op, len(args), ()))
                if name not in STORES and name not in PRIVATE:
                    dependencies.append(names[name])
                sep = self.take()
                if sep == ")":
                    break
                require(sep in (";", "&"), "unsupported join")
            body = self.block(waits + tuple(dependencies), names)
            return {tuple(reads) + path for path in body}

        require(token != "Nil", "silent arm")
        self.take("!")
        self.take("(")
        args = self.arguments(")")
        if token in self.signatures or token in SYSTEM:
            require(token != "entry" and len(args) == len(self.signatures.get(token, ("out",)))
                    and args[-1].startswith("*"), f"bad call to {token}")
            if token == self.name == "priorDelivery":
                # Only a checked refusal can account for a second slot.
                # Both branches must extend the bounded page by that distance.
                require(self.signatures[token][4:7] == ["@position", "@step", "@start"]
                        and args[4:-1] in (
                            ["position-1", "old", "first", "called", "height", "steps", "path++[row]"],
                            ["position-2", "earlier", "prior", "began", "height", "steps", "path++[row,refusal]"]),
                        "expected preceding delivery")
            elif token == self.name:
                linked = token == "findConfirmation" and "readDelivery" not in self.signatures
                require((linked or token in {"derive", "syntax", "selectIds", "expectedIds", "examine"})
                        and any(a in ("tail", "prior") for a in args[:-1]), "unexpected recursion")
            else:
                self.calls.add(self.name, token)
            target, count = args[-1][1:], SYSTEM.get(token, width(token))
        else:
            target, count = token, len(args)
        require(target in names or token in STORES or token in PRIVATE, f"unknown output {target}")
        if self.name == "writeNote" and target == "slot":
            # Also check indirect producers. Redirecting summarize's
            # one-value reply here would preserve both local arities.
            require(token == "slot" and args == ["[index.nth(0)+1]"], "nonconsecutive Note slot")
        self.check_values(token, args, delivery=delivery)
        return {((names.get(target, target), "!", count, waits),)}


def check(source):
    return Processes(source).check()
