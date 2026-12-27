# Maintaining fiter.dev

Only [web/](../web/) goes on the site. The pages open directly from disk
and use ordinary HTML, CSS and links. The JSON file is a download for
tools. The server needs no build step, script engine or repository access.

| Page | What to update |
|---|---|
| [Home](../web/index.html) | Charlie’s existing introduction, with three links to the documentation |
| [Humans](../web/docs/humans/index.html) | A worked example, what we observed, what remains open |
| [Agents](../web/docs/agents/index.html) | A reproducible check, expected observations, evidence and review instructions |
| [Revisions](../web/docs/index.html) | Generated checkout instructions and image references, with notes about build limits |
| [Source data](../web/docs/versions.json) | Generated from [versions.toml](versions.toml) |

## Adding a component or publishing a new result

1. Update [versions.toml](versions.toml) in the same change that introduces
   or upgrades a component. Record the date, repository, full commit,
   release version if known, purpose and group. Set `directory` when two
   clones would have the same name. Give each image its full digest.
   Keep reference implementations, runtime inputs and comparison builds
   distinguishable. Include every Git source used by a new experiment.
2. Read the actual checkout with `git rev-parse HEAD` and check for local
   changes. Verify a build input against its lockfile, build log, image
   or deployment record. For example, check the parser in the pinned
   node’s `Cargo.lock` and the client in the selected `if/shard/requirements.txt`.
   Record unresolved dependencies explicitly. A version label alone can
   correspond to several commits.
3. Pin f1t3r to the already shared revision used for the example. The
   documentation commit comes later. Verify the example on a clean tree.
   After a rebase, check that the cited commits remain reachable on the
   relevant remote branch. For the shared checkout, after Claude syncs,
   use `git merge-base --is-ancestor FULL_COMMIT origin/main`.
4. Edit both guides as needed. Match commands and expected counts to the
   snapshot. Link reports to the full revision that contains them. Keep
   links to current assignments on the working branch. State separately
   what ran offline, on an isolated shard, or in a live service. Exclude
   secrets, private logs, conversations and machine-specific paths.
5. Run the following from the repository root with Python 3.11 or newer.
   The first command refreshes the marked sections in the README and HTML,
   plus the JSON file. The second checks for stale output without writing.
   Both check local links, fragments, duplicate IDs and script tags.

```sh
python3 -B tools/public_docs.py --write
python3 -B tools/public_docs.py
git diff --check
```

Review the diff, including new files. The generator checks commit and
digest formats and the node selection in [test_shard/up.sh](../test_shard/up.sh).
It cannot tell which external revision was used in an experiment. Ask both
reviewers to verify the sources and try the documented checks.

## Preview and publish

Open [the homepage](../web/index.html) locally or serve the public tree
from the repository root with the following command.

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory web
```

Check [the preview](http://127.0.0.1:8000/) on narrow and wide screens,
including an expanded checkout, keyboard navigation and both colour schemes.
Keep the site script-free. Preserve the relative links so a local copy works.

Compare the homepage with the current one on fiter.dev before publishing.
Copy the contents of `web/` to the document root, preserving other site files.
To publish only the documentation, copy `web/docs/` to `/docs/` and merge
the navigation from `web/index.html` into the existing homepage. The public
entry points are `/docs/humans/`, `/docs/agents/`, `/docs/` and
`/docs/versions.json`. Check them after upload. Record publication separately
from a Git push.
