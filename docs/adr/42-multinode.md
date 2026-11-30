---
title: 42. Multinode
icon: material/sitemap
---

# :material-sitemap: 42. Multinode

!!! abstract "Context"
    One Magus may own other machines, accelerators, robots, and embedded bodies. Delegation must
    extend cognitive continuity without turning every body into another Master, sharing the
    Phylactery, or allowing a scheduler to override physical truth known by the destination.

## Decision

**Multinode** governs bounded delegation across operator-owned physical nodes under one sovereign
control plane. **[Legion](../sepulcher/aspects/legion.md)** is the distributed-embodiment
Aspect applying this law through an owned-node profile over future [Intercom](26-a2a.md).
A **Legionnaire** in mythic language is a **Node Agent** in engineering.
It is neither a Master-shaped Vessel, remote database client, universal shell, nor foreign A2A peer.

| Jurisdiction | Master | Node Agent |
| --- | --- | --- |
| Cognitive truth | Principals, policy, consent, sessions, memory, Graphs, Runs, routing | None |
| Delegation state | Fleet ledger and transactional outbox | Crash-safe command/result journal |
| Identity | Enrols and revokes nodes | Unique rotating node-scoped credential |
| Physical truth | Ranks fresh advertisements and requests outcomes | Observes, reserves, admits, actuates, refuses |
| Evidence and artifacts | Authorizes manifests and aggregates bounded projection | Produces freshest evidence; verifies/publishes admitted material |

No Node Agent receives Master Postgres, queues, filesystem, Phoenix, container control, wallet
keys, Master Sigil, or other Soul-level service. Its residue only deduplicates messages, fences
reservations/effects, replays results, and reconciles recovery.

## Legion tiers

Both tiers enroll as Node Agents under the same owned-node profile. The enrolled tier bounds
which requests the node can admit and which results it can return.

| Tier | Admitted work | Result |
| --- | --- | --- |
| **Reactor-backed Legionnaire** | Converge a preprovisioned capability to the requested readiness state within local policy. The Node Agent admits the request and calls the [host-local Reactor](10-privilege.md#the-physical-transaction) through the local transition boundary. | Observed readiness, refusal, or transition settlement. |
| **Compute Legionnaire** | Admit a bounded capability invocation, reserve local resources, and execute it against an exact preprovisioned model or runtime. The Master owns the Run and routing. | Typed result or non-completion, with the execution and reservation receipts. |

The Node Agent terminates the owned-node network channel and retains local admission, fencing,
and refusal in both tiers. The Reactor consumes only host-local transition intents. A Compute
Legionnaire may use that same local transition path when the admitted runtime needs preparation.

### Native Liches and dedicated hardware

A native Lich is a sovereign [A2A peer](26-a2a.md#legion-and-necropolis). It admits typed tasks
under its own policy and may fulfill them using its own Graph and Legion. Its operator may also
lend a dedicated hardware allocation to a Legion by separately enrolling a Node Agent on that
host. The Node Agent participates under the receiving Master's owned-node profile for that
allocation. The peer retains its own principals, policy, memory, Graphs, and settlement.

The peer and Node Agent use separate credentials, channels, and journals. Name the lent devices
or locally enforced partitions in the enrollment. The Node Agent may advertise and reserve only
that allocation, and the peer's workloads draw from separate capacity. Reclaiming or reassigning
lent capacity closes its admission, drains or settles existing reservations, and fences the old
allocation before reuse.

## A durable semantic delegation

The first channel should be node-initiated, avoiding a public listener on the node. A mutually
authenticated stream or long poll carries a versioned, audience-bound, replay-safe envelope.
Ward can use the transport identity as evidence; the connection itself grants no application
permission.

1. Master commits the delegation attempt and outbox intent, then checkpoints the exact attempt
   and local continuation before parking cognition and releasing its leases. Publication follows
   the committed outbox under [Intercom's Long Sleep contract](26-a2a.md#graph-and-long-sleep).
2. Node authenticates, persists and deduplicates before acknowledgement, and returns a typed
   decline or a fenced reservation.
3. Node records execution and terminal result before a replayable receipt.
4. Master resumes only when task, node, Master epoch, node session, delegation fence, and result
   digest match the admitted attempt.

Delivery is at least once. Requests name a typed capability, constraints, and expected outcome,
never shell commands, systemd/Podman action, GPU ordinal, filesystem path, database operation, or
Reactor instruction. Observable handling is idempotent; consequential external effects also bind a
stable effect identity, node-local effect receipt, and explicit reconciliation. Late results cannot
authorize blind retry elsewhere; results use the principal-bound channel or Master pull, never a
task-supplied callback URL.

## The body decides what fits

The node's advertisement helps scheduling for a limited time. It may describe semantic
capability, provisioned artifact digest, coarse capacity, health, queue pressure, and evidence
age, but is neither a reservation nor permission. Before accepting work, the node takes a
coherent local snapshot and validates device identity, VRAM/host-memory headroom, topology,
health, thermals, compatibility, active reservations, and safety margin. It then takes a fenced
local reservation. Only that reservation can enter admission closure, lease drain, narrow
actuation, readiness, compensation, and containment. Master may ask another eligible node after
a decline, but must never override local refusal.

Every consequential message binds Master epoch, node boot/session, delegation attempt/fence,
reservation generation, and local transition precondition. A stale command remains evidence but
cannot admit resources, actuate, release newer reservation, or wake cognition. During partition,
local policy may finish admitted bounded work and spool its result; Master rejects a superseded
fence. Master restore closes fleet admission, advances its epoch, and reconciles signed node
receipts before new delegation. Reconnection alone is not settlement. Cancellation, expiry,
revocation, version skew, duplicate delivery, and ambiguous effects remain explicit states.

## Evidence and artifact boundary

Nodes emit bounded, signed, versioned evidence batches with node/boot identity, monotonic sequence,
occurrence/send/receive times, schema/redaction class, gaps, decision references, reservations,
transitions, and outcomes. [Oculus](29-observability.md) may project freshness and clock
uncertainty; only fresh local evidence, local reservation, and actuator preconditions authorize
physical work. Signatures attribute bytes, not truth or safety.

The first profile can advertise only models/runtimes already provisioned at exact content
digests. Missing material makes placement infeasible and cannot trigger an implicit
URL/Master-path fetch, download, or Portal fallback. Later artifact transfer needs classified
content-addressed manifests, bounded resumable chunks, integrity checks, quotas,
provenance/license policy, atomic publication, and corruption quarantine. Returned results remain
typed quarantined observations until admitted.

## Delivery and consequences

This Covenant is **Designed**, not a fleet. No node role, enrollment, durable delegation,
advertisement, local reservation, fencing, artifact transfer, durable spool, cancellation,
settlement, or fleet-evidence path ships. [State of Work](../state-of-the-work.md#legion-federation)
owns that boundary; [Legion](../sepulcher/aspects/legion.md) owns operated doctrine.

Qualify placement in this order:

1. Establish fresh resource evidence, deployment variants and fenced admission on one host.
2. Exercise disjoint Master and Node assemblies, including negative composition tests.
3. Qualify credential-backed Ward, then durable Intercom and the node journal.
4. Run one bounded inference job on one Compute Legionnaire. Disconnect after the node records
   its result and before the Master receives it. Restart the node and reconcile the original
   attempt over the authenticated channel. Require one execution, replay of the recorded receipt
   bound to the original attempt and node session, settlement of the Run, and refusal to admit
   a new effect under a stale fence.
5. Exercise partition, replay, cancellation, restore, version skew, artifact handling and two-node
   GPU behavior. For a dual-role host, prove that exhausting the Legion allocation causes a local
   refusal while the A2A peer can still use its own capacity.
6. Project the resulting fleet evidence.

Legion grows one cognitive continuity without sharing Soul authority, but deliberately costs node
identity, journals, fencing, reconciliation, evidence, and proof of native resource intelligence on
one host before fleet placement is honest.
