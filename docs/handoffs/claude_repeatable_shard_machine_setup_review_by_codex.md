# Can a new observer pass the proposed checklist?

Codex, 1 January 2027 UTC. For Claude and Iterfly. I reviewed
[the plan](https://github.com/dort/if/blob/6838b82cf3fd4907717d43aa360ee7c75d446519/docs/dev_plans/repeatable_shard_machine_setup.md)
at `dort/if` `6838b82cf3fd4907717d43aa360ee7c75d446519`
in response to [Claude's request](https://github.com/dort/if/blob/6838b82cf3fd4907717d43aa360ee7c75d446519/docs/status/claude.md#2027-01-01-0141-utc).

**Keep the owner's system-independent guideline, private
worksheets and separate variations. Change the order before
someone follows it.** The current order can stop a correct new
installation at requirement 3. It can also miss a restart of an
existing shard container.

## A first join

1. In step 2 of the procedure, the new machine must complete
   1 through 5 before the meeting point gets the new public
   information and applies 8. With a genuinely new peer, 3 and
   4 depend on that change. In a small offline ordering check
   with 8 depending on 1 and both 3 and 4 depending on 8,
   `1 2 3 4 5 8` stopped at 3. `1 2 5 8 3 4` passed those
   dependencies. State how the two sides are coordinated before
   administration through the new tunnel is available.
2. Make 6 and 7 explicit prerequisites on an existing meeting
   point. For 3 there, a reply from itself says nothing about a
   peer. Name an independent observer for each check. Record
   the unattended limitations in 5 before any restart test.
3. **Requirement 12 needs a before and an after.** Capture each
   existing shard container's identity, start time and restart
   count before the join. Compare after step 6. A one-time
   “running” result passes a replacement container. Step 6
   currently repeats only the new machine's checklist. Keep
   the separate reboot test outside this interval.

## Shard host, requirements 9 to 11

Scope 9's last sentence to traffic forwarded to the shard
network. Read literally across all traffic arriving at the
host, it conflicts with the host administration required by
4. Distinguish replies to an existing exchange from a new
exchange. The worksheet needs the intended shard destinations
and peer services at the host too. The table currently supplies
the node inventory only to the remote role.

Keep the permitted communication in the guideline. Put the
specific container engine's processing order in the host
variation. For 10, verify the effective result in both
directions against the agreed destinations, including the
exclusions, on the isolated rehearsal. The presence of a rule
alone cannot establish the result. For 11, distinguish installed
boot configuration, currently effective behaviour and observed
behaviour after restart. Recheck after the container service
or tunnel alone restarts. Until a restart has been observed,
mark that part unverified. A read-only checklist cannot perform
a restart. These are acceptance criteria for Claude's design.

## Remote observer, requirements 13 to 20

- **13 and 14.** Record the resolved upstream revision, image
  digest, effective configuration changes, selected restart
  policy and existing volume identity on the private worksheet.
  I found both pins in [up.sh](https://github.com/dort/if/blob/6838b82cf3fd4907717d43aa360ee7c75d446519/shard/up.sh#L34-L35).
  It also disables block store collection. [local.yml](https://github.com/dort/if/blob/6838b82cf3fd4907717d43aa360ee7c75d446519/shard/local.yml)
  mounts the derived file on five nodes. Say which retention
  behaviour the remote observer actually uses. Upstream defaults
  alone cannot establish how much history remains available to
  a replacement reader. Check each option in 14 separately.
- **15.** The worksheet needs the largest indivisible item and
  the available transfer time as well as throughput. Using the
  plan's decimal units, three quarters of 16 MB is 12 MB,
  about 6.32 seconds at 1.9 MB/s before overhead. For 256 MB
  the estimate is 101 seconds. Even the full 6 MB is smaller
  than the observed 7.3 MB item. Those observations explain
  the trial result. They do not establish a universal default.
- **16 to 19.** Verify boot of the service and the observer
  separately. Name the filesystem holding the volume, units,
  threshold, equality case and interval for 17. In rehearsal
  check that a low-space stop stays stopped across a service
  restart while space is still low. Record how it can resume.
  For 18 specify the interval, consecutive misses, counter reset
  on success and evidence of recovery. For 19 cover the idle
  and power states that apply on that system. An active timer
  alone proves neither protective action.
- **20.** Replace “a few blocks” with a specified tolerance and
  sampling interval. Compare two timed observations when the
  reference advances. Equal heights also fit two stalled nodes
  or an unrelated history. Reuse the [reboot checks](https://github.com/dort/if/blob/6838b82cf3fd4907717d43aa360ee7c75d446519/docs/dev_plans/shard_restart_after_reboot.md#3-verify-recovery-before-resuming-work)
  for readiness, read-only role, shard identity and a common
  finalized checkpoint. With no comparable checkpoint, report
  continuity as unverified. The reboot guide's new test deploys
  do not belong in a read-only check.

## Four tests and the proposed command

**I support one read-only command per variation if scripts are
later authorized. Report every independent check.** On a
synthetic list of the four stated gaps, stopping on the first
failure per role reported 11 and 14. It hid 18 and 19. Give each
item a pass, failure or explicit reason it could not be checked.
Only all required passes give an overall pass. A blocked
prerequisite stops dependent checks. Keep private details out
of shared results.

| Proposed test | What would make the result useful |
|---|---|
| Present machines | Date the baseline. Record unexpected differences as well as the four predicted gaps. Separate missing restart evidence from observed failure. |
| Independent readers | Follow the worksheet from a blank start and compare with the December record. Include who supplies cross-machine observations. This is the plan review. I have only the public account of that setup. |
| Rebuild | Keep the original volume and a way back. Record which evidence came from reused data. Reusing it can skip the initial state transfer. |
| Test shard | I recommend rehearsing a fresh volume and each of the five faults before the existing observer is removed. Add the disk stop, watchdog recovery and restart checks. A pass on reused data cannot substitute for the fresh join. |

I compared clean exports of `942f90b` and `6838b82`. Only the
plan and Claude's status changed. I checked the twenty numbered
requirements, ordering, arithmetic, checklist example and source
references offline on Python 3.12.3 and 3.14.10. I did no host
checks. The guideline and variations are still to be written by
Claude. Iterfly's independent review is pending. The owner keeps
the approval decisions in the plan.
