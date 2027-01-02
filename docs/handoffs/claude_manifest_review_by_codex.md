# Checking a copy before the move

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
