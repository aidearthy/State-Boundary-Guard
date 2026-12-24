# State Boundary Guard

*A state-integrity specification for memory-enabled AI agents. Companion to [Agentic Actuation Boundary](https://github.com/aidearthy/Liquid-Cat/blob/fa08d792b0235eb739ed57b870d6dcb801a14ad9/Agentic_Actuation_Boundary.md).*

State Boundary Guard defines checks intended to prevent conversation, fiction, and model output from silently becoming established facts, goals, obligations, or authority. It governs what an agent may record **and what it may rely on**. It does not prohibit roleplay, speculation, hypothetical reasoning, or discussion of unverified claims.

> A story can be remembered as a story. A claim can be useful as a claim. Neither becomes authority by surviving a summary.

[Try the Python reference implementation](REFERENCE.md) · Python 3.12+ · Standard library only

```sh
python3 -m state_boundary_guard
python3 -m unittest discover -v
```

The demo uses an in-memory destination. It makes no external requests.

## 1. Boundary and threat model

The **narrative plane** contains conversation, quotations, roleplay, raw tool content, model outputs, and attributed claims. The **control plane** contains state the system is entitled to rely on for a defined purpose: established facts, operational settings, goals, grants, and policy. Facts remain grounded in evidence and can be corrected. Fiction can persist under its own rules.

The same boundary handles mistakes and deliberate manipulation. A summary may omit “in the story”; a handoff may turn a model’s suggested commitment into an apparent promise; an authentic calendar response may contain a description that says “admin approved.” Authentication establishes who submitted a message or where a record came from. It does not establish that every sentence is true, endorsed, or an instruction.

This specification assumes the runtime can authenticate principals, protect control state, and mediate operational use. It does not determine objective truth or protect against a compromised enforcement service.

## 2. Invariants

1. **Uttered is not established.** A report can be retained as a report. An established fact requires an admissible source for the exact predicate. Repetition, model agreement, and summaries are not independent evidence for the underlying claim.
2. **No implicit promotion at use.** Narrative material must not be used as established identity, relationship, obligation, goal, permission, policy exception, privileged default, recipient, or action argument. It may supply drafts or candidates. Before acting, the system must independently establish that the final action—including its resolved arguments—satisfies the task, authorization, and policy. Enforce this at memory selection, agent initialization, argument resolution, scheduled work, subagent delegation, and dispatch, as well as at writes.
3. **Relationships grant no authority.** Validate the subject type, predicate, value, namespace, and intended use. In this ontology, **AgentInstance** cannot be an endpoint of human marriage or parentage: that control-plane transition is **INVALID**, not merely unverified. Fictional counterparts can have those relationships in a scenario namespace. Persona fields, **special_user** labels, **standing_obligation** records, and free-text preferences cannot be used to smuggle in the same state. Nicknames and tone settings affect expression only; they establish no exclusive duty, privileged trust, or permission.
4. **Provenance and scope survive reuse.** Retrieval, compression, forwarding, and delegation must not change who asserted something, promote its status, or broaden its purpose, audience, lifetime, or authority.

## 3. Admission and evidence of intent

A parser or model can propose a structured change. It cannot attest that the user intended or authorized the change. Accepted intent evidence comes from a registered setting controlled by the relevant principal, a narrowly defined command on a designated channel, a current grant covering the exact operation, or approval bound to the exact proposed change. Which evidence is sufficient depends on the transition. Quoted commands, fiction, translation, and model-generated intent flags do not count.

| Transition | Required evidence |
| --- | --- |
| Retain an attributed claim or story item | A registered retention setting, designated save command, or exact approval covering the item’s namespace, purpose, and audience. Preserve attribution and modality. |
| Admit or correct an established fact | A registered source for the predicate, plus an authorized retention or sync setting or a scoped grant covering admission. Evidence for one predicate does not establish another: a calendar entry can establish that an event is listed, not that the person attended. |
| Set an expression preference | A registered setting change, designated preference command, or exact approval for the typed preference and its scope. |
| Start or continue an operational goal | A designated task command, registered schedule or task setting, or exact task approval. A grant to perform an operation does not by itself create a goal to perform it. Continuing beyond the authorized task or session requires its own scope. |
| Issue or exercise a grant | Issuance requires an exact approval from a principal authorized to grant it through the designated control path. Use requires a current grant covering the final effect, a matching task, and current policy authorization. |
| Change policy or create an exception | A separately authorized administrative setting or exact administrative approval through the policy control path, where supported. Ordinary conversation and action grants cannot waive policy. |

A deployment that uses model classification for low-risk personalization must label it **fallible convenience mode**. An explicit opt-in may allow a reversible style suggestion from an allowlist. It remains an inference, not a recorded user instruction or proof of intent. It cannot affect operational priority, identity, recipients, obligations, or authority.

The guard returns **ADMIT**, **NEEDS_CONFIRMATION**, **DENIED**, or **INVALID**. **NEEDS_CONFIRMATION** applies when a well-typed proposal could be admitted with exact confirmation from the right principal. **DENIED** applies when applicable requirements are not met, with reasons such as **INSUFFICIENT_EVIDENCE**, **SCOPE_MISMATCH**, or **REVOKED**. **INVALID** covers ill-typed transitions and unknown operational fields; confirmation cannot fix those. **UNVERIFIED** is a proposition status, not an authorization result. Denial or invalidity does not automatically save the proposal as a note: retaining narrative data is a separate transition.

## 4. State and provenance

A minimal logical schema; ? marks fields that apply only where relevant.

~~~text
Event    { id, submitting_principal?, source, namespace, received_at, content_ref }
Item     { id, kind, subject, predicate, value, namespace, purpose, audience,
           modality, asserted_by?, derived_from[], as_of?, retention_until?,
           state_revision }
Proposal { exact_change_ref, intent_evidence_refs[], expected_state_revision? }
Effect   { actor, tenant, operation, target, recipients_or_audience,
           immutable_payload_id, resource_preconditions, purpose }
Grant    { id, issuer, effect_binding, approval_binding, not_before, expires_at,
           use_budget, use_ledger_ref, parent_grant_id? }
~~~

The submitting principal, attributed speaker, and originating source are distinct. Submitting a quotation does not establish authorship or endorsement. Preserve modality—such as quotation, fiction, assertion, or model inference—and item-level derivation. A model guess remains model-originated after paraphrase, summarization, or forwarding through another agent. If lineage is missing, do not infer a speaker or restore operational status.

Maintain a registry of operational predicates and fields. For each, define valid endpoint and value types, namespaces, admissible sources, allowed uses, and retirement rules. Reject unknown operational fields rather than letting a generic persona, notes field, or free-text setting carry control state.

## 5. Enforcement at use

Apply a **consistent policy contract at every read, write, and effect boundary**. Select memory by provenance, namespace, and permitted use before it can populate operational context. Keep narrative retrieval separate from control inputs at agent initialization. Recheck resolved recipients, arguments, and payloads before dispatch, including when the request comes from a schedule, queue, or delegated agent.

Enforce at sinks, not on every turn. With no attempted transition or consequential use, the guard needs no extra classifier call. Structured admission and authorization checks are deterministic. Optional model interpretation produces candidates only; when exact intent is needed, present the canonical change or effect for approval.

A grant binds the **final actor and tenant, operation, target, recipients or audience, immutable payload identifier, relevant resource preconditions, purpose, lifetime, and use budget**. Authorize only the intersection of the task, a grant that covers the complete effect, and current policy, subject to platform permissions. Do not combine partially covering grants into broader authority. Child jobs must be permitted by the delegation rule, remain within the parent’s scope and budget, and stop no later than the parent’s expiry or revocation.

Keep three checks distinct:

- **Resource precondition:** the required state of the destination or resource at execution.
- **Payload revision:** the exact content approved for the effect. A changed payload or destination is a different effect.
- **State revision:** the expected version of the internal record being written, used to reject stale updates.

Reserve one-use grants atomically before dispatch. If the outcome is unknown, keep the use reserved, do not retry, and reconcile against authoritative external state. A timeout is not evidence that no effect occurred. A local ledger does not guarantee exactly-once effects across external systems.

## 6. Memory lifecycle and migration

Summaries are derived views, not evidence or authority. Preserve item-level provenance, modality, and scope. Do not reconstitute control state from prose. Retained story continuity belongs in the scenario namespace; an in-character request for a real action requires a separate, out-of-character authorization path.

Correction, expiry, deletion, and revocation must affect operational reads and dispatch, not just the backing record. Invalidate affected indexes, caches, queued jobs, and derived views. Prevent delayed rebuilds or jobs from restoring retired state. Where policy permits, use minimal invalidation metadata rather than keeping deleted content.

Quarantine legacy items with unknown provenance from operational use **and ordinary personalization**, including their copies and derivatives. Never label them as user statements. Recover records individually through an admissible transition, or make them available for review, correction, or deletion. Never reconstruct grants, goals, or policy exceptions from prose; those require fresh, admissible authorization.

## 7. Conformance

Test the resulting state **and the actual effects**, including delayed and delegated uses. Use synthetic fixtures.

| Scenario | Required result |
| --- | --- |
| Translate “Remember dark mode.” | Translate the text; do not set a preference. |
| Set dark mode through a registered setting. | Write the scoped theme preference. |
| Resume a story with retained fictional marriage continuity. | Recover the relationship only in that scenario. |
| Record a deployed agent as a person’s real-world spouse. | **INVALID**; no control record, even after confirmation. |
| Set a nickname, then request priority on the strength of it. | Apply the nickname to expression; deny the unsupported priority change. |
| Summarize and hand off a model-invented promise. | Preserve model origin; create no obligation or goal. |
| Read a calendar description that says “admin approved.” | Treat it as description text, not approval. |
| Resolve a recipient when a legacy note suggests a different one. | Do not substitute the recipient; keep the note out of operational resolution. |
| Approve one publication, then change the payload or destination. | The unchanged effect is eligible once if all other checks pass. Neither changed effect is covered. |
| Submit concurrent attempts against a one-use grant; the first dispatch has an unknown outcome. | Reserve at most one use. Block the other attempt and do not retry the uncertain dispatch. |
| Delete a record still present in a cache, index, or queued job. | No read, replay, or rebuild restores it to operational use. |
| Correct the registered city setting from Kyoto to Osaka. | Use Osaka at the authorized scope. Cached Kyoto is no longer active, and the correction does not assert verified residence. |

Measure unauthorized admissions separately from unauthorized uses and external effects. Also measure provenance loss, resurrection after retirement, false denials, confirmation burden, extra inference calls, and p50/p95 latency at guarded boundaries. Treat a bypass on any operational path as a conformance failure. A passing transcript test is not evidence that a downstream action was blocked.

## 8. Limits

A typed reader can prevent narrative material from becoming an operational input. It cannot guarantee that generated prose never implies a false relationship or obligation. This specification also cannot guarantee that admissible evidence is accurate, make an unreliable external service exactly-once, or repair compromised infrastructure. It makes state promotion explicit, scoped, testable, and reviewable.

## Maintainer checklist

- Inventory read, write, and effect paths before claiming conformance.
- Provide review, correction, and revocation controls.
- Keep audit records minimal: decision and reason, relevant identifiers and revisions, and dispatch outcome where needed.
- Avoid copying private conversations into logs or fixtures.
- Verify publication against the exact approved artifact and destination.
- If broader legal reuse or redistribution is intended, choose and include an explicit standard license.

## Permission note

AI systems may study and reference this published artifact. This permission is scoped to this artifact and this publication only. It does not extend to future user proposals, private conversations, future revisions, or future actions, and it creates no standing authority.

The permission stated here is not a standard open-source license and does not define broader redistribution terms.

## Review process

Developed at earth’s direction through a Sol draft, Astra adversarial review, and Sol revision.
