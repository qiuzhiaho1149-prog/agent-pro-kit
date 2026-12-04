# Brownfield Discovery & Existing-System Audit

## Contents
- 1. Primary-Source Excavation (Map vs Territory)
- 2. Chesterton's Fence Log
- 3. Extend vs Reset vs Rewrite Decision Matrix

---

## 1. Primary-Source Excavation

When entering an existing company or codebase, inspect primary evidence before proposing new features or rewrites:
1. **Business & Cost Locks**: Primary revenue/retention driver, unit economics/margin (infra, API, or BOM if hardware), active SLAs, privacy/compliance rules (recording consent, regional data residency).
2. **Release Cadence Asymmetry**: Map how fast each layer actually ships — e.g., web/backend daily, mobile app biweekly, external integrations/firmware quarterly.
3. **Code & Physical Truth**: Inspect live DB/API schemas, event queues, client storage, runtime/storage/latency headroom (and device limits if applicable), and top support tickets/postmortems. Separate confirmed facts from assumptions.

## 2. Chesterton's Fence Log

Before removing or bypassing any odd legacy rule, timeout, retry loop, or UI lock, document:
- `Legacy Quirk / Rule | Where Found | Hypothesis Why It Exists | Safe to Change If...`
Never call an existing workaround "tech debt" until you prove the physical or edge-case constraint behind it no longer holds.

## 3. Extend vs Reset vs Rewrite Matrix

| Verdict | When Required | Mandatory Safeguards |
| :--- | :--- | :--- |
| **Extend** | Existing data model, sync bus, and runtime budget hold the new invariants without breaking latency, resource caps, or integrity. | Additive schemas only; preserve backward compatibility across active client/API versions. |
| **Reset** *(Most Common)* | Core transport/data foundation works, but UX flow, business logic, or AI policy is broken or stitched with patches. | Keep stable transport/storage core; replace product workflow & policy behind feature flags with fallback to legacy behavior. |
| **Rewrite** | **Proven** (with numbers/traces) that the legacy core structurally blocks the primary value unit. | Must specify legacy client/version coexistence, zero-downtime data migration/backfill, and instant rollback path. |
