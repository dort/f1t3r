"""Unsigned MM2 race batches and checks on the four readers' actual verdicts.

The host supplies submit(batch) and retains the observations and lifecycle
logs. This module never signs, opens connections or dispatches effects.
"""
from collections import Counter

from . import evidence, gslt, learn, learn_probe, learn_worker, mm2, recover, recover_probe
from .row_cells import SCENARIOS as ROW_LAYOUTS, STRATEGIES
from .bound import URI
from .deploy import digest
from .probe import require
from .protocol import check_receipt

READERS = ("validator1", "validator2", "validator3", "observer")
DRAFT_SCENARIOS = ("Search", "Linked", "Pruned", "Refill", "Carry", "NextTrial", "Debits", "Delivery",
                   "Revalidate", "Samples", "Adoptions", "Review", "Cursor")
TRIAL_SCENARIOS = ("Trials", "TrialTurn", "TrialCheck")
USE_SCENARIOS = ("AtUse", "Recheck", "LastOpen")
FORECAST_SCENARIOS = {"Forecast" + strategy: strategy for strategy in STRATEGIES}
BOUNDS_SCENARIOS = {"Bounds" + strategy: strategy for strategy in STRATEGIES}
ONE_PASS_SCENARIOS = {"OnePass" + strategy: strategy for strategy in STRATEGIES}
RESUME_SCENARIOS = {"Resume" + strategy: strategy for strategy in STRATEGIES}
QUOTE_SCENARIOS = {"Quote" + strategy: strategy for strategy in STRATEGIES}
COVERAGE_SCENARIOS = {"Coverage" + strategy: strategy for strategy in STRATEGIES}
PLAN_SCENARIOS = {**FORECAST_SCENARIOS, **BOUNDS_SCENARIOS, **ONE_PASS_SCENARIOS,
                  **RESUME_SCENARIOS, **QUOTE_SCENARIOS, **COVERAGE_SCENARIOS}
ROW_SCENARIOS = (*ROW_LAYOUTS, "SlotAdmission", *PLAN_SCENARIOS)
RELEASE_MODELS = ("ModelRelease", "ModelRecorded", "ModelPast", "ModelPastPair", "ModelPastResume", "ModelSends")
RESTART_MODELS = {"ModelRestart": "Refused", "ModelRestartHeld": "Reported", "ModelRestartNote": "Noted"}
SERIAL_MODELS = ("ModelAtAsk", "ModelOpen", "ModelPreferred", "ModelBuffered", *RELEASE_MODELS, *RESTART_MODELS)
REPAIR_MODELS = ("ModelRepairTurn", "ModelRepairRace", "ModelRepairCold")
SPEND_MODELS = ("ModelSpendRelease", "ModelSpendRace")
PAGE_MODELS = ("ModelSpendPageRace", "ModelSpendPageStop")
RECHECK_MODELS = ("ModelSpendRecheck", "ModelSpendRecheckHeld")
ROUTE_MODELS = ("ModelSpendRouteAsked",)
NINE_ROLE_MODELS = (*REPAIR_MODELS, *SPEND_MODELS, *PAGE_MODELS, *RECHECK_MODELS, *ROUTE_MODELS)
MODEL_SCENARIOS = ("ModelWindow", *SERIAL_MODELS, *NINE_ROLE_MODELS)
SCENARIOS = ("Keep", "Activate", "Race", "PendingCall", *MODEL_SCENARIOS, *TRIAL_SCENARIOS, *DRAFT_SCENARIOS,
             *USE_SCENARIOS, *ROW_SCENARIOS)
OPEN = [["Open", [["Status", "Active"]]], ["Open", [["Status", "Waiting"]]]]
ROWS = [["A", "Active", "Now"], ["B", "Waiting", "Later"], ["C", "Delivered", "Now"]]
OPEN_ANSWER = ["Ids", ["B", "A"]]


def observe_inclusion(client, deploy, states):
    """Read the finalized submission independently of data at the deploy ID."""
    status = client.deploy_finalization_status(deploy)
    state = states.get(status.state, "UNKNOWN")
    view = dict(deploy=deploy, state=state)
    if state != "DEPLOY_STATE_FINALIZED":
        return view
    block = status.latestBlockHash.hex()
    require(block, "missing verdict block")
    shown = client.show_block(block)
    require(shown.blockInfo.blockHash == block, "wrong block returned")
    included = [d for d in shown.deploys if d.sig == deploy]
    require(included, f"missing deploy {deploy} in block {block}")
    require(len(included) == 1, f"duplicate deploy {deploy} in block {block}")
    entry, = included
    require(not entry.errored and not entry.systemDeployError, f"failed deploy {deploy} in block {block}")
    return dict(view, block=block, signer=entry.deployer, term_sha256=digest(entry.term))


def observe(client, deploy, states, decode):
    """One poll on a supplied reader. Never use the block of a pending carrier."""
    view = observe_inclusion(client, deploy, states)
    if view["state"] != "DEPLOY_STATE_FINALIZED":
        return view
    data = client.get_data_at_deploy_id(deploy, block_hash=view["block"])
    return dict(view, receipts=[decode(p) for p in data.par] if data is not None else [])


def check_inclusion(result, signer, term):
    """Check who submitted which term. Inclusion alone says nothing about its effect."""
    deploy, views = result["deploy"], result["views"]
    require(set(views) == set(READERS), f"{deploy}: need all three validators and the observer")
    expected = digest(term)
    for node, view in views.items():
        require(isinstance(view, dict) and view.get("deploy") == deploy, f"{node} reported another deploy")
        state = view.get("state")
        require(state == "DEPLOY_STATE_FINALIZED", f"{node} {deploy}: {state}")
        require(view.get("block"), f"{node} missing block for {deploy}")
        require(view.get("signer") == signer and view.get("term_sha256") == expected,
                f"{node} did not confirm the signed term for {deploy}")
    for node, view in views.items():
        require(view["block"] == views["observer"]["block"], f"{node} disagrees with observer on block")


def agreed(result, signer, term, run, *, earlier_blocks=(),
           missing_hint="Possible stranded cell or incomplete read."):
    """Accept exactly one receipt per deploy, even though four nodes serve it."""
    check_inclusion(result, signer, term)
    deploy, views = result["deploy"], result["views"]
    require(all(isinstance(v.get("receipts"), list) for v in views.values()), "missing receipt observations")
    # The host polls until all readers have a receipt or its deadline passes.
    # Only classify a common absence after checking every signed inclusion.
    if all(v["receipts"] == [] for v in views.values()):
        block = views["observer"]["block"]
        raise ValueError(f"expected exactly one receipt for {deploy} at finalized block {block}, "
                         f"all four reads empty. {missing_hint} Stop.")
    for node, view in views.items():
        require(len(view["receipts"]) == 1, f"{node} needs exactly one receipt")
        # Python container equality alone also accepts true in place of 1.
        try:
            check_receipt(view, views["observer"])
        except ValueError as error:
            raise ValueError(f"{node} disagrees with observer on block or receipt") from error
    require(views["observer"]["block"] not in earlier_blocks, "verdict block reused from an earlier batch")
    receipt, = views["observer"]["receipts"]
    require(receipt["run"] == run, "receipt from another run")
    return receipt


def checked_turn(issue, ledger, request, number, before):
    """Check each live turn against the six GSLT rules before using its next offer."""
    facts, active, progress = before

    def checked(role, signal):
        nonlocal facts, progress
        reply, deploy = issue(role, signal)
        kind, after, effect, details = gslt.reduce(role, facts, signal)
        # A replacement combines Act and Note. The independent ledger still
        # determines the expected answer, history and counter for practice.
        if kind == "Act" and progress[:1] == ["Practice"]:
            require(request in learn.TARGETS and request == effect[2] == progress[1], "wrong practice")
            details = ledger.answer(request)
            kind, after, effect, _ = gslt.reduce("helper", after, ["Result", *effect[1:], details])
            progress = []
        require(reply["kind"] == kind and reply["state"] == [after, active, progress]
                and reply["effect"] == effect and reply["details"] == details,
                f"{kind} disagrees with the live turn at {number}")
        facts = after
        return reply, deploy

    return learn_probe.turn(checked, ledger, request, number)


def comparison(run, ledger, inspect, snapshot):
    """Compare three copies from a fresh read and a separate ledger snapshot."""
    ticket = snapshot[2][0]
    view, read = inspect()
    require(view["state"] == snapshot, "review changed before comparison")
    job = dict(run=run, receipt=view, deploy=read, ticket=ticket, pages=ledger.pages(1), attest=True)
    report = recover_probe.comparison(job, replay=False, discard=False)
    require((report["run"], report["observation"], report["ticket"]) == (run, read, ticket),
            "unrelated comparison")
    program = learn.program(snapshot[1]) + snapshot[2][2]
    require(report["source_sha256"] == digest(mm2.source(program)), "different runner draft")
    return report["signal"]


def authorize(expect, inspect, snapshot, report, *, mode="Replace"):
    """Bind the scripted owner's choice to this comparison and the entire ordered program."""
    facts, active, pending = snapshot
    compared, proof = expect("runner", report, "Compared")
    progress = ["Compared", pending, proof, report[2], []]
    require(compared["state"] == [facts, active, progress], "wrong stored evidence")
    decide = ["Decide", pending[0], mode, proof, learn.program(active) + pending[2]]
    authorized, decision = expect("owner", decide, "Authorized")
    progress = [*progress[:4], [decision, mode]]
    current, _ = inspect()
    require(current["state"] == authorized["state"] == [facts, active, progress], "wrong authorization")
    latest = learn_worker.latest_rows(current["state"][0][3][1])
    rows = [[key, *latest[key]] for key in reversed(latest)]
    require(rows == ROWS, "wrong rows after authorization")
    return decide, ["Activate", decision, evidence.BUILD, rows]


def next_draft(view, parent, goal):
    """Check the fresh learner's MM2 against the active clauses in the settled Inspect."""
    action = recover_probe.disposable(view)
    require(isinstance(action, list) and len(action) == 4 and action[:3] == ["Propose", parent, goal]
            and isinstance(action[3], str), "worker lost the next lesson")
    program = mm2.compile_program(action[3])
    base = learn.program(view["state"][1])
    require(program[:len(base)] == base, "worker changed the selected program")
    delta = program[len(base):]
    require(learn.legal(delta, goal), "invalid next lesson draft")
    return delta


def exercise(run, keys, scenario, submit, *, replay_installation_hash=None):
    """Send each batch together. submit returns results in request order, regardless of who won."""
    # HandoverLast needs two extra signers. Keep it off the four-role host's menu.
    require(scenario in SCENARIOS or scenario == "HandoverLast", "unknown control or race")
    collecting = scenario in TRIAL_SCENARIOS
    checked = scenario == "TrialCheck"
    drafting = scenario in DRAFT_SCENARIOS
    original_adoptions = False
    if scenario in ROW_SCENARIOS:
        from . import row_cells, row_race
        split_c = scenario == "SlotAdmission"
        coverage = scenario in COVERAGE_SCENARIOS
        quote = scenario in QUOTE_SCENARIOS or coverage
        resume = scenario in RESUME_SCENARIOS or quote
        one_pass = scenario in ONE_PASS_SCENARIOS or resume
        bounds = scenario in BOUNDS_SCENARIOS or one_pass
        strategy = PLAN_SCENARIOS.get(scenario)
        layout = scenario if scenario in ROW_LAYOUTS else "RowCells"
        installation = row_cells.install(run, keys, layout, split_c=split_c, strategy=strategy,
                                         forecast=scenario in FORECAST_SCENARIOS, bounds=bounds,
                                         one_pass=one_pass, cost=quote)
        if scenario in FORECAST_SCENARIOS and replay_installation_hash is not None:
            from . import row_forecast
            installation = row_forecast.replay_installation(installation, replay_installation_hash)
        if scenario in BOUNDS_SCENARIOS and replay_installation_hash is not None:
            from . import row_bounds
            installation = row_bounds.replay_installation(installation, replay_installation_hash)
    elif scenario == "HandoverLast":
        from . import handover, handover_race
        installation = handover.installation(run, keys)
    elif scenario == "PendingCall":
        from . import flat_adapter, pending_race
        installation, seed, continuation = pending_race.fixture(run, keys)
    elif scenario in MODEL_SCENARIOS:
        from . import model_counted, model_window
        model_slots = scenario in SERIAL_MODELS or scenario in NINE_ROLE_MODELS
        if scenario in NINE_ROLE_MODELS:
            from . import model_past_worker
            if scenario in ROUTE_MODELS:
                from . import model_spend_route_asked_race as script
            elif scenario in RECHECK_MODELS:
                from . import model_spend_recheck_race as script
            elif scenario in PAGE_MODELS:
                from . import model_spend_page_race as script
            elif scenario in SPEND_MODELS:
                from . import model_spend_race as script
            else:
                from . import model_repair_race as script
            installation, seed = script.fixture(run, keys, scenario)
        elif scenario == "ModelBuffered":
            from . import model_buffered_race as script
            installation, seed = script.fixture(run, keys)
        elif scenario in RESTART_MODELS:
            from . import model_restart as script
            installation, seed = script.fixture(run, keys)
        elif scenario in ("ModelPastPair", "ModelPastResume"):
            from . import model_past_pair as script
            installation, seed = script.fixture(run, keys)
        elif scenario == "ModelPast":
            from . import model_past as script
            installation, seed = script.fixture(run, keys)
        elif scenario == "ModelSends":
            from . import model_sends as script
            installation, seed = script.fixture(run, keys)
        elif scenario in RELEASE_MODELS:
            from . import model_release_race as script
            installation, seed = script.fixture(run, keys, recorded=scenario == "ModelRecorded")
        else:
            installation, seed = model_window.fixture(run, keys, scenario)
            if model_slots and replay_installation_hash is not None and digest(installation) != replay_installation_hash:
                installation = model_window.original_installation(installation, keys, replay_installation_hash)
                model_slots = False
    elif scenario in USE_SCENARIOS:
        from . import at_use
        if scenario == "LastOpen":
            from . import last_open
            installation = last_open.install(run, keys)
        else:
            installation = at_use.install(run, keys, recheck=scenario == "Recheck")
    elif scenario == "Cursor":
        from . import cursor
        installation = cursor.installation(run, keys, recorded_hash=replay_installation_hash)
    elif scenario == "Review":
        from . import review
        installation = review.installation(run, keys, recorded_hash=replay_installation_hash)
    elif scenario == "Adoptions":
        from . import adoptions
        installation = adoptions.installation(run, keys)
        if replay_installation_hash is not None and digest(installation) != replay_installation_hash:
            installation = adoptions.original_installation(run, keys, replay_installation_hash)
            original_adoptions = True
    elif scenario == "Samples":
        from . import samples
        installation = samples.installation(run, keys)
    elif scenario == "Revalidate":
        from . import revalidate
        installation = revalidate.installation(run, keys)
    elif scenario == "Delivery":
        from . import delivery
        installation = delivery.installation(run, keys)
    elif scenario == "Debits":
        from . import debits
        installation = debits.installation(run, keys)
    elif scenario == "NextTrial":
        from . import next_trial
        installation = next_trial.installation(run, keys)
    elif scenario == "Carry":
        from . import carry
        installation = carry.installation(run, keys)
        if replay_installation_hash is not None:
            installation = carry.replay_installation(installation, replay_installation_hash)
    elif collecting or drafting:
        from . import trial_collection
        refill = scenario == "Refill"
        linked = scenario in ("Linked", "Pruned", "Refill")
        installation = trial_collection.install(run, keys, search=drafting, linked=linked,
                                                pruned=scenario in ("Pruned", "Refill"), checked=checked,
                                                refill=refill)
        if replay_installation_hash is not None and not refill:
            installation = trial_collection.replay_installation(installation, replay_installation_hash)
    else:
        installation = evidence.install(run, keys)
    uri, seen, settled_blocks = None, set(), set()
    counts, effects = Counter(), Counter()

    def batch(commands):
        requests = []
        for queue, (role, signal) in enumerate(commands, 1):
            if signal is None:
                term = installation
            elif scenario == "PendingCall":
                term = flat_adapter.term(signal, run, uri)
            elif scenario in NINE_ROLE_MODELS:
                term = model_past_worker.command_term(run, uri, signal)
            elif scenario in MODEL_SCENARIOS:
                term = model_counted.command_term(run, uri, signal)
            else:
                term = gslt.Call(signal).term(run, uri)
            requests.append(dict(queue=queue, role=role, term=term))
        results = submit(requests)
        require(len(results) == len(requests), "missing or extra deploy result")
        replies = []
        for request, result in zip(requests, results, strict=True):
            deploy = result["deploy"]
            require(result["queue"] == request["queue"], "wrong submission queue")
            require(deploy and deploy not in seen, "duplicate or missing deploy ID")
            seen.add(deploy)
            receipt = agreed(result, keys[request["role"]], request["term"], run, earlier_blocks=settled_blocks)
            replies.append((receipt, deploy))
            if scenario == "PendingCall" or scenario in MODEL_SCENARIOS:
                # The task comparisons check the entire wire reply against
                # their own controller, including an Ask with no dispatch.
                continue
            kind = receipt["kind"]
            counts[kind] += 1
            if kind != "Installed":
                effect = receipt["effect"]
                if kind in ("Ask", "Act"):
                    require(effect[0] == ("AskModel" if kind == "Ask" else "RunTool"), "wrong effect")
                    effects[effect[0]] += 1
                else:
                    require(effect == ["Quiet"], "unexpected effect")
                if kind == "Adopted" and scenario in ("Adoptions", "Review") and not original_adoptions:
                    # search.exercise checks the record against the observed writers before practice.
                    require("state" in receipt and "details" in receipt, "incomplete adoption receipt")
                elif kind in ("Kept", "Compared", "Authorized", "Adopted", "Ignored") and "state" in receipt:
                    require(receipt["details"] == [], f"{kind} returned unexpected evidence")
        # The host waits for finality before sending the next batch. Only
        # deployments submitted together can share the same verdict block.
        settled_blocks.update(result["views"]["observer"]["block"] for result in results)
        return replies

    def issue(role, signal):
        return batch([(role, signal)])[0]

    def expect(role, signal, kind):
        reply, deploy = issue(role, signal)
        require(reply["kind"] == kind, f"expected {kind}, saw {reply['kind']}")
        if kind == "Reviewed":
            require(reply["details"] == ["Passed", "Act", "Augment", "Replace"],
                    "Reviewed without passing the installed examples")
        return reply, deploy

    def inspect():
        view, read = expect("agent", ["Inspect"], "Observed")
        target = (*learn.TARGETS, "Complete")[len(view["state"][1])]
        require(view["details"] == [read, target, recover.SEED], "unrelated observation or lesson seed")
        return view, read

    installed, _ = expect("owner", None, "Installed")
    uri = installed["uri"]
    require(URI.fullmatch(uri), "invalid installation URI")
    if scenario == "HandoverLast":
        check_receipt(installed, dict(run=run, kind="Installed", version=1, uri=uri))
        result = handover_race.exercise(run, batch)
        return dict(run=run, scenario=scenario, observations=len(seen), **result)
    if scenario in ROW_SCENARIOS:
        check_receipt(installed, dict(run=run, kind="Installed", version=1, uri=uri))
        if strategy is not None:
            from . import forecast_race
            result = forecast_race.exercise(run, batch, strategy, bounds=bounds, resume=resume,
                                            quote=quote, coverage=coverage)
            return dict(run=run, scenario=scenario, observations=len(seen), **result)
        lessons = row_race.exercise(run, batch, split_c=split_c)
        return dict(run=run, scenario=scenario, observations=len(seen), lessons=lessons)
    if scenario == "PendingCall":
        check_receipt(installed, dict(run=run, kind="Installed", version=1, uri=uri))
        result = pending_race.exercise(run, seed, continuation, batch)
        return dict(run=run, scenario=scenario, observations=len(seen), **result)
    if scenario in MODEL_SCENARIOS:
        expected = dict(run=run, kind="Installed", version=1, uri=uri)
        if model_slots:
            expected["slots"] = keys
        check_receipt(installed, expected)
        if scenario in NINE_ROLE_MODELS:
            result = script.exercise(run, seed, batch, scenario)
        elif scenario in RESTART_MODELS:
            result = script.exercise(run, seed, batch, RESTART_MODELS[scenario])
        elif scenario == "ModelPastResume":
            result = script.resume(run, seed, batch)
        elif scenario == "ModelBuffered" or scenario in RELEASE_MODELS:
            result = script.exercise(run, seed, batch)
        else:
            result = model_window.exercise(run, seed, batch, scenario)
        return dict(run=run, scenario=scenario, observations=len(seen), **result)
    # Only the three synthetic results recorded in Past are authoritative here.
    ledger = learn_probe.Ledger()
    seed = [gslt.initial(), [], []]
    for row in ROWS:
        seed, _ = checked_turn(issue, ledger, row, row[0], seed)
    if scenario in USE_SCENARIOS:
        observations = at_use.exercise(run, expect, inspect, ledger, seed, scenario=scenario)
        grants = {k: counts[k] for k in ("Started", "Authorized", "Adopted", "Kept")}
        require(grants == dict(Started=0, Authorized=1, Adopted=1, Kept=0)
                and counts["Complete"] == 1, "wrong Augment grants or completions")
        require(effects == {"AskModel": 12, "RunTool": 6}, "unexpected Augment effects")
        return dict(run=run, scenario=scenario, observations=len(seen), comparisons=observations,
                    grants=grants, offers=dict(effects))
    if drafting:
        from . import search
        lessons = search.exercise(run, issue, expect, inspect, ledger, seed, scenario=scenario,
                                  original_adoptions=original_adoptions)
        # (grants, refused for lack of units, non-final slot writes)
        schedule = {"Debits": "NextTrial", "Delivery": "NextTrial",
                    "Adoptions": "Samples", "Review": "Samples"}.get(scenario, scenario)
        funding = {"Refill": (4, 2, 4), "Carry": (5, 3, 6), "NextTrial": (7, 2, 7),
                   "Revalidate": (6, 3, 6), "Samples": (7, 1, 5)}
        if schedule in funding:
            required = funding[schedule]
            require((counts["Funded"], counts["Unfunded"], counts["Stored"]) == required,
                    "wrong trial funding or reuse")
        grants = {k: counts[k] for k in ("Started", "Authorized", "Adopted", "Kept")}
        resets = int(scenario == "Revalidate")
        require(grants == dict(Started=0, Authorized=2 + resets, Adopted=2, Kept=0)
                and counts["Complete"] == 2 + resets and counts["Stale"] == resets,
                "wrong search grants or completions")
        turns = {"Carry": 1, "NextTrial": 3, "Samples": 3}.get(schedule, 0)
        offers = dict(AskModel=10 + 2 * turns, RunTool=3 + turns)
        require(effects == offers, "unexpected search effects")
        return dict(run=run, scenario=scenario, observations=len(seen), lessons=lessons,
                    grants=grants, offers=dict(effects))
    if collecting:
        seed, old, interruption = trial_collection.start(batch, expect, issue, ledger, seed,
                                                         scenario=scenario, run=run)
    reviewed, ticket = expect("agent", ["Propose", "genesis", "Open", OPEN], "Reviewed")
    pending = [ticket, "Open", OPEN]
    require(reviewed["state"] == [seed[0], [], pending], "wrong review or parent")
    report = comparison(run, ledger, inspect, reviewed["state"])
    if collecting:
        trial_collection.finish(batch, expect, run, reviewed["state"], old, report, checked=checked)
    decide, activation = authorize(expect, inspect, reviewed["state"], report)
    decision = activation[1]

    keep = ("owner", ["Decide", ticket, "Keep"])
    activate = ("runner", activation)
    commands = [activate] if collecting else {
        "Keep": [keep], "Activate": [activate], "Race": [keep, activate, activate]}[scenario]
    results = batch(commands)
    winners = [(i, receipt["kind"]) for i, (receipt, _) in enumerate(results, 1)
               if receipt["kind"] != "Ignored"]
    require(len(winners) == 1, "expected one winning decision")
    queue, winner = winners[0]
    adopted = commands[queue - 1] == activate
    require(winner == ("Adopted" if adopted else "Kept"), "wrong winner for command")
    active = [[*pending, "Replace"]] if adopted else []
    final = [seed[0], active, ["Practice", "Open"] if adopted else []]
    require(all(r["state"] == final for r, _ in results), "conflicting settled states")
    if collecting:
        trial_collection.require_empty(expect, "trials survived adoption")
        require(counts["Complete"] == 2, "wrong completion count")
    for role, signal in (activate, ("owner", decide), ("runner", report)):
        late, _ = expect(role, signal, "Ignored")
        require(late["state"] == final, "late submission changed the outcome")

    # Derive the next task in fresh processes from settled observations only.
    view, _ = inspect()
    require(view["state"] == final, "selected rule did not survive")
    if adopted:
        require(recover_probe.disposable(view) == ["Use", "Open", OPEN_ANSWER], "worker lost the selected rule")
    after, outcome = checked_turn(issue, ledger, "Open", "use", final)
    require(outcome["result"] == OPEN_ANSWER and outcome["invoked"] == (not adopted), "wrong Open behaviour")
    view, _ = inspect()
    require(view["state"] == after and after[1:] == [active, []], "wrong state after use")
    parent, goal = (ticket, "Attention") if adopted else ("genesis", "Open")
    delta = next_draft(view, parent, goal)
    next_review, proposal = issue("agent", ["Propose", parent, goal, delta])
    # Check the installed examples independently of the verdict label. A
    # replacement must inherit the separating row or the exact new ticket.
    report = learn.example(learn.program(active) + delta, goal)
    if report[0] == "Witness":
        _, key, status, due, want, _ = report
        kind, progress = "Revise", ["Learning", {key: [status, due, want]}]
    else:
        kind, progress = "Reviewed", [proposal, goal, delta]
    require(next_review["kind"] == kind and next_review["details"] == report
            and next_review["state"] == [after[0], active, progress], "wrong next lesson evidence")
    grants = {k: counts[k] for k in ("Started", "Authorized", "Adopted", "Kept")}
    expected_kept = 2 if collecting else int(not adopted)
    require(grants == dict(Started=0, Authorized=1, Adopted=int(adopted), Kept=expected_kept),
            "wrong grant totals")
    expected = {"AskModel": 10, "RunTool": 4} if collecting else {"AskModel": 8, "RunTool": 3 if adopted else 4}
    require(effects == expected, "unexpected effect count")
    result = dict(run=run, scenario=scenario, ticket=ticket, decision=decision, winner=winner, queue=queue,
                  grants=grants, offers=dict(effects), observations=len(seen), answer=outcome["result"], next_lesson=goal)
    if scenario in ("TrialTurn", "TrialCheck"):
        result["interruption"] = interruption
    return result
