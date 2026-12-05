# PHASE 8 — Final Remediation Report (A8 Evasion & F3 False Containment)

**Project:** An Explainable and Risk-Adaptive Cyber-Physical Security Framework for Internet-Connected Supermarket Refrigeration Systems  
**Output Directory:** `results/phase8_final/` (original `results/phase8/` and `results/phase8_remediation/` preserved untouched)

---

## 1. Root-Cause Investigations

### Issue A — `A8` Compromised-Maintenance Evasion
- **Root Cause (Verified on `val_seed=101`):**
  1. `A8` pulses 4 in-bounds `SET_SETPOINT = -15.1 °C` commands every **5** ticks (`180, 185, 190, ...`). Between bursts (`ticks 236..239`), `attribution == "NONE"`.
  2. The prior `edge_dwell_ticks` counter incremented only when `attribution != "NONE"` and decremented `-1` on `NONE` ticks, keeping `max_dwell = 1` despite `101` ticks within `0.5 °C` of `-15.0 °C`.
  3. Simultaneously, `_critical_streaks` reset to `0` on the very first `NONE` tick, preventing periodic `Critical` bursts from reaching `persistence_k = 3`.

### Issue B — `F3` Abnormal-Defrost False Containment
- **Root Cause (Verified in `results/phase8_remediation/`):**
  - In `F3_abnormal_defrost` (`seed=505`, `tick=245`, `chilled_dairy`), `defrost_on == True` caused `reported_temp_c` to warm to `5.56 °C` (`large_temp_error = 3.56 > 3.5`), yielding `risk_score = 0.7578` (`Critical`) for 3 consecutive ticks (`243–245`) despite zero network anomalies and active defrost heating.

---

## 2. Technical Modifications

1. **[risk_engine.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/security/risk_engine.py):**
   - Replaced single-tick `edge_dwell` with **`rolling_edge_60s`** (`deque(maxlen=60)`, counting `near_or_beyond_boundary` when `not defrost_on`) and **`rolling_anom_30s`** (`deque(maxlen=30)`, counting `attribution != "NONE"` when `not defrost_on`).
   - Replaced brittle consecutive `_critical_streaks` reset with a **20-tick rolling `critical_window`** (`deque(maxlen=20)`), requiring `sum(crit_win) >= persistence_k` and `tier == "Critical"` for containment.
   - Added **defrost-context attenuation (`defrost_benign_context`)**: when `defrost_on=True`, `attribution=="PROCESS"`, no `frozen_sensor_std` spoofing, and temperature is within `safe_max + 1.5 °C`, `likelihood` is attenuated (`<= 0.55`, `exposure = 0.45`) so normal/extended defrost is monitored without triggering `Critical` containment, while severe excursions (`> safe_max + 1.5 °C`), spoofing, or `BOTH` (network + process) still trigger `Critical`.
2. **[evaluate_phase8.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/src/experiments/evaluate_phase8.py):** Updated default `--output-dir` to `results/phase8_final`.
3. **[test_phase8_framework.py](file:///C:/Users/vatsa/OneDrive/Desktop/research%20doc/tests/test_phase8_framework.py):** Expanded `test_f03_edge_dwell_defrost_protection_and_a8_containment` to test normal/extended defrost attenuation, genuine severe danger during defrost (`7.0 °C`), oscillating `A8` boundary dwell + periodic anomalies, and `reset()` behaviour.

---

## 3. Resolution Status
- **Issue A (`A8`):** **Resolved** — `A8` is now detected and contained on **5/5** held-out seeds (`ticks 260–285`, `risk_score = 0.9100–0.9280`).
- **Issue B (`F3`):** **Partially Resolved** — Active-defrost false containment (`tick=245`) was eliminated (`0` spurious containments on `val_seed=101`). Across the 5 held-out seeds, `1` post-defrost recovery transient containment occurred at `tick=253` (3 ticks after `defrost_on` returned to `False`, `equipment_availability = 0.9997`).
