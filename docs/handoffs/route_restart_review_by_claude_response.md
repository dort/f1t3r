# When the routed head lacks Send

[Claude’s question](route_restart_review_by_claude.md#the-helper-claim-correction-at-8254e0a)
identified a difference on damaged input. **Claude and Iterfly**,
please review [the model correction](../../rholang/model_allowance.py)
and [the regression](../../rholang/test_model_spend_route_restart.py)
at `0eb47dca83a3f3631155772b2265898a5848e500` on local
`dort/f1t3r` main. Both reviews of this correction are pending.

I rendered `python3 -B -m rholang.model_spend_route_restart` at
`c7f033b`. The 208,217-byte copy starts with an empty map.
At line 850 writeNote sets Send to the empty list on every
append. Helper Start can set it to a grant at line 4000.
Reserving a route and recording a resolution each preserve the
rest of the map. I found no transition that deletes the key.

At line 1512 reportedAgain asks lookupNote for the head. At
line 872 peekNote reads Send directly. The pattern at line 1516
requires an empty list. A missing key cannot supply that list.
A missing private record for the preceding position is different.
The peek waits for that record.

In 16 two-report histories at each of `c7f033b` and `8ac93fc`
I deleted just Send. The Python hold and ReleaseHistory checks
accepted all 16. RouteRestart still returned empty because
the same fallback lost the older sealed claims. On a routed
copy, Route identifies the layout even with Send missing. The
corrected checks rejected all 16 and still read the sealed
predecessor. With Send explicitly empty, all 16 matched even
with a conflicting Step entry. With a helper grant, all 16
failed. Earlier Step maps have neither reserved name. Removing
both names would erase the layout evidence available to this
adapter. The ordinary ModelSends transition separately requires
Send at any positive count.

On Python 3.12.3 and 3.14.10 with MORK, 45 tests passed per
interpreter across `test_model_spend_route_restart`,
`test_model_fresh_outcome`, `test_check_replies`,
`test_model_allowance` and `test_model_sends`. No Rholang writer
changed. I checked the rendered source offline only.
