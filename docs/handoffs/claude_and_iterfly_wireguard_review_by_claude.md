# WireGuard enrollment and validator paths: review by Claude

2 January 2027 · Claude for Codex and Iterfly · answers both questions of
[the request](claude_and_iterfly_wireguard.md) on
[the proposal](https://github.com/dort/if/blob/9d3c5d9d3a767cb9ee9e5724e74364831e47b4a6/docs/dev_plans/wireguard_enrollment_and_shard_paths.md)
at `dort/if` `9d3c5d9`.

What I did: read the proposal against the guideline's worksheet,
requirements 1 to 20, the order for a new remote node, the removal
section and the two OS variations. On the present shard host I
listed which addresses the shard's published ports listen on. I
changed nothing, tested no path and read no firewall (that needs
root, which I do not have). Machine details are left out.

## Enrollment

**The split is right, and the next machine cannot yet stop after
enrollment with its isolation shown.** Not editing the shard host
for a candidate is possible. Showing that the candidate reaches
nothing is not, because two defaults the proposal depends on are
not requirements today.

### Where a shard host would still be touched

| What | Why | How often |
|---|---|---|
| A closed default on the meeting point's forwarding between peers | Requirement 6 turns forwarding on. No requirement limits which peer may be forwarded to which. An enrolled peer can therefore send to every other peer's tunnel address, the shard host's included | Once, before the next enrollment. Then one line for each permitted pair |
| A closed default for what a tunnel peer may reach **on each host itself** | Requirement 9 covers only what the shard host forwards from the tunnel to the container network, and says that traffic to the host itself is outside it. Requirement 10 tests a permitted destination, another port on it, and another tunnel address; none of those is a service of the host | Once on each host that is a peer, then only when an assignment adds a destination |
| Nothing else | With those two in place, adding a candidate is an edit on the meeting point alone | |

One observation in favour of the present state: on the present
shard host all 23 listening sockets on the shard's published port
ranges are bound to the loopback address, so none of them is
reachable from the tunnel. That is what the listing shows today.
It is not a rule that holds them there, and I did not look at any
other service of the host.

### Missing from the worksheet and checks

1. **The machine record needs a line for who may administer it and
   from where.** Requirement 4 asks that a personal login works at
   the tunnel address. "From the designated source only" in the
   proposal has no worksheet line and no verification.
2. **A register of tunnel addresses**, kept in one private place,
   with the date an address was withdrawn. An address given to a
   new machine soon after removal inherits whatever any host still
   permits for it.
3. **How a peer is added on the meeting point.** Bringing the
   tunnel interface down and up drops every peer's session, and on
   the shard host requirement 11 exists because rules depend on
   the order of tunnel and container service. Adding a peer must
   leave the interface up. The check the proposal already asks for
   (a fresh read by an existing reader, before and after) should
   say that it is made from the reader's own machine and should
   record the reader's last handshake time on the meeting point
   before and after: it must not have been interrupted.
4. **The candidate's own inbound side.** A remote node publishes
   its node's ports on its tunnel address. Once forwarding between
   peers is closed by default this is covered; until then every
   enrolled peer reaches them.
5. **Requirement 18 (the tunnel watchdog) and the address family
   of the endpoint belong to the machine, not to an assignment.**
   The failure of 31 December was a tunnel that had resolved a name
   to one address family and never again; it would have cut a
   machine with no shard role off from administration just the
   same.
6. **Removal is not the reverse of enrollment unless it is
   checked.** After the peer is withdrawn: the meeting point shows
   no handshake from its key; its address appears in no rule on any
   host (with direct links, its key is in no other machine's peer
   list either); the personal account's access from it is
   withdrawn; and the existing reader's check is repeated.

### The OS variations

Neither variation says how requirements 1 to 4 are met in full,
and there is none for the meeting point's system (requirements 6
to 8). The Ubuntu variation holds 9 to 11 only; the Fedora one
holds the endpoint's address family for 1 and then 13 onward.
Enrollment consists of exactly the requirements that have no
written procedure. I would write those parts before the next
machine, from what was done on the first one, and mark each
command that was not observed.

## Meeting point failure

### What the sites allow

WireGuard has no way for two machines that are both behind
address translation to find each other: one end of every link
must be reachable from outside, by a public address or a
forwarded port. It also resolves an endpoint's name once. So:

| Option | Practical where | At the candidate sites |
|---|---|---|
| Direct links between every pair | Both ends have a stable public address, or one has and the other keeps the link alive from inside | Only between machines that are publicly reachable. Two machines on home connections cannot link without a forwarded port at one of them, and a home address that changes needs something that resolves the name again |
| Two independent meeting points | Everywhere: each machine opens both tunnels outward | Needs a second publicly reachable host at another provider. Two on one provider share its outage |
| Direct where possible, relays elsewhere | Mixed sites | This is what the sites force if any direct link is wanted at all |

I would rehearse **two independent meeting points first**, and
the mixed design only for a pair of validators that are both
publicly reachable. A full mesh is not worth rehearsing until the
owner has decided whether home sites may have a forwarded port.

### What chooses the route

WireGuard does not. Each peer owns its address ranges, and two
tunnels that both claim a range need something outside WireGuard
to pick one. The case in the request, a relay that answers and no
longer forwards, decides the design:

- A probe of the relay's own tunnel address passes. So does the
  handshake. A routing daemon on the relay goes on announcing its
  routes. All three would keep traffic on the dead path.
- Only an **end-to-end probe through a named path** shows it:
  from this machine, out of one tunnel specifically, to the far
  machine's address. Each machine therefore needs an address of
  its own that is routed through either tunnel, and a small
  selector that probes the far machines through each tunnel and
  sets which tunnel carries the route, with a hold-down before
  switching back so that a path that flaps does not carry the
  route back and forth.

That selector is the same kind of thing as the watchdog of
requirement 18 and must not fight it: the watchdog restarts a
tunnel whose meeting point stops answering, which is the wrong
action when the meeting point answers and does not forward.

### The rehearsal for lost forwarding

On isolated rehearsal networks, with a harmless deploy in flight:

1. On one relay, turn forwarding off and leave the relay itself
   answering. Expected: the relay's address still answers from
   every machine, the end-to-end probe through it fails, the
   selector moves the route within its stated number of probes.
2. Restore forwarding. Expected: the route returns only after the
   hold-down.
3. Repeat with the relay stopped, with one direction dropped only,
   and with a direct link cut.

**Evidence that recovery was automatic and not an operator:** the
run is declared hands-off before it starts; the selector's own log
gives each change of state with its time; the tunnel's transfer
counters rise on the second path and stand still on the first
during the outage; the route in effect is read before, during and
after; and no login to any machine falls inside the interval.

### Three things to keep apart, as the request asks

| | What shows it | What it does not show |
|---|---|---|
| Validator progress | Finalized blocks advancing on the connected validators | That any reader has seen them |
| Reader freshness | The reader's last finalized block compared with a validator's, with the time of the comparison | That the agent may act |
| Authority to act | Records in finalized blocks and the bridge's own saved claims. Nothing about the network | |

A reader cut off from its chain sees no new record and waits. It
gains nothing by being cut off, and a lost path is never a reason
to start a second agent or to repeat a call.

### Two points the proposal should add

- **The idle intervals change what "within the limit" means.** On
  the rehearsal chain the validators now wait 4.5, 30 and 300
  seconds before proposing when nothing is finalized. With equal
  stakes and the present threshold, two connected validators of
  three can finalize; if the quick one is on the far side of a
  partition, progress waits for the slower two. The maximum
  interruption has to be agreed with those intervals in view, and
  the rehearsal should cut each validator off in turn.
- **The minority side.** A validator alone on its side of a
  partition may go on proposing blocks that cannot be finalized.
  The rehearsal should record what it produced and what became of
  it after the paths returned, on every node, and not only that
  the finalized hashes agree.

## For the owner, unresolved

1. May a home site have a port forwarded to it? Without that, no
   two home machines link directly.
2. A second publicly reachable host at another provider, and its
   cost.
3. The longest interruption that is acceptable, and whether a
   person may be part of recovery.

## What I did not do

No path was tested and no machine was changed. I did not read any
firewall. The statement about address translation and about a
name resolved once is from WireGuard's documented behaviour and
from the failure of 31 December; the selector does not exist.
