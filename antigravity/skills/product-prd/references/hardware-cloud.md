# Hardware-Cloud Failure Checklist (Real-World Scars)

## Contents
- 1. Edge vs Cloud Split Rubric
- 2. Seven Failure Modes to Specify in Every HW PRD

---

## 1. Edge vs Cloud Split Rubric

Assign every step explicitly to `Device / Edge`, `Phone App`, or `Cloud`:
- **Must live on Device**: Sub-300ms user feedback (LED/haptic/wake tone), raw capture ring buffer, safety/privacy hardware mute, BLE reconnect backoff.
- **Must live on Phone / Gateway**: Offline queue relay, local clock-offset anchor, BLE/Wi-Fi handoff, push-notification action handling.
- **Must live in Cloud**: Heavy ASR/LLM inference, cross-device memory consolidation, long-horizon ranking, policy/prompt iteration.

## 2. Seven High-Leverage Failure Modes

1. **N-2 Version Skew**: Cloud prompts/APIs ship daily while field devices stay on firmware from 3–6 months ago. Rule: cloud must tolerate missing fields; firmware must ignore unknown JSON/TLV keys without crashing.
2. **Offline Clock Drift**: Battery-dead MCUs reboot at epoch `1970`. Never sort timelines by raw device wall-clock alone; require `(boot_counter, monotonic_seq)` per session plus phone/cloud time-offset reconciliation on sync.
3. **Store-and-Forward & Brownout Loss**: Power drop during flash write corrupts logs or loses recordings. Require CRC-checked atomic writes and priority eviction (critical state/intent events survive before raw audio/telemetry).
4. **Half-Open Radio Battery Drain**: Endless BLE/Wi-Fi retries behind captive portals or elevators drain battery in hours. Require capped exponential backoff, payload coalescing, and hard daily radio-wake budgets (`mA`/day).
5. **Split-Brain & Double Actuation**: Dropped ACKs trigger duplicate commands or UI claiming "Saved/Sent" before hardware confirmed. Require idempotency keys on every command and derive UI truth from physical/cloud readback.
6. **Pre-Roll Clipping & Edge VAD Drops**: Wake-word or VAD misses the first `300ms` of speech, or cloud timeout ruins interaction. Keep a circular pre-roll buffer, tag packets with noise-floor/confidence scores, and specify deterministic local fallback on cloud timeout (`>X ms`).
7. **OTA Brick Risk**: Require A/B dual partitions with watchdog boot-rollback and minimum battery/charger gate (`>=30%` or plugged in) before flashing.
