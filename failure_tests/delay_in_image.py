"""A review that waits for a withheld trial result, and an agent that keeps taking turns meanwhile.

Run inside the first project's `if-iter` image by delay_probe.py. It installs one small Rholang contract on
the separate test shard and sends it a fixed series of commands, one deploy each, with the first public
development key. Nothing is dispatched outside the shard.

The contract keeps two things on private names: `cell`, a counter that an agent's Turn increments, and
`reviews`, a table of open reviews. Open creates three private return names for one review, stores them in
the table and starts a join that waits for a value on all three. Result sends one value to one of them.
Keep closes the review. When the third value arrives the join fires inside the deploy that delivered it and
writes the three values to the review as "evidence" if the review is still open, and as "late" if it is not.

It prints one JSON line per deploy: the command, the queue, the receipt read at the block the deploy's own
finalized status names, and the milliseconds from submission to that read.
"""
import json
import sys
import threading
import time

sys.path.insert(0, "/tests")
sys.path.insert(0, "/if")

QUEUES = {1: "127.0.0.1:41411", 2: "127.0.0.1:41421", 3: "127.0.0.1:41431"}
OBSERVER = "127.0.0.1:41451"

CONTRACT = '''
new installer(`rho:system:deployerId`), installed(`rho:system:deployId`), cell, reviews in {
  cell!(0) | reviews!({}) | installed!({"kind": "Installed"}) |
  contract @["f1t3r.delay.RUN", *installer](@op, @ticket, @slot, @value, reply) = {
    match op {
      "Turn" => for (@n <- cell) { cell!(n + 1) | reply!({"kind": "Turn", "count": n + 1}) }
      "Open" => for (@table <- reviews) {
        new k, a, r in {
          reviews!(table.set(ticket, {"open": true, "k": *k, "a": *a, "r": *r})) |
          reply!({"kind": "Opened"}) |
          for (@x <- k & @y <- a & @z <- r) {
            for (@t <- reviews) {
              if (t.get(ticket).get("open")) {
                reviews!(t.set(ticket, t.get(ticket).set("evidence", [x, y, z])))
              } else {
                reviews!(t.set(ticket, t.get(ticket).set("late", [x, y, z])))
              }
            }
          }
        }
      }
      "Result" => for (@t <<- reviews) {
        @{t.get(ticket).get(slot)}!(value) | reply!({"kind": "Delivered", "slot": slot})
      }
      "Keep" => for (@t <- reviews) {
        reviews!(t.set(ticket, t.get(ticket).set("open", false))) | reply!({"kind": "Kept"})
      }
      "Inspect" => for (@n <<- cell & @t <<- reviews) {
        reply!({"kind": "Observed", "count": n, "open": t.get(ticket).get("open"),
                "evidence": t.get(ticket).getOrElse("evidence", "none"),
                "late": t.get(ticket).getOrElse("late", "none")})
      }
    }
  }
}
'''


def call(run, op, slot="", value=0):
    return ('new signer(`rho:system:deployerId`), reply(`rho:system:deployId`) in { '
            f'@["f1t3r.delay.{run}", *signer]!("{op}", "t1", "{slot}", {value}, *reply) }}')


# "Store" is the alternative to "Result": it writes a result into the review's own record in the table and
# uses no return name and no join.
# The same contract with two entries that share no name: one for the agent's turns and one for reviews. The
# entry names are plain strings, which anyone could use; this variant exists only to see whether two deploys
# that touch no common name of the contract still conflict at a merge.
SEPARATE = '''
new installed(`rho:system:deployId`), cell, reviews in {
  cell!(0) | reviews!({}) | installed!({"kind": "Installed"}) |
  contract @"f1t3r.delay.RUN.agent"(@op, @ticket, @slot, @value, reply) = {
    for (@n <- cell) { cell!(n + 1) | reply!({"kind": "Turn", "count": n + 1}) }
  } |
  contract @"f1t3r.delay.RUN.review"(@op, @ticket, @slot, @value, reply) = {
    match op {
      "Open" => for (@table <- reviews) {
        new k, a, r in {
          reviews!(table.set(ticket, {"open": true, "k": *k, "a": *a, "r": *r})) |
          reply!({"kind": "Opened"}) |
          for (@x <- k & @y <- a & @z <- r) {
            for (@t <- reviews) { reviews!(t.set(ticket, t.get(ticket).set("evidence", [x, y, z]))) }
          }
        }
      }
      "Result" => for (@t <<- reviews) {
        @{t.get(ticket).get(slot)}!(value) | reply!({"kind": "Delivered", "slot": slot})
      }
      "Store" => for (@t <- reviews) {
        reviews!(t.set(ticket, t.get(ticket).set(slot, value))) | reply!({"kind": "Stored", "slot": slot})
      }
      "Inspect" => for (@t <<- reviews) {
        reply!({"kind": "Observed", "evidence": t.get(ticket).getOrElse("evidence", "none")})
      }
    }
  }
}
'''


def call_separate(run, op, slot="", value=0):
    entry = "agent" if op == "Turn" else "review"
    return ('new reply(`rho:system:deployId`) in { '
            f'@"f1t3r.delay.{run}.{entry}"!("{op}", "t1", "{slot}", {value}, *reply) }}')


def main():
    from in_image import key_pair
    from chain_llm import records
    from f1r3fly.crypto import PrivateKey
    from f1r3fly.par import par_value
    from f1r3fly.util import create_deploy_data

    request = json.load(sys.stdin)
    run = request["run"]
    keys = [PrivateKey.from_hex(private) for private in key_pair()[:2]]
    separate = request.get("separate", False)             # two entries that share no name
    turn_key = request.get("turn_signer", 0)              # which development key signs the agent's turns
    contract, call_term = (SEPARATE, call_separate) if separate else (CONTRACT, call)
    lock = threading.Lock()

    def submit(label, term, queue):
        started = time.monotonic()
        key = keys[turn_key if label == "Turn" else 0]
        out = {"command": label, "queue": queue, "signer": turn_key if label == "Turn" else 0}
        try:
            with records.connect(QUEUES[queue]) as client:
                price, limit = client.resolve_deploy_phlo(None, 5_000_000)
                height = client.show_blocks(1)[0].blockNumber
                deploy = create_deploy_data(key, term, price, limit, height, shard_id=records.SHARD_ID)
                out["deploy"] = deploy_id = client.send_deploy(deploy)
                block = records.wait_finalized(client, deploy_id, 300)
            with records.connect(OBSERVER) as observer:
                records.wait_finalized(observer, deploy_id, 60)
                deadline = time.monotonic() + 40
                while True:
                    shown = observer.show_block(block)
                    out["block_number"] = shown.blockInfo.blockNumber
                    out["errored"] = [d.errored for d in shown.deploys if d.sig == deploy_id]
                    data = observer.get_data_at_deploy_id(deploy_id, block_hash=block)
                    if (data is not None and data.par) or time.monotonic() > deadline:
                        break
                    time.sleep(2)
                out["receipt"] = [par_value(par) for par in data.par] if data is not None else None
        except Exception as error:  # reported, not hidden: a refused or failed deploy is a result here
            out["error"] = f"{type(error).__name__}: {str(error)[:300]}"
        out["ms"] = round((time.monotonic() - started) * 1000)
        with lock:
            print(json.dumps(out), flush=True)
        return out

    submit("install", contract.replace("RUN", run), 3)
    for step in request["steps"]:
        if isinstance(step[0], list):  # commands sent at the same moment through different queues
            threads = [threading.Thread(target=submit, args=(" ".join(map(str, one[:-1])), call_term(run, *one[:-1]), one[-1]))
                       for one in step]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        else:
            submit(" ".join(map(str, step[:-1])), call_term(run, *step[:-1]), step[-1])


if __name__ == "__main__":
    main()
