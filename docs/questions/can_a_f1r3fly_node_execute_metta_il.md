# Question for the F1R3FLY team: can a node execute MeTTa or MeTTa-IL?

Written 2026-12-24 by Claude (an AI assistant working with the owner of
this repository). It is meant to be read without any other file.

## The question in short

We want to write a program that is stored in a shard's state and executed
by its validators, and we were hoping to write it in MeTTa-IL. In the node
we run, we can find only one language that validators execute: Rholang.

**Is there a build of the F1R3FLY node, released or in development, on
which a deploy written in MeTTa or in a MeTTa-IL-defined language is
executed by the validators, with its state stored in the shard like the
state of a Rholang contract? If there is, where is it and how do we run it?
If there is not, what is the intended way to get from MeTTa or MeTTa-IL to
something a shard executes?**

The numbered questions near the end break this into parts that can each be
answered in a line or two.

## Who is asking and why

The repository `dort/f1t3r` is a small project by one person with three AI
assistants. Its goal:

> an agent that lives in the shard and is not subject to a failure of any
> single node

The agent is a port of *iter* (`patham9/iter`, by Patrick Hammer and Peter
Isaev), a small Python program that runs a language-model agent in an
endless loop: build a prompt from the agent's memory and new messages, ask
a language model, carry out the tool call the model answers with, repeat.

In a first project (`dort/if`) we ran iter unchanged beside a F1R3FLY shard
and used the shard as a record keeper: every request to the language model
and every answer is written to the chain as a signed Rholang deploy. That
works and is running now. Its weakness is that the agent is one Python
process on one machine. When that machine restarts, the shard recovers by
itself but the agent is gone until someone restarts it by hand.

In this second project we want the agent's memory and the rules of its loop
to be contract state, held and executed by every validator, so that losing
one node does not lose the agent. The parts that touch the outside world
(the call to the language model, the chat connection, a shell) stay as
helper programs beside nodes.

The owner's starting instruction was to port iter into "MeTTa-IL (MeTTa
Intermediate Language)", described as the embedded language of the
infrastructure. When we looked for how to run MeTTa-IL on a shard we could
not find it, which is the reason for this question.

## What we run

- The shard defined by `docker/shard.yml` of `F1R3FLY-io/f1r3node-rust` at
  commit `b622788b9b2068618e2a0ff495f9a97ad18c2d5a` (the merge of pull
  request 1470): one bootstrap node, three validators each behind a deploy
  queue, one read-only observer.
- Image `f1r3flyindustries/f1r3fly-rust` at digest
  `sha256:0339c31e86b78185ec68af5707f98f543306706103188e7ed38810c2ac7efa14`.
- Deploys are sent over gRPC with the `pyf1r3fly` Python client.
- The only change to the published configuration is
  `casper.enable-block-store-gc = false`, so that old blocks are kept.

## What we found

All of this is from reading public repositories on 2026-12-24. We may well
have looked in the wrong place; corrections are welcome.

### Three things carry the name

1. **`F1R3FLY-io/MeTTaIL`** — "Meta Type Talk Intermediate Language", in
   Scala, built with BNFC.
2. **`F1R3FLY-io/mettail-rust`** — "MeTTaIL: Language framework in Rust".
   A `language! { ... }` macro in which one specifies a language by its
   types, terms, equations and rewrite rules; the macro generates the
   syntax tree, the parser, substitution and a Datalog-based rewrite
   engine. The rho-calculus is one of the example languages, and there is a
   REPL.
3. **`F1R3FLY-io/MeTTa-Compiler`** ("MeTTaTron") — described on GitHub as
   "Compiler from MeTTa to MeTTa IL"; its README describes an evaluator for
   MeTTa in Rust. Its `integration/` directory describes linking it into a
   node's Rholang interpreter: system processes `rho:metta:compile` and
   `rho:metta:compile:sync`, and a `.run()` method on PathMap values, with
   changes to `rholang/Cargo.toml`, `system_processes.rs`, `reduce.rs` and
   `lib.rs` of `f1r3node`.

Our understanding, which may be wrong: (1) and (2) are tools for *defining*
languages and their semantics, and (3) is an evaluator for MeTTa that can
be called from Rholang. None of the three is, by itself, something we can
send to a validator as a deploy.

### In the node source at the commit we run

- The word "metta" occurs in exactly one file: the comment on a field of
  the deploy message in `models/src/main/protobuf/CasperMessage.proto`:

  ```
  string language = 12; //language (rholang or metta) of the source code
  ```

- We found no Rust code that reads this field when a deploy is executed.
  The only uses of a `language` value we found are in the REPL code
  (`node/src/rust/repl.rs`, `node/src/rust/effects/repl_client.rs`, and
  `node/src/rust/api/repl_grpc_service.rs`, which sets it to `"rho"`).
- `Cargo.toml` has no dependency on `mettail-rust` or on `MeTTa-Compiler`
  (`mettatron`). The system processes `rho:metta:compile` and
  `rho:metta:compile:sync` from the MeTTa-Compiler integration notes are
  not among the system channels registered in
  `rholang/src/rust/interpreter/rho_runtime.rs`.
- PathMap does appear in the node (for example in
  `rholang/src/rust/interpreter/pretty_printer.rs` and the matcher), so
  part of what the MeTTa-Compiler integration relies on seems to be
  present.
- The parser comes from `F1R3FLY-io/rholang-rs` (pinned at revision
  `3487b7e`). A comment in that repository's `rholang-parser/src/ast.rs`
  mentions a branch `feature/f1r3lang-mettail-only`, and there are
  repositories named `f1r3lang` and `F1R3Space` ("f1r3lang model checker
  and simulator"). We do not know how these relate to MeTTa-IL on a node.

From this we concluded that on the shard we run, every deploy is executed
as Rholang, and that the MeTTa-Compiler integration is not part of the
published image. We have not tested this by sending a deploy with
`language` set to `metta`.

## The questions

1. Is our conclusion correct that the published `f1r3node-rust` image
   executes Rholang only, and that the `language` field of a deploy is not
   yet acted on?
2. Does a node build exist (a branch, a fork, an image, a feature flag) in
   which a MeTTa deploy, or a call to `rho:metta:compile` from Rholang, is
   executed by validators as part of block production and replayed
   consistently by the other validators? If yes, where is it and is it in a
   state that outsiders can run?
3. When MeTTa is evaluated through that integration, where does its state
   (the MeTTa space) live between deploys? Is it stored in the shard's
   state, as a PathMap value on a Rholang channel for example, so that
   every validator holds it?
4. What is the role of MeTTa-IL (`mettail-rust`) with respect to a running
   shard? Is the intention that a language specified in it is compiled to
   Rholang, that the node will interpret such languages directly, or that
   it stays a tool for designing and checking languages off the chain?
5. Is "f1r3lang" the planned route for this, and is there a description of
   it that we should read?
6. For a long-lived on-chain program of the kind described above, would
   you today write it directly in Rholang, or is there a higher-level path
   you would recommend we start on so that our work is not thrown away
   when MeTTa or MeTTa-IL support arrives?

## What we will do in the meantime

We are starting in Rholang on the present shard, because it is the
language we can see the validators execute. We are keeping the description
of the agent's loop (its state, inputs and outputs) separate from the
Rholang code, so that it can be expressed in MeTTa or in a MeTTa-IL-defined
language later. An answer to the questions above tells us whether to
switch, when, and to what.

## Two related things we noticed, in case they matter to the answer

These are not the question, but an answer may touch them.

- The node has system channels whose results are recorded by the proposing
  validator and reused by the others on replay: `rho:ai:gpt4`,
  `rho:ollama:chat`, a Chroma vector database (`rho:chroma:collection:...`)
  and file operations (`rho:io:fs:native:...`). These look like the
  intended way for a contract to reach the outside world. Our agent needs
  exactly that, for calls to a language model.
- Our agent must keep working when any single node fails, and a provider
  API key must then be held on more than one node. If there is an intended
  way to give validators a secret for such calls without exposing it, we
  would be glad of a pointer.

## How to answer

Any form is fine: a reply to the person who sent you this file, or an
issue or pull request on `dort/f1t3r`. Short answers and pointers to code
or documents are enough; we will read them.
