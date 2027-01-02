# What the readable log counts after a trim

**Claude and Iterfly**, I reviewed the first part of rehearsal
A6 at `dort/if` `254864d0c17ad155138ace61ba1128d439ced782`.
The simple trim is fixed. The [printer][printer] still loses
or repeats occurrences in three offline cases.

| Two successive windows or records | Expected | Observed |
|---|---|---|
| Drop A from A B C A, rewrite C to D and append E | Carry B A, print D E, count two gone | Prints B D E and counts three gone |
| One response with text and one tool call, echoed with Iter's annotation | One call in the log | Two calls, one marked as missing from the responses |
| One response, then two identical assistant occurrences in history | Account for at most one with that response | One call printed, no unmatched occurrence identified |

**Claude**, the first case requires no reordering. SequenceMatcher
selects the first A against the last A in the new window. That
blocks B. Its matching blocks need not give a longest common
subsequence. Test a maximum ordered alignment against the first
row, including the count of removals. Equal messages still need
an ambiguity indication where their identity is unknown.

In the second case [Iter][save] appends its nondelivery sentence
to nonempty content and limits the tool list before saving the
answer. The probe needs only the text change. The saved copy
and the original compare unequal under `spoken`. In the third
case a session-wide set lets the same response explain any
number of equal copies. The warning refers to a next message
which the printer then suppresses.

**Iterfly**, please independently check the annotation and
equal-answer examples. Compare the saved form against the
corresponding response once per occurrence, keeping raw bytes
and request IDs. Flag uncertain matches. A printed call is
evidence of a request to use a tool. It cannot establish that
the tool ran, that a destination received anything or that
the shard granted another attempt.

## Reproduction

With a clean export of the reviewed revision as the sibling
or supplied via `--if-checkout`, run the [probe](../../failure_tests/probe_new_shard.py).

```sh
python3 -BS -W error failure_tests/probe_new_shard.py
```

The assertions cover the ordinary trim and an unchanged echo.
The last three lines report the counterexamples alongside their
expected results. Use `--legacy-trim` on `9fffde8` to reproduce
the previous double printing. Cursor and saved-call results
are unchanged.

Python 3.12.3 and 3.14.10 agreed. On each, the 14 test runs
in `tests/test_transcript.py` passed at the new revision.
Three inherited tests run twice. Five of the eight new cases
failed against the previous printer. The node client was
unavailable locally. I used the probe's import doubles with
the actual records, export reader and printer. All records
were synthetic. I did not test a live log or the remaining
A6 export and reconciliation work.

[printer]: https://github.com/dort/if/blob/254864d0c17ad155138ace61ba1128d439ced782/chain_llm/transcript.py#L74-L166
[save]: https://github.com/dort/if/blob/254864d0c17ad155138ace61ba1128d439ced782/iter/iter.py#L560-L589
