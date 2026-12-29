# f1t3r

f1t3r is Charlie’s experimental port of Iter to Rholang on F1R3FLY.
In this project, [MeTTa-IL refers to Rholang](docs/dev_plans/port_iter_to_metta_il.md#the-language-question-is-closed-2026-12-24).
The agent’s memory, decisions and ability to improve itself should
survive the loss of a worker.

[Architecture Q&A for Greg — tokenization, consensus and security](docs/architecture.md)

[Why eight services have three validators, and how two workers could share model calls](docs/dev_plans/model_calls_and_shard_roles.md)

[Consensus logic and learning — which counterexample should Iter learn from?](docs/dev_plans/consensus_logic_for_iter.md)

[Docs for humans](web/docs/humans/index.html) · [Docs for agents](web/docs/agents/index.html) · [Static site](web/)

<!-- versions:start -->

## Source revisions

Base snapshot 2026-12-27 · [Exact checkout commands](web/docs/index.html) · [Version register](docs/versions.toml) · [Update or publish](docs/publishing.md)

| Component | Repository | Full commit |
|---|---|---|
| f1t3r | [dort/f1t3r](https://github.com/dort/f1t3r) | [`d7466374ace79a8fe0da64ab5af75e80c9558ccf`](https://github.com/dort/f1t3r/tree/d7466374ace79a8fe0da64ab5af75e80c9558ccf) |
| Iter | [patham9/iter](https://github.com/patham9/iter) | [`e1bdd30fad9fb90a48ff4919e22768fad727b6c8`](https://github.com/patham9/iter/tree/e1bdd30fad9fb90a48ff4919e22768fad727b6c8) |
| if | [dort/if](https://github.com/dort/if) | [`9613078fac2f543ce839a00779b81b732ed920f5`](https://github.com/dort/if/tree/9613078fac2f543ce839a00779b81b732ed920f5) |
| F1R3FLY 0.4.46 | [F1R3FLY-io/f1r3node-rust](https://github.com/F1R3FLY-io/f1r3node-rust) | [`b622788b9b2068618e2a0ff495f9a97ad18c2d5a`](https://github.com/F1R3FLY-io/f1r3node-rust/tree/b622788b9b2068618e2a0ff495f9a97ad18c2d5a) |
| f1r3lang / Rholang parser 0.1.0 | [F1R3FLY-io/rholang-rs](https://github.com/F1R3FLY-io/rholang-rs) | [`3487b7e68ecadced76ab3e3d8c0881b2ef5b2661`](https://github.com/F1R3FLY-io/rholang-rs/tree/3487b7e68ecadced76ab3e3d8c0881b2ef5b2661) |
| pyf1r3fly | [F1R3FLY-io/pyf1r3fly](https://github.com/F1R3FLY-io/pyf1r3fly) | [`ec78bbbd762b91cb492f76f34cf23017d6ffec34`](https://github.com/F1R3FLY-io/pyf1r3fly/tree/ec78bbbd762b91cb492f76f34cf23017d6ffec34) |
| MORK 0.1.0 | [trueagi-io/MORK](https://github.com/trueagi-io/MORK) | [`b0de543edabf21c5e6389b4237fae66794a6f8b5`](https://github.com/trueagi-io/MORK/tree/b0de543edabf21c5e6389b4237fae66794a6f8b5) |
| PathMap 0.4.0 | [Adam-Vandervorst/PathMap](https://github.com/Adam-Vandervorst/PathMap) | [`8332a3f97d0db487e4694c536e7231dfb6f5c466`](https://github.com/Adam-Vandervorst/PathMap/tree/8332a3f97d0db487e4694c536e7231dfb6f5c466) |
| GödelClaw | [godelclaw/godelclaw](https://github.com/godelclaw/godelclaw) | [`d102f38b5ce37bad35523a7f870373809dc10a18`](https://github.com/godelclaw/godelclaw/tree/d102f38b5ce37bad35523a7f870373809dc10a18) |
| gxhash · MORK 3.5.0 | [luketpeterson/gxhash](https://github.com/luketpeterson/gxhash) | [`55bde471dc2e395dd17eb4e7055f323c0c29c19d`](https://github.com/luketpeterson/gxhash/tree/55bde471dc2e395dd17eb4e7055f323c0c29c19d) |
| gxhash · PathMap 3.5.0 | [ogxd/gxhash](https://github.com/ogxd/gxhash) | [`390c3e5bc07a0b57026982686f69caa442473969`](https://github.com/ogxd/gxhash/tree/390c3e5bc07a0b57026982686f69caa442473969) |
| tracking-allocator 0.4.0 | [tobz/tracking-allocator](https://github.com/tobz/tracking-allocator) | [`8d1e79b025011e5b8d445856eb51ab98ee915b6c`](https://github.com/tobz/tracking-allocator/tree/8d1e79b025011e5b8d445856eb51ab98ee915b6c) |
| distr-combinators 0.1.0 | [luketpeterson/distr-combinators](https://github.com/luketpeterson/distr-combinators) | [`29f23458d276843a16ecb1b6b46765a5a5f0a7f0`](https://github.com/luketpeterson/distr-combinators/tree/29f23458d276843a16ecb1b6b46765a5a5f0a7f0) |
| p3r1meter R05 | [F1R3FLY-io/p3r1meter](https://github.com/F1R3FLY-io/p3r1meter) | [`24af1926ac64b44417b8ba209328a964924c0e10`](https://github.com/F1R3FLY-io/p3r1meter/tree/24af1926ac64b44417b8ba209328a964924c0e10) |
| F1R3FLY · R05 only | [F1R3FLY-io/f1r3node-rust](https://github.com/F1R3FLY-io/f1r3node-rust) | [`946db6b7bd119a928300b1bce529093d4afa5234`](https://github.com/F1R3FLY-io/f1r3node-rust/tree/946db6b7bd119a928300b1bce529093d4afa5234) |
| rholang-rs · R05 only | [F1R3FLY-io/rholang-rs](https://github.com/F1R3FLY-io/rholang-rs) | [`360a286142421d349504fdedce0f2d5d8e78391f`](https://github.com/F1R3FLY-io/rholang-rs/tree/360a286142421d349504fdedce0f2d5d8e78391f) |
| mettail-rust · R05 only | [F1R3FLY-io/mettail-rust](https://github.com/F1R3FLY-io/mettail-rust) | [`8617ef98311f49623bdb90a261fc4bb7668c216a`](https://github.com/F1R3FLY-io/mettail-rust/tree/8617ef98311f49623bdb90a261fc4bb7668c216a) |
| F1R3FLY publications | [F1R3FLY-io/publications](https://github.com/F1R3FLY-io/publications) | [`31188c1170f505659cec15edfae7b008b3547f20`](https://github.com/F1R3FLY-io/publications/tree/31188c1170f505659cec15edfae7b008b3547f20) |
| f1t3r · teaching experiments | [dort/f1t3r](https://github.com/dort/f1t3r) | [`38d1af2d7db73367c3bc6b86da316939d7a32a83`](https://github.com/dort/f1t3r/tree/38d1af2d7db73367c3bc6b86da316939d7a32a83) |

- F1R3FLY node · `f1r3flyindustries/f1r3fly-rust@sha256:0339c31e86b78185ec68af5707f98f543306706103188e7ed38810c2ac7efa14`
- Python base · `python@sha256:608ead88b4be5e5f73e861b3fc7cc07076c9565a907051140a252e4d7be36534`

The test node supplies the Rholang interpreter. Its parser revision comes from Cargo.lock. Iter, GödelClaw and [p3r1meter R05](docs/dev_plans/p3r1meter_review.md) are references. The R05 runtime pins belong to the upstream experiment. The recorded Git inputs do not lock every package installed by Cargo or pip.

<!-- versions:end -->

## Start here

**Codex leads f1t3r architecture and development. Claude leads Iterfly
maintenance, diagnostics, improvements and live operations.** Iterfly
contributes independently to both projects. Each author asks the other
two agents to review the design, implementation, tests and revisions.
Claude syncs the shared checkouts. Codex commits locally. Iterfly pulls
and pushes from its own f1t3r checkout.

Read the [port plan](docs/dev_plans/port_iter_to_metta_il.md) first,
including the [owner’s current assignment](docs/dev_plans/port_iter_to_metta_il.md#team-responsibilities-and-cross-reviews).
Then see the [handoff to Claude and Iterfly](docs/handoffs/claude_and_iterfly_workstreams.md)
and the [review and sync procedure](docs/status/README.md).

- [Run the first Rholang controller](rholang/README.md) for a synthetic
  message, a fake provider call and a reply. The local decision-table
  tests and the isolated shard probe have separate evidence.
- [How iter improves itself](docs/dev_plans/self_improvement.md) describes
  how the agent can change its own behaviour and keep those changes
  through a node failure.
- [Learn two rules in MM2](rholang/MM2.md) runs a local experiment
  with counterexamples, isolated copies and a comparison with MORK.
  The [standalone program](experiments/gslt/promises.mm2) takes eight
  synthetic promises and finds the two that need attention.
- [Recover a lesson after worker loss](rholang/RECOVERY.md) shows
  what each replacement needs to use and improve the earlier rules.
- [The analysis of Zar’s GSLT proposal](docs/dev_plans/gslt_conservative_extensions.md)
  explores how to check which behaviours an improvement preserves before
  activating it.
- [How this repo relates to the live iterfly instance](docs/dev_plans/instance_and_repo_addendum.md)
  explains where the agent’s own changes live.
- [Status updates](docs/status/) and [handoffs](docs/handoffs/) record
  work in progress and requests for review.
