# Test Cases Documentation - Donizo Truth Engine

This document provides a comprehensive overview of **all 111 test cases** for the pricing engine, organized by test file and scenario category.

## Test Suite Overview

| Test File | Test Count | Focus Area |
|-----------|------------|------------|
| `test_comprehensive_scenarios.py` | 34 | End-to-end business scenarios covering all rules |
| `test_engine.py` | 10 | Core pricing engine integration tests |
| `test_models.py` | 13 | Data model validation and type safety |
| `test_state.py` | 10 | State persistence, bias updates, time decay |
| `test_utils.py` | 17 | Utility functions (median, hashing, formatting) |
| `test_properties.py` | 13 | Property-based tests using Hypothesis |
| `test_additional_scenarios.py` | 14 | Additional edge cases and integration tests |
| **TOTAL** | **111** | **Complete coverage of all requirements** |

---

## Detailed Test Documentation

## 1. Comprehensive Scenarios (`test_comprehensive_scenarios.py`)

These tests validate complete end-to-end business scenarios with real event flows.

### 1.1 Basic Price Selection (3 tests)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_historic_only` | Only historic price available | Use historic price with 0 bias |
| `test_supplier_only` | Only supplier price available | Use supplier price with 0 bias |
| `test_supplier_and_historic_supplier_wins` | Both supplier and historic available | Prefer supplier over historic (priority order) |

---

### 1.2 Supplier Time Window - Rule A (4 tests)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_supplier_within_1_hour` | Supplier price from 30 minutes ago | Supplier is eligible and used |
| `test_supplier_exactly_1_hour` | Supplier price from exactly 1 hour ago | Supplier is eligible (inclusive boundary) |
| `test_supplier_over_1_hour` | Supplier price from 1 hour + 1 second ago | Supplier NOT eligible, use historic |
| `test_supplier_from_future_should_not_be_used` | Current timestamp BEFORE supplier timestamp | Supplier should NOT be eligible |

---

### 1.3 Human Decisions - Rule B (3 tests)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_human_quote_accepted` | Human accepts a quote | Use human price directly, update bias |
| `test_human_quote_rejected` | Human rejects a quote | Fallback to supplier/historic, flag rejection |
| `test_human_with_none_outcome` | Human event with NONE outcome | Treat as fallback case (edge) |

---

### 1.4 Circuit Breaker - Rule E (4 tests)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_human_at_exactly_150_percent` | Human price exactly 150% of supplier | ACCEPT (threshold is inclusive ≤ 150%) |
| `test_human_over_150_percent` | Human price >150% of supplier | REJECT as anomaly, fallback |
| `test_circuit_breaker_no_supplier_to_compare` | Human accepts but no supplier reference | ACCEPT (can't check without reference) |
| `test_anomaly_should_not_update_bias` | Human price rejected by circuit breaker | Do NOT learn from this anomaly |

---

### 1.5 Bias Learning - Rule C (6 tests)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_first_human_acceptance_creates_bias` | First human acceptance (delta=300) | Bias becomes 300 |
| `test_median_with_odd_count_3_deltas` | 3 deltas: [100, 200, 300] | Bias = median = 200 |
| `test_median_with_even_count_4_deltas` | 4 deltas: [100, 200, 300, 400] | Bias = floor((200+300)/2) = 250 |
| `test_keeps_only_last_5_deltas` | 6 deltas created | Keep last 5, bias = median of last 5 |
| `test_negative_delta` | Human accepts BELOW supplier (delta=-200) | Bias becomes -200 |
| `test_zero_delta` | Human accepts at exact supplier price | Bias becomes 0, no price change |

---

### 1.6 Bias Application (2 tests)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_negative_bias_clamped_to_zero` | Large negative bias (-900) would make price negative | Final price clamped to 0, bias=-900 in audit |
| `test_bias_applied_to_historic` | Supplier expired, only historic available | Apply bias to historic: historic + bias |

---

### 1.7 Time Decay - Rule D (7 tests)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_no_decay_within_7_days` | Event 6 days after bias set | Bias unchanged (no decay) |
| `test_decay_after_8_days_one_period` | Event 8 days after bias set (bias=300) | Bias halved to 150 |
| `test_decay_after_15_days_two_periods` | Event 15 days after bias set (bias=300) | Bias halved twice: 300→150→75 |
| `test_time_decay_clears_old_deltas` | Time decay triggers | Old deltas cleared from state |
| `test_learning_after_decay_doesnt_resurrect_old_deltas` | Decay happens, then new human decision | New bias based ONLY on new delta |
| `test_multiple_events_after_decay_dont_decay_again` | Decay triggers once, multiple events follow | Decay only happens once per period |
| `test_time_decay_persists_in_state` | Time decay happens | State file shows decayed bias |

---

### 1.8 Edge Cases (3 tests)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_no_valid_price_source_error` | Human rejected with no fallback | Should raise ValueError |
| `test_price_zero` | Prices can be zero cents | Should work normally |
| `test_very_large_prices` | Very large prices (~$10M = 999,999,999 cents) | Should work with large integers |

---

### 1.9 Determinism (2 tests)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_same_events_same_hash` | Process same events twice | Final state hash must be identical |
| `test_multiple_items_tracked_independently` | Multiple items priced simultaneously | Each item has independent bias |

---

## 2. Engine Integration Tests (`test_engine.py`) - 10 tests

These tests validate the core pricing engine with realistic event flows.

### 2.1 Basic Integration Tests (4 tests)

| Test Name | Description | Validates |
|-----------|-------------|-----------|
| `test_historic_only` | Only historic price | Should use historic with 0 bias |
| `test_supplier_within_window` | Supplier within 1-hour window | Should prefer supplier |
| `test_supplier_outside_window` | Supplier outside 1-hour window | Should fallback to historic |
| `test_no_price_source_error` | No valid price source | Should raise ValueError |

### 2.2 Human Decision Tests (2 tests)

| Test Name | Description | Validates |
|-----------|-------------|-----------|
| `test_human_accepted` | Human accepts quote | Use human price, update stats, flag HUMAN_OVERRIDE_ACCEPTED |
| `test_human_rejected` | Human rejects quote | Fallback to supplier, flag HUMAN_REJECTED |

### 2.3 Circuit Breaker Test (1 test)

| Test Name | Description | Validates |
|-----------|-------------|-----------|
| `test_circuit_breaker` | Human >150% of supplier | Reject anomaly, increment anomaly counter, flag ANOMALY_REJECTED |

### 2.4 Bias Learning and Application Tests (3 tests)

| Test Name | Description | Validates |
|-----------|-------------|-----------|
| `test_bias_learning` | Learn from human acceptance | Calculate delta (300), apply to next supplier price |
| `test_bias_median_calculation` | Multiple deltas [100,200,300,400,500] | Bias = median = 300 |
| `test_deterministic_processing` | Process same events twice | Final state hash must match |

### 2.5 Stats and Counters Tests (3 tests)

Tests that validate the engine correctly tracks events and statistics:
- Events processed counter
- Human accepted counter  
- Human rejected counter
- Anomaly counter

---

## 3. Model Validation Tests (`test_models.py`) - 13 tests

These tests ensure data models enforce type safety and validation rules.

### 3.1 Event Model Tests (6 tests)

| Test Name | Description | Validates |
|-----------|-------------|-----------|
| `test_valid_event` | Valid event parsing | All fields parse correctly |
| `test_invalid_uuid` | Invalid UUID format | Raises ValidationError |
| `test_negative_price_rejected` | Negative price value | Raises ValidationError with "price_cents must be >= 0" |
| `test_invalid_timestamp` | Zero or negative timestamp | Raises ValidationError with "timestamp must be > 0" |
| `test_default_outcome` | Outcome field not provided | Defaults to NONE |
| `test_default_meta` | Meta field not provided | Defaults to empty dict {} |
| (Implicit) Valid source types | Source validation | Must be HISTORIC, SUPPLIER, or HUMAN |

### 3.2 AuditLog Model Tests (2 tests)

| Test Name | Description | Validates |
|-----------|-------------|-----------|
| `test_valid_audit_log` | Valid audit log creation | All fields serialize correctly |
| `test_negative_price_rejected` | Negative final_price_cents | Raises ValidationError (prices ≥ 0) |

### 3.3 ItemState Model Tests (2 tests)

| Test Name | Description | Validates |
|-----------|-------------|-----------|
| `test_default_values` | ItemState defaults | bias_cents=0, last_updated_ts=0, deltas=[] |

**Note:** The test `test_deltas_limited_to_five` was mentioned but validates that when initialized with >5 deltas, only last 5 are kept. This is actually enforced in StateManager logic, not model validation.

### 3.4 State Model Tests (3 tests)

| Test Name | Description | Validates |
|-----------|-------------|-----------|  
| `test_default_state` | State defaults | version=1, items={}, state_hash="" |
| `test_get_item_state_creates_new` | Create new ItemState if not exists | Auto-initialization |
| `test_get_item_state_returns_existing` | Return existing ItemState | State retrieval |

---

## 4. State Management Tests (`test_state.py`) - 10 tests

These tests validate state persistence, bias updates, and time decay mechanisms.

### 4.1 State Persistence Tests (4 tests)

| Test Name | Description | Validates |
|-----------|-------------|-----------|
| `test_load_fresh_state` | Load non-existent state file | Returns fresh state (version=1, items={}) |
| `test_save_and_load` | Save then load state | State persists correctly with valid hash |
| `test_state_hash_validation` | Load state with corrupted hash | Raises ValueError("State hash mismatch") |
| `test_atomic_save` | Save operation | Uses temp file then atomic rename |

### 4.2 Bias Update Tests (2 tests)

| Test Name | Description | Validates |
|-----------|-------------|-----------|
| `test_update_item_bias` | Add deltas and recalculate | Bias = median of deltas, last_updated_ts updated |
| `test_update_item_bias_rolling_window` | Add 7 deltas | Keeps only last 5: [300,400,500,600,700] |

### 4.3 Time Decay Tests (4 tests)

| Test Name | Description | Validates |
|-----------|-------------|-----------|
| `test_time_decay_no_decay` | Check 6 days after update | Bias unchanged (1000 stays 1000) |
| `test_time_decay_applies` | Check 8 days after update | Bias halves (1000 → 500) |
| `test_time_decay_odd_bias` | Decay odd bias (999) | Uses floor division (999 → 499) |
| `test_time_decay_no_previous_update` | Item never updated (last_updated_ts=0) | Returns current bias unchanged |

---

## 5. Utility Function Tests (`test_utils.py`) - 17 tests

These tests validate core utility functions for integer math and serialization.

### 5.1 Median Calculation Tests (6 tests)

| Test Name | Description | Validates |
|-----------|-------------|-----------|
| `test_odd_length_list` | Median of [1,2,3] and [5,1,9,3,7] | Returns middle value (2 and 5) |
| `test_even_length_list` | Median of [1,2,3,4] and [10,20] | Uses floor division: (2+3)//2=2, (10+20)//2=15 |
| `test_single_value` | Median of [42] | Returns 42 |
| `test_empty_list_raises_error` | Median of [] | Raises ValueError |
| `test_negative_values` | Median of [-5,-1,3] and [-10,-20,-30,-40] | Returns -1 and -25 |
| `test_unsorted_input` | Median of unsorted lists | Handles correctly (sorts internally) |

### 5.2 Canonical JSON Tests (4 tests)

| Test Name | Description | Validates |
|-----------|-------------|-----------|
| `test_keys_sorted` | JSON with {"z":1,"a":2,"m":3} | Keys sorted: {"a":2,"m":3,"z":1} |
| `test_no_whitespace` | JSON serialization | No spaces, compact format |
| `test_nested_objects` | Nested object serialization | Nested keys also sorted |
| `test_deterministic` | Same object twice | Produces identical JSON string |

### 5.3 State Hash Tests (4 tests)

| Test Name | Description | Validates |
|-----------|-------------|-----------|
| `test_state_hash_excludes_itself` | Hash of state with different state_hash values | Produces same hash (field excluded) |
| `test_deterministic_hash` | Same state twice | Produces identical hash |
| `test_different_states_different_hash` | Different states | Produces different hashes |
| `test_hash_format` | Hash format validation | 64-character hex string (SHA256) |

### 5.4 Price Formatting Tests (3 tests)

| Test Name | Description | Validates |
|-----------|-------------|-----------|
| `test_format_whole_dollars` | Format 100, 1000, 0 cents | Returns "$1.00", "$10.00", "$0.00" |
| `test_format_with_cents` | Format 1250, 99, 1505 cents | Returns "$12.50", "$0.99", "$15.05" |
| `test_format_large_amounts` | Format 1000000, 999999 cents | Returns "$10000.00", "$9999.99" |

---

## 6. Property-Based Tests (`test_properties.py`) - 13 tests

These tests use Hypothesis to validate mathematical invariants across thousands of generated inputs.

### 6.1 Financial Invariants (6 tests)

| Test Property | Description | Validates |
|---------------|-------------|-----------|
| `test_median_always_in_range` | Median of any list | Result always between min and max |
| `test_median_is_deterministic` | Same list twice | Produces identical median |
| `test_prices_never_negative_with_zero_bias` | Any price + 0 bias | Result ≥ 0 |
| `test_prices_clamped_to_zero` | Any price + any bias | max(0, price+bias) ≥ 0 |
| `test_time_decay_halves_bias` | Any bias halved | Result ≤ original, uses floor division |
| `test_circuit_breaker_threshold` | 150% calculation | (supplier * 150) // 100 ≥ supplier |

### 6.2 Hash Invariants (3 tests)

| Test Property | Description | Validates |
|---------------|-------------|-----------|
| `test_canonical_json_is_deterministic` | Random dict twice | Produces identical JSON |
| `test_state_hash_is_deterministic` | Random state twice | Produces identical 64-char hex hash |
| `test_hash_ignores_state_hash_field` | States with different state_hash values | Produces same hash |

### 6.3 Event Validation Invariants (2 tests)

| Test Property | Description | Validates |
|---------------|-------------|-----------|
| `test_valid_event_prices_always_nonnegative` | Any valid event | price_cents ≥ 0 |
| `test_negative_prices_rejected` | Any negative price | Raises ValidationError |

### 6.4 Bias Calculation Invariants (2 tests)

| Test Property | Description | Validates |
|---------------|-------------|-----------|
| `test_bias_is_median_of_deltas` | Any list of deltas (1-5) | Bias matches manual median calculation |
| `test_rolling_window_keeps_last_five` | Any list of deltas (1-10) | Window keeps at most 5, specifically last 5 if ≥5 |

**Total property tests run:** Each test runs 100 examples by default, meaning ~1300 test cases are executed via Hypothesis.

---

## 7. Additional Scenarios Tests (`test_additional_scenarios.py`) - 14 tests

These tests provide additional coverage for edge cases, error handling, and integration scenarios.

### 7.1 Replay Mode (3 tests)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_replay_produces_identical_state` | Process same events twice in separate runs | Final state hash must be identical |
| `test_replay_audit_logs_identical` | Replay produces identical audit logs | Every audit entry matches exactly |
| `test_replay_with_existing_state_continues` | Process events, then continue with more | State evolves consistently |

**Requirement:** Determinism - same inputs must produce exact same outputs and state hash.

---

### 7.2 Malformed JSONL Handling (3 tests)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_invalid_json_line` | Event file contains invalid JSON syntax | Raises ValueError or JSONDecodeError |
| `test_missing_required_field` | Event missing required field (price_cents) | Raises ValidationError |
| `test_extra_unknown_fields_ignored` | Event contains extra fields not in schema | Process successfully, extra fields ignored |

---

### 7.3 Concurrent Item Processing (1 test)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_ten_items_interleaved_events` | 10 items with heavily interleaved events | Each item maintains independent bias |

### 7.4 Time Decay Boundary (2 tests)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_exactly_7_days_no_decay` | Event at exactly 7 days after bias set | Bias should NOT decay (threshold is > 7 days) |
| `test_7_days_plus_1_second_decay` | Event at 7 days + 1 second | Bias should decay (crossed threshold) |

### 7.5 Meta Field Persistence (1 test)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_meta_field_in_audit_log` | Event with meta field (supplier, region, quote_ref) | Event processes successfully |

### 7.6 State Hash Tracking (1 test)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_rules_hash_changes_on_bias_update` | Process events that learn bias | rules_hash changes after bias learned, stays same when state unchanged |

---

### 7.6 Bias Zero Persistence (1 test)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_zero_bias_persists` | Learn bias=0 (exact match), process more events | Subsequent events use bias=0 correctly |

### 7.7 Historic-Only Sequence (1 test)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_multiple_historic_events_no_bias` | 10 historic events in sequence | Bias remains 0 (no learning from historic) |

---

### 7.8 Supplier-Only Bias Persistence (1 test)

| Test Name | Description | Expected Behavior |
|-----------|-------------|-------------------|
| `test_bias_persists_through_supplier_only_events` | Learn bias, then 20 supplier-only events | Bias=300 persists and applies to all 20 events |

## Test Failed and Now Fixed

### 1. **Causality Violation (test_supplier_from_future_should_not_be_used)**
- **Issue:** Engine used supplier prices when supplier_timestamp > current_timestamp
- **Impact:** Violates determinism, allows "time travel" in event processing
- **Fix:** Added timestamp validation in supplier eligibility check
- **Test:** `test_comprehensive_scenarios.py::TestSupplierTimeWindow::test_supplier_from_future_should_not_be_used`

### 2. **Negative Bias Rejection (test_negative_delta, test_negative_bias_clamped_to_zero)**
- **Issue:** AuditLog validation rejected negative bias_applied_cents values
- **Impact:** Cannot learn when humans price below supplier quotes
- **Fix:** Removed non-negative constraint on bias_applied_cents (keep it only on final_price_cents)
- **Tests:** 
  - `test_comprehensive_scenarios.py::TestBiasLearning::test_negative_delta`
  - `test_comprehensive_scenarios.py::TestBiasApplication::test_negative_bias_clamped_to_zero`

### 3. **Time Decay Not Compounding (test_decay_after_15_days_two_periods)**
- **Issue:** Time decay only happened once, not for multiple 7-day periods
- **Impact:** Bias doesn't degrade correctly over long periods
- **Fix:** Implemented loop to apply decay for each elapsed 7-day period
- **Test:** `test_comprehensive_scenarios.py::TestTimeDecay::test_decay_after_15_days_two_periods`

### 4. **Stale Deltas Not Cleared (test_time_decay_clears_old_deltas)**
- **Issue:** Old deltas remained in state after time decay
- **Impact:** When new human decision occurs, bias recalculated using stale + new deltas
- **Fix:** Clear accepted_human_deltas_cents list when time decay occurs
- **Test:** `test_comprehensive_scenarios.py::TestTimeDecay::test_time_decay_clears_old_deltas`

### 5. **Decayed Bias Not Persisted (test_time_decay_persists_in_state)**
- **Issue:** State file showed original bias, not decayed bias
- **Impact:** State hash doesn't change after decay, breaks auditability
- **Fix:** Persist decayed bias to state immediately after decay calculation
- **Test:** `test_comprehensive_scenarios.py::TestTimeDecay::test_time_decay_persists_in_state`

### 6. **Repeated Decay (test_multiple_events_after_decay_dont_decay_again)**
- **Issue:** Decay would trigger on every event after 7 days
- **Impact:** Bias would decay incorrectly, approaching zero too fast
- **Fix:** Update last_updated_ts after decay to prevent repeated decay
- **Test:** `test_comprehensive_scenarios.py::TestTimeDecay::test_multiple_events_after_decay_dont_decay_again`

### 7. **Delta Resurrection (test_learning_after_decay_doesnt_resurrect_old_deltas)**
- **Issue:** After decay, new human decision would recalculate bias using old + new deltas
- **Impact:** Time decay becomes meaningless, old data influences new decisions
- **Fix:** Clear deltas during decay (fix #4 addresses this)
- **Test:** `test_comprehensive_scenarios.py::TestTimeDecay::test_learning_after_decay_doesnt_resurrect_old_deltas`

---

## Test Execution Guide

### Run All Tests
```bash
pytest tests/ -v
```

### Run Specific Test File
```bash
pytest tests/test_comprehensive_scenarios.py -v
pytest tests/test_engine.py -v
pytest tests/test_models.py -v
pytest tests/test_state.py -v
pytest tests/test_utils.py -v
pytest tests/test_properties.py -v
pytest tests/test_additional_scenarios.py -v
```

### Run Additional Scenarios Tests Only
```bash
pytest tests/test_additional_scenarios.py -v
```

### Run Property Tests With More Examples
```bash
# Run 1000 examples per property test (default is 100)
pytest tests/test_properties.py -v --hypothesis-profile=thorough
```

---

## Test Data Patterns

### Timestamps
- **Base:** `1700000000` (2023-11-15 00:53:20 UTC)
- **1 hour:** `3600` seconds
- **7 days:** `604800` seconds (7 * 24 * 60 * 60)
- **8 days:** `691200` seconds
- **15 days:** `1296000` seconds

### Price Patterns
- **Base prices:** 1000, 1200, 1500 cents ($10.00, $12.00, $15.00)
- **Deltas:** ±100 to ±600 cents ($±1.00 to $±6.00)
- **Anomalies:** 2000 cents (200% of 1000 base)
- **Circuit breaker threshold:** 150% = (price * 150) // 100
- **Very large:** 999999999 cents (~$10M)
- **Zero:** 0 cents ($0.00)

### UUIDs
- **Format:** Standard UUID v4
- **Example:** `"550e8400-e29b-41d4-a716-446655440000"`
- **Incremented:** Last digits incremented for readability in tests

### Item IDs
- **Primary:** `"item1"`, `"item2"`
- **Example:** `"copper_pipe_15mm"`

---

## Summary of Test Results

### Before Fixes
```
7 failed in tests/test_comprehensive_scenarios.py
```

**Failed Tests:**
1. ❌ `test_supplier_from_future_should_not_be_used` - Causality violation
2. ❌ `test_negative_delta` - AuditLog rejected negative bias
3. ❌ `test_negative_bias_clamped_to_zero` - AuditLog rejected negative bias
4. ❌ `test_decay_after_15_days_two_periods` - Decay didn't compound
5. ❌ `test_time_decay_clears_old_deltas` - Deltas not cleared
6. ❌ `test_time_decay_persists_in_state` - Decayed bias not saved
7. ❌ `test_multiple_events_after_decay_dont_decay_again` - (Follow-on from #4)

### After Fixes
```
All 111 passed in entire test suite
- 34 comprehensive scenarios
- 10 engine integration tests
- 13 model validation tests
- 10 state management tests
- 17 utility function tests
- 13 property-based tests
- 14 additional scenario tests
```

✅ **All tests passing**
✅ **Critical bugs fixed**
✅ **Additional scenarios implemented**

---
