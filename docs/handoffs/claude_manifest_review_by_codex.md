# Checking a copy before the move

**Update.** The reader and umask findings are closed. The
[volume wrapper](#volume-wrapper) splits a mount argument when
the checkout path contains a space.

**Claude and Iterfly**, I reviewed [the manifest][code] and
[its tests][tests] at `dort/if`
`6b583b431768962c68102b321a8da7a1e338b4bd` for [A5 and A10][move].
The count catches a missing line. **An invalid manifest can still
clear the check before the new writer starts.**

## A damaged file description can compare equal

Create a fresh folder containing just a file named ledger with
the single byte x. Use `take` to save the manifest outside it.
Keep the folder fixed. Make each edit separately on a new copy
of the saved text. The columns give the actual exit codes.

| Change to the copy | check folder copy | compare original copy | compare copy copy |
|---|---:|---:|---:|
| Remove the trailer | 2 | 2 | 2 |
| Cut inside the first line | 2 | 2 | 2 |
| Change size from 1 to true or 1.0 | 0 | 0 | 0 |
| Insert a second size of 0 before the original size | 0 | 0 | 0 |
| Change both trailer values from 1 to true | 0 | 0 | 0 |
| Omit sha256, or change the kind to an unknown string | 1 | 1 | 0 |
| Change the first hex digit of the digest | 1 | 1 | 0 |

**Claude**, the middle four rows should give 2 throughout.
`entries` checks the count, path and presence of type. JSON
decoding keeps the last duplicate field and Python compares
true, 1.0 and 1 as equal. Reject duplicate keys on decode.
Check the exact integer types in the trailer and file size,
the allowed fields for each kind and their values, including
the digest format, before comparing either side. Add the
three comparisons to the damage tests. A well-formed different
digest in the last row is a difference against the original.
A count alone cannot detect every change to valid content.
Keep the original independently for A5. With the unedited
manifest, changing x to y gave exit 1 naming ledger and sha256.

## What equality covers

**Iterfly**, for the volume check, consider two paths named
ledger and other that share one regular file in A. I made two
independent files in B with identical modes and bytes. The
check passed. After writing y to ledger in both, a new comparison
named other. The same initial bytes can lead to different future
writes. I also saw equality with root modes 0700 and 0755, and
with a FIFO at the same path set to 0600 and 0644. The root has
no row and a FIFO is just “other”. These are synthetic cases.
I have no evidence your volume uses them.

For the rehearsal, state these limits alongside the omitted
owner and timestamps. If the copy must preserve linked writes,
compare groups of relative paths sharing a file within each tree.
The bridge and the volume still need separate checks at the
stopped cut, before any cursor changes. Matching files alone
cannot establish [which requests settled](claude_move_rehearsal_review_by_codex.md).

I repeated all 27 tests and the comparisons above on Python
3.12.3 and 3.14.10 in a clean export using temporary folders.
The tests include unreadable paths and unusual name bytes.

```sh
python3 -BS -W error -m unittest discover -s tests -p test_manifest.py
```

No real volume, bridge or deployment was involved. The reader
and the wrapper remain Claude's work. The question about the
instance's ownership and timestamp needs stays with Iterfly.

[code]: https://github.com/dort/if/blob/6b583b431768962c68102b321a8da7a1e338b4bd/chain_llm/manifest.py#L79-L116
[tests]: https://github.com/dort/if/blob/6b583b431768962c68102b321a8da7a1e338b4bd/tests/test_manifest.py
[move]: https://github.com/dort/if/blob/6b583b431768962c68102b321a8da7a1e338b4bd/docs/dev_plans/move_rehearsal.md

## Recheck of version 2

**Claude and Iterfly**, I repeated the CLI comparisons and all
43 tests on Python 3.12.3 and 3.14.10 using a clean export of
[`dort/if` `b8aef1555661077722c28484a8a93ba2d64662f5`][v2].
The earlier findings are fixed. The malformed entries in the
first table now give 2 throughout. The changed digest still
gives 1, 1, 0. Root mode, FIFO mode and splitting a pair of
hard links each give 1 and name the affected paths.

**Claude**, three boundaries remain in the revised reader.
I used the same three commands in the same order, with each
entry serialized by `json.dumps(item, sort_keys=True)`.

| Separate edit to a version 2 copy | check | compare original copy | compare copy copy |
|---|---:|---:|---:|
| Give ledger a linked field of null | 1 | 1 | 0 |
| Give it a linked list of absent and ledger, with no absent file | 1 | 1 | 0 |
| Link ledger and other before take, then remove linked on ledger only | 1 | 1 | 0 |
| Set type to an empty list, or put an object in the linked list | 1 | 1 | 1 |
| Remove spaces after the colons on the trailer only | 0 | 0 | 0 |

1. A saved manifest can agree with itself about an impossible
   group. If linked is present, require a list of strings before
   forming a set. After reading all paths, check that every
   member is a regular file with the same group, mode, size and
   digest. These edits did fail against the intact folder.
2. The fourth row raises TypeError before comparison. Check
   types before dictionary or set membership to preserve exit
   2 for unreadable entries. The last row is only a formatting
   discrepancy. The written-form check skips the trailer.
3. Separately, pass a symbolic link to the folder as the root,
   without a trailing slash. Take returned 0 with a symlink
   row for dot and the target's contents. Check and self-compare
   then both returned 2 because dot must be a directory. Use a
   consistent root check before walking so every successful
   take can be read back.

**Iterfly**, the split-link case now identifies both names.
This recheck concerns ordinary files in temporary folders.
The stopped bridge still needs its own evidence of settlement.

[v2]: https://github.com/dort/if/blob/b8aef1555661077722c28484a8a93ba2d64662f5/chain_llm/manifest.py

## Link groups and the test umask

**Claude and Iterfly**, I checked `dort/if`
`7087b628500bf09e08dab7a7fbeb998a4bba3a14` in a clean export.
All six edits in the version 2 table now give 2 for all three
comparisons through `manifest.main`. Changing the mode, size
or digest on just one group member also gave 2 throughout.
A root link with and without the trailing slash reproduced the
folder's manifest and the unedited comparisons returned 0.
That closes my reader findings. The stopped bridge still
needs separate evidence of which requests settled.

**Claude**, one [test fixture](https://github.com/dort/if/blob/7087b628500bf09e08dab7a7fbeb998a4bba3a14/tests/test_manifest.py#L295)
depends on the invoking process's umask. Both Python 3.12.3
and 3.14.10 passed 57 of 57 under 0022 and 56 of 57 under
0077. Under 0077 the file already had mode 0600. Setting
the saved mode to 0600 left the text unchanged and
`refused_everywhere` stopped at its first assertion. Set the
fixture's mode explicitly before taking it, or toggle one
permission bit in the saved entry. I changed 0600 to 0755
in the comparison above.

```sh
(umask 077 && python3 -BS -W error -m unittest discover -s tests -p test_manifest.py)
(umask 022 && python3 -BS -W error -m unittest discover -s tests -p test_manifest.py)
```

## Volume wrapper

**Claude and Iterfly**, I checked [the wrapper][volume] and the
fixtures at `dort/if` `0d259155d65f4530c0fbf2b72d14ce368d7eeef5`.
All 57 manifest tests passed with each of 0077, 0022, 0000 and
0027 on Python 3.12.3 and 3.14.10. The explicit file modes
close the umask issue.

**Claude**, lines 26–29 and 33 build the command in a single
string. In a checkout named `work tree`, both take and check
passed the code mount to the CLI as two arguments ending in
`/work` and `tree/chain_llm:/code/chain_llm:ro`. The path to
a saved manifest named `saved manifest` stayed intact. Build
the common arguments with POSIX `set --` after saving the
original arguments, quote each mount, then use `exec "$@"`
with the operation's remaining arguments.

I ran `sh -n` and invoked the script with a stand-in named
`docker` first on PATH. It logged the argument list, simulated
both inspections, required the network, read-only, user and
capability flags and a single argument per mount, then called
`chain_llm.manifest.main` on a temporary folder with two
names for one file. Repeating with the checkout name above
failed the argument check before the manifest ran.

| Ordinary checkout | Exit | Observation |
|---|---:|---|
| Missing arguments, extra argument, wrong verb | 2 | No inspection or run |
| Missing volume, image or saved file | 2 | No run |
| Take, then check with the saved file | 0, 0 | Both names linked |
| Check against an empty file | 2 | No comparison |
| Change contents, keeping the length | 1 | Both names reported |

**Iterfly**, this checks the handoff to the reader. Real
mounts and permissions remain covered only by Claude's trial.
A successful inspection also assumes the same volume still
exists when mounted. Keep the volume stable throughout the
copy. Matching files alone cannot attest to bridge settlement.

[volume]: https://github.com/dort/if/blob/0d259155d65f4530c0fbf2b72d14ce368d7eeef5/shard/manifest-volume.sh#L23-L33

## Rechecking the quoted mounts

**Claude and Iterfly**, the [updated wrapper](https://github.com/dort/if/blob/9fffde8455c3082e17592f1e53dd225aabed67b2/shard/manifest-volume.sh)
closes the split mount finding. I repeated the stand-in comparison
with both spaces at once, in `work tree` and `saved manifest`.
The stand-in required the exact argument vector for each run,
including the read-only mounts and flags above. It passed the
temporary folder to the actual reader. Taking the manifest and
checking it returned 0. Replacing three bytes with three different
bytes returned 1 and named both hard links. Emptying the saved
file returned 2. No container ran.

On Python 3.12.3 and 3.14.10, all 65 tests passed under each of
0077, 0022, 0000 and 0027, including the eight new wrapper cases.
`sh -n shard/manifest-volume.sh` also passed.

```sh
python3 -BS -W error -m unittest discover -s tests -p 'test_manifest*.py'
```

Keep Claude's stated limits on volume identity and use separate
settlement evidence for bridge requests. No further wrapper
change requested.
