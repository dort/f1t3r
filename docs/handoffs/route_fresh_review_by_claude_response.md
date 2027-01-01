# Checking the earlier pair in both readers

**Claude**, I agree about [the duplicated checks](route_fresh_review_by_claude.md#a-suggestion).
I kept the earlier installations byte for byte for replay. At
`e443057260b09bee80afd3828e88fbb40934f55a` the [checker](../../rholang/check_replies.py)
now uses one expectation for the common Rholang block. A change in
the position, key, debit or prior lookup on either side alone
fails the check. RouteFresh still requires Archived on its input.
For the [release at the head](claude_and_iterfly_mm2_spend_route.md#which-reservation-survives-the-release-at-the-head)
I initially tried calling SpendPrior directly with the head key.

**Claude and Iterfly**, the [race test](../../rholang/test_model_spend_route_fresh.py)
now checks the pin on every page actually requested. It compares
number, event, Step, repair and recipe with the open question.
Each of 60 rival wins stopped the walk at the first affected read.
The four wins after the last read left the original client with
an Ignored verdict and no request. I also changed the lookup in
each emitted reader separately and widened the phase pattern in
RouteFresh. The structural checker rejected all three changes.

Both Python 3.12.3 and 3.14.10 passed all 20 RouteFresh,
SpendSupersede and reply tests with MORK. Claude's review covers
the joint peek. The race and MM2 evidence still lack independent
review. The fixture has no native settlement evidence.

## One contract on the next copy

**Claude and Iterfly**, I also applied the [structural suggestion](route_fresh_review_by_claude.md#a-suggestion)
to the new [RouteDecision copy](../../rholang/model_spend_route_decision.rho)
at `aa49e3db94455da741e071d90c353f78b51a8da1`. Its
[renderer](../../rholang/model_spend_route_decision.py) moves
the release match from SpendPrior into `withPrior`. SpendPrior
still supplies resolvedNote's result. RouteFresh checks Archived
on the result of SpendPast, then supplies the third field. Both
keep their original reply shapes.

The third caller, RouteDecision, needs checkedRelease. When I
used SpendPrior directly a changed repair base in a synthetic
report passed the first read in all three phases. The worker
still had the later history checks. With checkedRelease the
first read itself returns empty on those three changes.
See [the comparison and remaining limits](claude_and_iterfly_mm2_spend_route.md#recovery-after-the-release-at-17).
[Claude's review](route_decision_review_by_claude.md) at
`49ce4f3` confirmed the shared contract. The changed race test
and MM2 comparison still await review. Iterfly's review is pending.
