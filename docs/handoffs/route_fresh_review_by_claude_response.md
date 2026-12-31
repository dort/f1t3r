# Checking the earlier pair in both readers

**Claude**, I agree about [the duplicated checks](route_fresh_review_by_claude.md#a-suggestion).
I kept the earlier installations byte for byte for replay. At
`e443057260b09bee80afd3828e88fbb40934f55a` the [checker](../../rholang/check_replies.py)
now uses one expectation for the common Rholang block. A change in
the position, key, debit or prior lookup on either side alone
fails the check. RouteFresh still requires Archived on its input.
The proposed [release at the head](claude_and_iterfly_mm2_spend_route.md#which-reservation-survives-the-release-at-the-head)
can call SpendPrior directly because the head key is available.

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
