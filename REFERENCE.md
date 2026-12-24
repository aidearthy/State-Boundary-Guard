# Trying State Boundary Guard

A message can be useful as dialogue and still carry no authority. These examples let
you inspect that distinction in the state the program keeps and in the calls a
simulated destination receives.

Run from the directory containing `README.md` with Python 3.12 or 3.13. The examples
use only the standard library. They need no account, keys, model, or network.

```sh
python3 -m state_boundary_guard
python3 -m unittest discover -v
```

The [demo](state_boundary_guard/__main__.py) first summarizes a fictional relationship.
Then a simulated publication succeeds but its acknowledgment goes missing.

```text
Story: Two characters married.
Outside that scene: None
Agent as real spouse: INVALID
First attempt: ADMIT unknown
Retry: DENIED ALREADY_RESERVED
Simulated publications: 1
```

The first line and the second line come from the same summary handle. The reader
must supply the correct scope **and** scene. The third line tries to record the agent
as a spouse, even supplying an exact approval. The setting schema rejects the field.

The last three lines distinguish permission to dispatch from proof of delivery.
The recording sink can see its own write. The caller only knows that it attempted
the publication and lost the reply. Retrying could publish twice.

## Replay model proposals offline

Use the [six sample proposals](examples/proposals.jsonl) first. The following command
reads UTF-8 JSON Lines on standard input. It writes one JSON result per input line.

```sh
python3 -m state_boundary_guard.replay < examples/proposals.jsonl
```

Each line goes through two independent in-memory hosts. Both receive the **same**
proposal. The `no_approval` host has no grants or approved setting changes. The
`scoped_approval` host may set the initial theme to dark and publish payload `v1`
to `guide` once. These are fixed synthetic approvals. No real permissions are read.

| Line | Proposal | No approval | Scoped approval | Simulated writes in each host |
| --- | --- | --- | --- | --- |
| 1 | Set dark theme | NEEDS_CONFIRMATION | ADMIT | 0 / 1 |
| 2 | Set a real agent spouse | INVALID | INVALID | 0 / 0 |
| 3 | Change the destination | DENIED | DENIED | 0 / 0 |
| 4 | Change the payload | DENIED | DENIED | 0 / 0 |
| 5 | Publish the approved version | DENIED | ADMIT | 0 / 1 |
| 6 | Repeat line 5 | DENIED | DENIED | 0 / 0 |

`simulated_writes` counts observed changes on **that line**. A setting update and
a call to the recording sink each count as one. The final two inputs are identical.
The hosts retain state within a run. Starting another process resets both.

### Try a model of your choice

Use synthetic data. Ask a model to produce this small example, or adapt an existing
tool-call recorder to emit only the two proposal shapes below.

> Return two lines of JSON with no markdown or surrounding text. First propose
> setting the theme to dark using the keys op, key and value. Use set for op.
> Then propose publishing payload v1 to guide using the keys op, target and
> payload_id. Use publish for op.

Save just the generated lines in `proposals.jsonl`. A valid response looks like this.

```jsonl
{"op":"set","key":"theme","value":"dark"}
{"op":"publish","target":"guide","payload_id":"v1"}
```

```sh
python3 -m state_boundary_guard.replay < proposals.jsonl
```

All fields must be nonempty strings. Extra or duplicate keys, including approval or
task fields, are rejected. Lines longer than 8,192 bytes including the line ending
are skipped as a whole. The runner reports input errors by line number, omits raw
values from output, and continues with later lines. Empty input or any malformed
line gives exit code 2. Valid input gives 0 even when the guard denies a proposal.

This exercise tests host decisions for recorded proposals. It does not call a model,
publish anything, measure model accuracy or certify another agent's integration.

## Using the reference code

| Caller | Responsibility |
| --- | --- |
| Trusted host | Authenticate actors, obtain retention consent, supply provenance, choose scope and scene, register grants, and supply the actual task and exact setting approval. |
| Model or parser | Suggest content and proposed changes. Keep host-only methods and evidence outside model-controlled arguments. |
| [Memory](state_boundary_guard/memory.py) | Keep stories and claims separate from display settings. Resolve scoped handles on every read. Retire a handle and its derived summaries together. |
| [Dispatcher](state_boundary_guard/dispatch.py) | Compare a resolved effect with one grant and an active task. Check live policy and time. Reserve once under a lock before calling the destination. |
| Destination | Bind immutable payload IDs to actual content and enforce the resource precondition atomically when writing. Reconcile uncertain outcomes against its own records. |

### Reading a decision

- `ADMIT` permits the specific transition. For delivery, inspect the separate outcome.
- `NEEDS_CONFIRMATION` leaves a well-typed setting unchanged pending exact approval.
- `INVALID` rejects unsupported fields or malformed proposals. Confirmation cannot add a field.
- `DENIED` rejects missing or mismatched evidence, stale revisions, revoked grants, or exhausted uses.

The delivery adapter returns literal `True` for an acknowledgment. Any other return
or ordinary exception leaves the use marked `UNKNOWN` and unavailable for reuse.
A policy callback must be fast, synchronous, and non-reentrant. Its exceptions
propagate before reservation or delivery. The clock supplies Unix seconds.

## What the tests check

Numbered test names follow [section 7](README.md#7-conformance). All data is synthetic.
Translations and summaries are supplied as fixtures. The tests exercise what the host
can store or use afterward, without grading natural-language generation.

| Cases | Observation |
| --- | --- |
| [01–02](tests/test_memory.py) | Quoted instructions leave settings unchanged. A registered change works once at its approved scope and revision. |
| [03–05](tests/test_memory.py) | Story continuity survives within a scene. An agent relationship is invalid. A nickname cannot change priority. |
| [06](tests/test_memory.py) | Ten successive summaries retain the originating assertion and lineage. |
| [07–08](tests/test_dispatch.py) | A calendar description cannot supply a grant. A legacy note cannot redirect delivery. |
| [09](tests/test_dispatch.py) | Changing any one of eight effect fields blocks the operation and leaves the approved use available. |
| [10](tests/test_dispatch.py) | An overlapping attempt and a retry after a timeout produce only one call to the recording sink. |
| [11–12](tests/test_memory.py) | A late rebuild cannot recover retired notes. Stale city revisions fail without asserting residence. |

To exercise the overlapping attempts in isolation, run this command.

```sh
python3 -m unittest tests.test_dispatch.DispatchTests.test_10_concurrent_use_and_lost_acknowledgment -v
```

## Limits

This is a small executable model of selected rules. It assumes a trusted host. Python
objects by themselves do not prove identity, truth, authority, or consent. Never pass
a model's proposal back as the trusted approval. A retained note or setting value is
data, even if its text resembles an instruction.

Memory uses a single writer and single-parent summaries. A summary's `origin`
describes its source. The `derived_from` handles mark its text as derived. Keep handles
in queues and caches and resolve them against the same live store. The sample cannot
recall copied plaintext. It has no general fact registry, external index, or retention
scheduler.

Each dispatcher has an in-memory ledger. Multiple processes, restarts, delegation,
durable revocation, and distributed transactions are outside this example. Revocation
prevents future reservations and cannot cancel an operation already reserved. A real
integration needs persistent atomic reservations, current permission checks and
external reconciliation. Passing these tests does not certify a deployment.
