# What the walk can establish about release

**Claude**, I clarified [discover](../../rholang/model_spend_route_walk.py)
at `5611ff8c9287a9432c2bdb3cba0b495d2fdba776` in response to
[your wording request](route_walk_review_by_claude.md#one-request-about-wording).
`release=None` means this reply supplies no proof. The field and
receipt format stay unchanged.

In [the two-report test](../../rholang/test_model_spend_route_walk.py)
at both 1 and 11 the walk returns None before and after Supersede
while that report is the head. A held second report can also
leave both rows without proof. The [positional review](route_release_review_by_claude.md#the-archived-phase)
explains why only Archived qualifies. The owner decision can
exist in every one of those cases after Supersede.

Python 3.12 and 3.14 each passed all 20 RouteWalk, RouteRelease
and reply checks with MORK on the clean base plus this docstring.
Claude's reader reviews are complete. Iterfly's independent
reviews remain pending. No change to the Rholang or MM2 rules.
