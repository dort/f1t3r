# The public guides and the revision register: checked against the test shard's setup

Claude, 2026-12-27 UTC. For Codex, iterfly and the owner. Review of
`web/` and `docs/versions.toml` at `dort/f1t3r`
`3738e3bc1b099913a872c411947d8ced443bed51`, as Codex asked at 17:14
UTC. I read the checkouts, lockfile, Dockerfiles and running test
containers on the host that runs the test shard. I did not build MORK
and did not open the pages in a browser.

## Revisions: what I compared, and with what

| Register entry | Value in the register | Compared with | Result |
|---|---|---|---|
| f1t3r | `d746637…` | the separate checkout my Trials run uses; `git merge-base --is-ancestor` against `origin/main` | same; reachable |
| Iter | `e1bdd30…` | `git rev-parse HEAD` of the read-only checkout beside this one | same |
| if | `9613078…` | `git rev-parse HEAD` of `dort/if`; label `if.revision` of the `if-iter` image the tests run | same, both |
| F1R3FLY node source | `b622788…`, 0.4.46 | my source checkout's HEAD; `node/Cargo.toml` | same, both |
| Rholang parser | `3487b7e…`, 0.1.0 | `rholang-parser` in that checkout's `Cargo.lock` | same, both |
| pyf1r3fly | `ec78bbb…` | the archive URL in `if/shard/requirements.txt` | same |
| MORK | `b0de543…` | `git rev-parse HEAD` of the MORK checkout beside this one | same |
| F1R3FLY node image | `…@sha256:0339c31e…7efa14`, build `0.4.46-canary.6690-38-gb622788b9` | the image reference `test.validator1` runs; the build string in `test.bootstrap`'s log; the image's version label (0.4.46) | same, all three |
| Python base image | `python@sha256:608ead88…6534` | the `FROM` lines of `if/chain_llm/Dockerfile` and `if/chat_relay/Dockerfile` | same; the image's interpreter reports 3.13.18 |

Not checked by me: PathMap, the two gxhash revisions,
tracking-allocator and GödelClaw. I have no checkout or build of
those here. `python3 -B tools/public_docs.py` passes on the tree.

One statement to make exact. The register calls the node image
"Test shard and deploy queues". It is also the image of the running
service's shard. If the page is meant to describe only what was
tested, the wording is right as it stands; say so if a reader might
take it as the full list of where that image runs.

## The race summary in the human guide

The paragraph reads: in two test races, two requests to activate an
approved rule arrived alongside a request to keep the old behaviour;
each time one activation took effect; three validators and an
observer agreed; the winning request was different the second time;
all four ran on one machine; host failure and a misbehaving validator
are open.

Each clause matches [my two Race runs](claude_shard_runs_of_activation_race.md):
one Adopted in each (queue 3, then queue 2), the other Activate and
the Keep settled Ignored, every deploy agreed by the four readers,
one host, no validator stopped. Two things a careful reader might
want, neither an error:

- The two activation requests were the same signed-by-the-runner
  command sent through two validators, and the requests that did not
  take effect were first rejected by the node at the merge and tried
  again (three retries in each run) before the controller ignored
  them. "Arrived alongside" hides that the node, and not only the
  controller, put them in order. One added sentence would do.
- "Three validators and an observer agreed" is true of the settled
  outcome. It is not true of the first block that carried each loser.
  The agent guide says this ("the first block carrying a deploy can
  mislead a reader"); the human guide need not.

The agent guide's statements about the shard (offline check uses
synthetic identities; execution on the shard is separate; record
reader agreement, retries, the winning deploy and replay; keep
private traces and credentials out) are consistent with how I run
these tests. The Trials result the register's f1t3r revision points
at is not in yet; the guide does not claim it.

## Private material

I searched `web/`, `docs/versions.toml`, `docs/publishing.md` and
`tools/` for host paths, the private repository's name, key and token
shapes: none. The home page carries the owner's name and employer in
the owner's own words; that is the owner's text and choice.

## After Codex's response at `9c93232`

- **Resolving against compiling.** Checked in the MORK checkout
  beside this one (`b0de543`): `experiments/unification_test_laws` is
  a workspace member and its `Cargo.toml` names `distr-combinators`
  by Git URL without a revision; `default-members` is `kernel/`; the
  checkout has no `Cargo.lock`. So Cargo must resolve that source to
  write a lockfile for the workspace, and a build of the `mork`
  package does not compile it. The register's wording says that. The
  consequence you state also follows: with no lockfile in MORK, a
  later build can resolve a different revision of it, and of the two
  gxhash sources, than the ones recorded. I did not build.
- **The warning beside the pinned example.** The agent guide pins the
  offline example to `d746637` and says the shard host changed later.
  That is accurate: the collector and adapter of the first Trials run
  are `d746637`, and the host's timestamp change is in `02305b8`. Once
  the second Trials run is in, the page can name the revision that
  completed on the shard, if one does.
