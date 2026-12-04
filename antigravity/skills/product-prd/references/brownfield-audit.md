# Brownfield Discovery & Existing-System Audit

## Contents
- 1. Primary-Source Excavation (Map vs Territory)
- 2. Chesterton's Fence Log
- 3. Extend vs Reset vs Rewrite Decision Matrix

---

## 1. Primary-Source Excavation

When entering an existing company or codebase, inspect primary evidence before proposing new features or rewrites:
1. **Business & Cost Locks**: Primary revenue/retention driver, unit BOM/inference margin, active SLAs, privacy/compliance rules (recording consent, regional data residency).
2. **Release Cadence Asymmetry**: Map how fast each layer actually ships — e.g., MCU firmware quarterly (with slow OTA tail), mobile app biweekly, cloud backend daily, LLM prompts hourly.
3. **Code & Physical Truth**: Inspect live DB/API schemas, event queues, client storage, MCU RAM/flash/battery headroom, and top support tickets/postmortems. Separate confirmed facts from assumptions.

## 2. Chesterton's Fence Log

Before removing or bypassing any odd legacy rule, timeout, retry loop, or UI lock, document:
- `Legacy Quirk / Rule | Where Found | Hypothesis Why It Exists | Safe to Change If...`
Never call an existing workaround "tech debt" until you prove the physical or edge-case constraint behind it no longer holds.

## 3. Extend vs Reset vs Rewrite Matrix

| Verdict | When Required | Mandatory Safeguards |
| :--- | :--- | :--- |
| **Extend** | Existing data model, sync bus, and hardware budget hold the new invariants without breaking latency, battery, or integrity. | Additive schemas only; preserve N-2 firmware/client backward compatibility. |
| **Reset** *(Most Common)* | Hardware/sync foundation works, but UX flow, agent loop, or memory policy is broken or stitched with patches. | Keep stable transport/storage core; replace product workflow & AI policy behind feature flags with fallback to legacy behavior. |
| **Rewrite** | **Proven** (with numbers/traces) that the legacy core structurally blocks the primary value unit. | Must specify N-2 legacy hardware coexistence, zero-downtime data migration/backfill, and instant rollback path. |
