"""Change the rendered Rholang, leaving the Python reference untouched."""
import unittest

from . import (check_replies, idle_package, pending_query, published_package, query_confirmation,
               query_delivery, query_result, query_start, task_package)


class ReplyTests(unittest.TestCase):
    source = query_delivery.install("0" * 32, task_package.KEYS)

    def fault(self, original, broken, message):
        with self.subTest(original=original, broken=broken):
            self.assertEqual(self.source.count(original), 1)
            with self.assertRaisesRegex(ValueError, message):
                check_replies.check(self.source.replace(original, broken))

    def test_rendered_controller_family(self):
        for controller in (task_package, idle_package, published_package, pending_query,
                           query_start, query_result, query_confirmation, query_delivery):
            with self.subTest(controller=controller.__name__):
                source = controller.install("0" * 32, task_package.KEYS)
                self.assertEqual(check_replies.check(source), set(check_replies.SHAPES))

    def test_added_silent_arm_keeps_every_send_and_arity(self):
        default = "_ => out!(record)"
        self.fault(default, '["Incomplete"] => Nil\n' + default, "queryAttempt: silent arm")
        self.fault(default, '["Incomplete"] => { /* out!(record) */ Nil }\n' + default, "queryAttempt:")
        self.fault(default, '["Incomplete"] => { new lost in { lost!(record) } }\n' + default,
                   "queryAttempt: expected one reply")
        self.fault(default, '["Incomplete"] => out!(record)', "queryAttempt: missing catch-all")
        text = '["// } => Nil | out!(1)"] => out!(record) // }\n'
        check_replies.check(self.source.replace(default, text + default))

    def test_incomplete_conditions_and_shape_assumptions(self):
        self.fault('else { result!(["Incomplete"]) }\n                }', "}", "queryAttempt: expected else")
        self.fault('[[p, x]] => matched!(db.get(p) == x)', "", "derive: missing catch-all")
        self.fault('else { out!(["Ignored", facts, ["Quiet"], []]) } }\n        _ =>',
                   'else { Nil } }\n        _ =>', "rewrite: silent arm")

    def test_missing_or_duplicate_writes_and_out_of_order_waits(self):
        put = "cell!(after, chosen, waiting, records)"
        self.fault(put + " |", "", "entry: unmatched")
        self.fault(put, put + " | " + put, "entry: duplicate")
        self.fault(put, "cell!(after, chosen, waiting)", "entry: wrong arity")
        self.fault("archive!([job.nth(1).nth(2), result]) |", "", "saveQuery: unmatched")
        self.fault("for (@attempt <- checked)", "for (@attempt, @extra <- checked)", "replayDelivery: unmatched")
        self.fault("claim, decisions, *checked)", "claim, decisions, *replay)", "replayDelivery: (duplicate|unmatched)")
        self.fault("for (@saved <<- archive) {\n            replayDelivery!",
                   "for (@saved <- archive) {\n            replayDelivery!", "startDelivery: unmatched")
        self.fault("for (@saved <<- archive) {\n            replayDelivery!",
                   "for (@saved, _, _, _ <<- cell) {\n            replayDelivery!", "only entry may touch cell")
        self.fault("decline(@facts, @store, @job, out) = {",
                   "decline(@facts, @store, @job, out) = { new dead in { for (@x <- dead) { dead!(1) } } |",
                   "decline: .*cycle")
        self.fault("_ => out!(record)",
                   "_ => { new same in { same!(record) } | new same in { for (@v <- same) { out!(v) } } }",
                   "queryAttempt: unmatched")

    def test_store_and_row_producers_despite_unchanged_send_counts(self):
        self.fault('[["A", "open"], ["B", "done"]]', '[["A"], ["B", "done"]]', "initial store")
        self.fault('[["C", "waiting"]]', '[["C"]]', "store for hear")
        self.fault('[["D", "open"]]', '[["D"]]', "result store")
        for manifest in ("manifest, current", "fallback, []"):
            store = f"[revision + 1, identity, {manifest}, rows]"
            self.fault(store, store.replace(", rows]", "]"), "result store")
        self.fault("cell!(after, chosen, waiting, records)", "cell!(after, [], waiting, records)", "successor store")
        self.fault('out!("Ignored", facts, store, job', 'out!("Ignored", facts, job, job', "result store")
        self.fault('out!(kind, after, chosen, ["Buffered"', 'out!(kind, after, waiting, ["Buffered"', "result store")
        self.fault("@facts, @store, @job, @decisions <- cell", "@store, @facts, @job, @decisions <- cell",
                   "store binding")
        self.fault("@nextFacts, @chosen, @waiting", "@chosen, @nextFacts, @waiting", "result binding")
        self.fault("expectedIds!(rows, false", "expectedIds!(current, false", "rows for expectedIds")
        self.fault("selectIds!(program, tail, ids ++", "selectIds!(tail, program, ids ++", "rows for selectIds")
        self.fault('["waiting", want]', '["waiting"]', "test pairs")
