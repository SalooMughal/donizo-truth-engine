"""
Comprehensive test cases for the Donizo Truth Engine.

These tests cover all possible scenarios from first principles,
focusing on expected behavior rather than current implementation.

Test Structure:
- Each test is independent
- Clear arrange-act-assert pattern
- Descriptive names and docstrings
- Tests what SHOULD happen, not what currently happens
"""

import pytest
import json
from pathlib import Path
from donizo_engine.engine import PricingEngine
from donizo_engine.models import Event, EventSource, Outcome


class TestBasicPriceSelection:
    """Test basic price selection without bias or special rules."""

    def create_event_file(self, tmp_path: Path, events: list) -> Path:
        """Helper to create a JSONL event file."""
        event_file = tmp_path / "events.jsonl"
        with open(event_file, 'w') as f:
            for event in events:
                f.write(json.dumps(event) + '\n')
        return event_file

    def get_audit_log(self, audit_file: Path, event_index: int = 0) -> dict:
        """Helper to get specific audit log entry."""
        with open(audit_file, 'r') as f:
            for i, line in enumerate(f):
                if i == event_index:
                    return json.loads(line)
        raise IndexError(f"Event index {event_index} not found")

    def test_historic_only(self, tmp_path):
        """
        Scenario: Only historic price available
        Expected: Use historic price with 0 bias
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "HISTORIC",
                "price_cents": 1000,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        audit = self.get_audit_log(audit_file, 0)
        assert audit['final_price_cents'] == 1000
        assert audit['decision'] == 'USED_HISTORIC_WITH_BIAS'
        assert audit['bias_applied_cents'] == 0

    def test_supplier_only(self, tmp_path):
        """
        Scenario: Only supplier price available
        Expected: Use supplier price with 0 bias
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1200,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        audit = self.get_audit_log(audit_file, 0)
        assert audit['final_price_cents'] == 1200
        assert audit['decision'] == 'USED_SUPPLIER_WITH_BIAS'
        assert audit['bias_applied_cents'] == 0

    def test_supplier_and_historic_supplier_wins(self, tmp_path):
        """
        Scenario: Both supplier and historic available
        Expected: Prefer supplier over historic
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "HISTORIC",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,  # 100 seconds later
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1200,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        # Check second event (has both prices available)
        audit = self.get_audit_log(audit_file, 1)
        assert audit['final_price_cents'] == 1200
        assert audit['decision'] == 'USED_SUPPLIER_WITH_BIAS'


class TestSupplierTimeWindow:
    """Test Rule A: Supplier price eligibility based on time window."""

    def create_event_file(self, tmp_path: Path, events: list) -> Path:
        event_file = tmp_path / "events.jsonl"
        with open(event_file, 'w') as f:
            for event in events:
                f.write(json.dumps(event) + '\n')
        return event_file

    def get_audit_log(self, audit_file: Path, event_index: int = 0) -> dict:
        with open(audit_file, 'r') as f:
            for i, line in enumerate(f):
                if i == event_index:
                    return json.loads(line)
        raise IndexError(f"Event index {event_index} not found")

    def test_supplier_within_1_hour(self, tmp_path):
        """
        Scenario: Supplier price from 30 minutes ago
        Expected: Supplier is eligible and used
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1200,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700001800,  # 30 minutes (1800s) later
                "item_id": "item1",
                "source": "HISTORIC",
                "price_cents": 1000,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        audit = self.get_audit_log(audit_file, 1)
        assert audit['decision'] == 'USED_SUPPLIER_WITH_BIAS'
        assert audit['final_price_cents'] == 1200

    def test_supplier_exactly_1_hour(self, tmp_path):
        """
        Scenario: Supplier price from exactly 1 hour (3600s) ago
        Expected: Supplier is eligible (inclusive boundary)
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1200,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700003600,  # Exactly 1 hour (3600s) later
                "item_id": "item1",
                "source": "HISTORIC",
                "price_cents": 1000,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        audit = self.get_audit_log(audit_file, 1)
        assert audit['decision'] == 'USED_SUPPLIER_WITH_BIAS'

    def test_supplier_over_1_hour(self, tmp_path):
        """
        Scenario: Supplier price from 1 hour + 1 second ago
        Expected: Supplier is NOT eligible, use historic instead
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1200,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700003601,  # 1 hour + 1 second later
                "item_id": "item1",
                "source": "HISTORIC",
                "price_cents": 1000,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        audit = self.get_audit_log(audit_file, 1)
        assert audit['decision'] == 'USED_HISTORIC_WITH_BIAS'
        assert audit['final_price_cents'] == 1000

    def test_supplier_from_future_should_not_be_used(self, tmp_path):
        """
        Scenario: Current event timestamp is BEFORE supplier timestamp (causality violation)
        Expected: Supplier should NOT be eligible, use historic
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "HISTORIC",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700010000,  # 10000s later
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1200,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440002",
                "timestamp": 1700009000,  # 1000s BEFORE supplier (time went backwards!)
                "item_id": "item1",
                "source": "HISTORIC",
                "price_cents": 1100,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        # Event 3 should NOT use supplier from "future"
        audit = self.get_audit_log(audit_file, 2)
        assert audit['decision'] == 'USED_HISTORIC_WITH_BIAS'
        assert audit['final_price_cents'] == 1100


class TestHumanDecisions:
    """Test Rule B: Human decision handling."""

    def create_event_file(self, tmp_path: Path, events: list) -> Path:
        event_file = tmp_path / "events.jsonl"
        with open(event_file, 'w') as f:
            for event in events:
                f.write(json.dumps(event) + '\n')
        return event_file

    def get_audit_log(self, audit_file: Path, event_index: int = 0) -> dict:
        with open(audit_file, 'r') as f:
            for i, line in enumerate(f):
                if i == event_index:
                    return json.loads(line)
        raise IndexError(f"Event index {event_index} not found")

    def test_human_quote_accepted(self, tmp_path):
        """
        Scenario: Human accepts a quote
        Expected: Use human price directly, no bias applied
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1300,
                "outcome": "QUOTE_ACCEPTED"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        audit = self.get_audit_log(audit_file, 1)
        assert audit['decision'] == 'USED_HUMAN'
        assert audit['final_price_cents'] == 1300
        assert audit['bias_applied_cents'] == 0
        assert 'HUMAN_OVERRIDE_ACCEPTED' in audit['flags']

    def test_human_quote_rejected(self, tmp_path):
        """
        Scenario: Human rejects a quote
        Expected: Fallback to supplier/historic, do NOT use human price
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 5000,  # High human price, but rejected
                "outcome": "QUOTE_REJECTED"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        audit = self.get_audit_log(audit_file, 1)
        assert audit['decision'] == 'USED_SUPPLIER_WITH_BIAS'
        assert audit['final_price_cents'] == 1000  # Should use supplier
        assert 'HUMAN_REJECTED' in audit['flags']

    def test_human_with_none_outcome(self, tmp_path):
        """
        Scenario: Human event with NONE outcome (shouldn't happen but need to handle)
        Expected: Treat as neither accepted nor rejected, use fallback
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1300,
                "outcome": "NONE"  # Neither accepted nor rejected
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        audit = self.get_audit_log(audit_file, 1)
        assert audit['decision'] == 'USED_SUPPLIER_WITH_BIAS'
        assert audit['final_price_cents'] == 1000


class TestCircuitBreaker:
    """Test Rule E: Circuit breaker for anomalous human prices."""

    def create_event_file(self, tmp_path: Path, events: list) -> Path:
        event_file = tmp_path / "events.jsonl"
        with open(event_file, 'w') as f:
            for event in events:
                f.write(json.dumps(event) + '\n')
        return event_file

    def get_audit_log(self, audit_file: Path, event_index: int = 0) -> dict:
        with open(audit_file, 'r') as f:
            for i, line in enumerate(f):
                if i == event_index:
                    return json.loads(line)
        raise IndexError(f"Event index {event_index} not found")

    def test_human_at_exactly_150_percent(self, tmp_path):
        """
        Scenario: Human price is exactly 150% of supplier (1000 → 1500)
        Expected: ACCEPT (threshold is inclusive)
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1500,  # Exactly 150%
                "outcome": "QUOTE_ACCEPTED"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        audit = self.get_audit_log(audit_file, 1)
        assert audit['decision'] == 'USED_HUMAN'
        assert audit['final_price_cents'] == 1500
        assert 'ANOMALY_REJECTED' not in audit['flags']

    def test_human_over_150_percent(self, tmp_path):
        """
        Scenario: Human price is >150% of supplier (1000 → 1501+)
        Expected: REJECT as anomaly, fallback to supplier
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 2000,  # 200% of supplier
                "outcome": "QUOTE_ACCEPTED"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        audit = self.get_audit_log(audit_file, 1)
        assert 'ANOMALY_REJECTED' in audit['flags']
        assert audit['decision'] == 'USED_SUPPLIER_WITH_BIAS'
        assert audit['final_price_cents'] == 1000

    def test_circuit_breaker_no_supplier_to_compare(self, tmp_path):
        """
        Scenario: Human accepts but no supplier price to compare against
        Expected: ACCEPT human price (can't check circuit breaker without reference)
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "HISTORIC",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 5000,  # Very high, but no supplier to compare
                "outcome": "QUOTE_ACCEPTED"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        audit = self.get_audit_log(audit_file, 1)
        assert audit['decision'] == 'USED_HUMAN'
        assert audit['final_price_cents'] == 5000
        assert 'ANOMALY_REJECTED' not in audit['flags']

    def test_anomaly_should_not_update_bias(self, tmp_path):
        """
        Scenario: Human price rejected by circuit breaker
        Expected: Do NOT learn from this (bias should remain 0)
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 2000,  # Anomaly
                "outcome": "QUOTE_ACCEPTED"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440002",
                "timestamp": 1700000200,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1100,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        # Third event should have bias=0 (didn't learn from anomaly)
        audit = self.get_audit_log(audit_file, 2)
        assert audit['bias_applied_cents'] == 0


class TestBiasLearning:
    """Test Rule C: Bias learning from human decisions."""

    def create_event_file(self, tmp_path: Path, events: list) -> Path:
        event_file = tmp_path / "events.jsonl"
        with open(event_file, 'w') as f:
            for event in events:
                f.write(json.dumps(event) + '\n')
        return event_file

    def get_audit_log(self, audit_file: Path, event_index: int = 0) -> dict:
        with open(audit_file, 'r') as f:
            for i, line in enumerate(f):
                if i == event_index:
                    return json.loads(line)
        raise IndexError(f"Event index {event_index} not found")

    def test_first_human_acceptance_creates_bias(self, tmp_path):
        """
        Scenario: First human acceptance (supplier=1000, human=1300, delta=300)
        Expected: Bias becomes 300
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1300,  # Delta = +300
                "outcome": "QUOTE_ACCEPTED"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440002",
                "timestamp": 1700000200,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1100,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        # Third event should apply bias=300
        audit = self.get_audit_log(audit_file, 2)
        assert audit['bias_applied_cents'] == 300
        assert audit['final_price_cents'] == 1100 + 300  # 1400

    def test_median_with_odd_count_3_deltas(self, tmp_path):
        """
        Scenario: 3 deltas: [100, 200, 300]
        Expected: Bias = median([100, 200, 300]) = 200
        """
        events = []
        base_ts = 1700000000
        deltas = [100, 200, 300]

        for i, delta in enumerate(deltas):
            events.append({
                "event_id": f"550e8400-e29b-41d4-a716-4466554400{i*2:02d}",
                "timestamp": base_ts + (i * 200),
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            })
            events.append({
                "event_id": f"550e8400-e29b-41d4-a716-4466554400{i*2+1:02d}",
                "timestamp": base_ts + (i * 200) + 50,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1000 + delta,
                "outcome": "QUOTE_ACCEPTED"
            })

        # Test event
        events.append({
            "event_id": "550e8400-e29b-41d4-a716-446655440099",
            "timestamp": base_ts + 2000,
            "item_id": "item1",
            "source": "SUPPLIER",
            "price_cents": 1000,
            "outcome": "NONE"
        })

        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        # Last event should have bias=200 (median of [100, 200, 300])
        with open(audit_file, 'r') as f:
            lines = f.readlines()
            last_audit = json.loads(lines[-1])
            assert last_audit['bias_applied_cents'] == 200

    def test_median_with_even_count_4_deltas(self, tmp_path):
        """
        Scenario: 4 deltas: [100, 200, 300, 400]
        Expected: Bias = floor((200 + 300) / 2) = 250
        """
        events = []
        base_ts = 1700000000
        deltas = [100, 200, 300, 400]

        for i, delta in enumerate(deltas):
            events.append({
                "event_id": f"550e8400-e29b-41d4-a716-4466554400{i*2:02d}",
                "timestamp": base_ts + (i * 200),
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            })
            events.append({
                "event_id": f"550e8400-e29b-41d4-a716-4466554400{i*2+1:02d}",
                "timestamp": base_ts + (i * 200) + 50,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1000 + delta,
                "outcome": "QUOTE_ACCEPTED"
            })

        # Test event
        events.append({
            "event_id": "550e8400-e29b-41d4-a716-446655440099",
            "timestamp": base_ts + 2000,
            "item_id": "item1",
            "source": "SUPPLIER",
            "price_cents": 1000,
            "outcome": "NONE"
        })

        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        # Last event should have bias=250 (median of [100, 200, 300, 400])
        with open(audit_file, 'r') as f:
            lines = f.readlines()
            last_audit = json.loads(lines[-1])
            assert last_audit['bias_applied_cents'] == 250

    def test_keeps_only_last_5_deltas(self, tmp_path):
        """
        Scenario: 6 deltas created, should keep only last 5
        Deltas: [100, 150, 200, 250, 300, 350]
        Expected: Keep [150, 200, 250, 300, 350], bias = median = 250

        Note: Using smaller deltas to avoid triggering circuit breaker (Rule E).
        Circuit breaker rejects human prices > 150% of supplier (max delta = 500 for supplier=1000).
        """
        events = []
        base_ts = 1700000000
        deltas = [100, 150, 200, 250, 300, 350]  # All within circuit breaker threshold

        for i, delta in enumerate(deltas):
            events.append({
                "event_id": f"550e8400-e29b-41d4-a716-4466554400{i*2:02d}",
                "timestamp": base_ts + (i * 200),
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            })
            events.append({
                "event_id": f"550e8400-e29b-41d4-a716-4466554400{i*2+1:02d}",
                "timestamp": base_ts + (i * 200) + 50,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1000 + delta,
                "outcome": "QUOTE_ACCEPTED"
            })

        # Test event
        events.append({
            "event_id": "550e8400-e29b-41d4-a716-446655440099",
            "timestamp": base_ts + 3000,
            "item_id": "item1",
            "source": "SUPPLIER",
            "price_cents": 1000,
            "outcome": "NONE"
        })

        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        # Last event should have bias=250 (median of last 5: [150, 200, 250, 300, 350])
        with open(audit_file, 'r') as f:
            lines = f.readlines()
            last_audit = json.loads(lines[-1])
            assert last_audit['bias_applied_cents'] == 250

    def test_negative_delta(self, tmp_path):
        """
        Scenario: Human accepts BELOW supplier price (supplier=1000, human=800, delta=-200)
        Expected: Bias becomes -200
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 800,  # Delta = -200
                "outcome": "QUOTE_ACCEPTED"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440002",
                "timestamp": 1700000200,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1100,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        # Third event should apply bias=-200
        audit = self.get_audit_log(audit_file, 2)
        assert audit['bias_applied_cents'] == -200
        assert audit['final_price_cents'] == 1100 - 200  # 900

    def test_zero_delta(self, tmp_path):
        """
        Scenario: Human accepts at exact supplier price (delta=0)
        Expected: Bias becomes 0
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1000,  # Delta = 0
                "outcome": "QUOTE_ACCEPTED"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440002",
                "timestamp": 1700000200,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1100,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        # Third event should apply bias=0
        audit = self.get_audit_log(audit_file, 2)
        assert audit['bias_applied_cents'] == 0
        assert audit['final_price_cents'] == 1100


class TestBiasApplication:
    """Test that bias is correctly applied to prices."""

    def create_event_file(self, tmp_path: Path, events: list) -> Path:
        event_file = tmp_path / "events.jsonl"
        with open(event_file, 'w') as f:
            for event in events:
                f.write(json.dumps(event) + '\n')
        return event_file

    def get_audit_log(self, audit_file: Path, event_index: int = 0) -> dict:
        with open(audit_file, 'r') as f:
            for i, line in enumerate(f):
                if i == event_index:
                    return json.loads(line)
        raise IndexError(f"Event index {event_index} not found")

    def test_negative_bias_clamped_to_zero(self, tmp_path):
        """
        Scenario: Large negative bias would make price negative
        Expected: Final price clamped to 0 (prices can't be negative)
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 100,  # Delta = -900
                "outcome": "QUOTE_ACCEPTED"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440002",
                "timestamp": 1700000200,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 500,  # 500 - 900 = -400, should clamp to 0
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        audit = self.get_audit_log(audit_file, 2)
        assert audit['bias_applied_cents'] == -900
        assert audit['final_price_cents'] == 0  # Clamped

    def test_bias_applied_to_historic(self, tmp_path):
        """
        Scenario: Supplier expired, bias should apply to historic price
        Expected: historic_price + bias
        """
        events = [
            # Learn bias
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1300,  # Bias = 300
                "outcome": "QUOTE_ACCEPTED"
            },
            # Supplier expires
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440002",
                "timestamp": 1700000200,
                "item_id": "item1",
                "source": "HISTORIC",
                "price_cents": 950,
                "outcome": "NONE"
            },
            # Test: supplier expired, should use historic + bias
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440003",
                "timestamp": 1700010000,  # Way later, supplier expired
                "item_id": "item1",
                "source": "HISTORIC",
                "price_cents": 950,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        audit = self.get_audit_log(audit_file, 3)
        assert audit['decision'] == 'USED_HISTORIC_WITH_BIAS'
        assert audit['bias_applied_cents'] == 300
        assert audit['final_price_cents'] == 950 + 300  # 1250


class TestTimeDecay:
    """Test Rule D: Time decay of bias."""

    def create_event_file(self, tmp_path: Path, events: list) -> Path:
        event_file = tmp_path / "events.jsonl"
        with open(event_file, 'w') as f:
            for event in events:
                f.write(json.dumps(event) + '\n')
        return event_file

    def get_audit_log(self, audit_file: Path, event_index: int = 0) -> dict:
        with open(audit_file, 'r') as f:
            for i, line in enumerate(f):
                if i == event_index:
                    return json.loads(line)
        raise IndexError(f"Event index {event_index} not found")

    def test_no_decay_within_7_days(self, tmp_path):
        """
        Scenario: Event 6 days after bias was set
        Expected: Bias unchanged
        """
        SEVEN_DAYS = 7 * 24 * 60 * 60
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1300,  # Bias = 300
                "outcome": "QUOTE_ACCEPTED"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440002",
                "timestamp": 1700000100 + (SEVEN_DAYS - 1000),  # 6 days + some change
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        audit = self.get_audit_log(audit_file, 2)
        assert audit['bias_applied_cents'] == 300  # No decay

    def test_decay_after_8_days_one_period(self, tmp_path):
        """
        Scenario: Event 8 days after bias was set (bias=300)
        Expected: Bias halved to 150
        """
        SEVEN_DAYS = 7 * 24 * 60 * 60
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1300,  # Bias = 300
                "outcome": "QUOTE_ACCEPTED"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440002",
                "timestamp": 1700000100 + SEVEN_DAYS + 86400,  # 8 days later
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        audit = self.get_audit_log(audit_file, 2)
        assert audit['bias_applied_cents'] == 150  # 300 / 2

    def test_decay_after_15_days_two_periods(self, tmp_path):
        """
        Scenario: Event 15 days after bias was set (bias=300)
        Expected: Bias halved twice: 300 → 150 → 75
        """
        SEVEN_DAYS = 7 * 24 * 60 * 60
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1300,  # Bias = 300
                "outcome": "QUOTE_ACCEPTED"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440002",
                "timestamp": 1700000100 + (SEVEN_DAYS * 2) + 86400,  # 15 days later
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        audit = self.get_audit_log(audit_file, 2)
        assert audit['bias_applied_cents'] == 75  # 300 / 4

    def test_time_decay_clears_old_deltas(self, tmp_path):
        """
        Scenario: Time decay triggers, old deltas should be cleared
        Expected: After decay, state should have empty deltas list
        """
        SEVEN_DAYS = 7 * 24 * 60 * 60
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1300,  # Bias = 300, delta = 300
                "outcome": "QUOTE_ACCEPTED"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440002",
                "timestamp": 1700000100 + SEVEN_DAYS + 86400,  # Trigger decay
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        # Check state file - deltas should be cleared
        with open(state_file, 'r') as f:
            state = json.load(f)
            assert state['items']['item1']['accepted_human_deltas_cents'] == []

    def test_learning_after_decay_doesnt_resurrect_old_deltas(self, tmp_path):
        """
        Scenario: Bias decays, then new human decision
        Expected: New bias based ONLY on new delta, not old ones
        """
        SEVEN_DAYS = 7 * 24 * 60 * 60
        events = [
            # Learn initial bias
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1600,  # Delta = 600
                "outcome": "QUOTE_ACCEPTED"
            },
            # Trigger decay (8 days later)
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440002",
                "timestamp": 1700000100 + SEVEN_DAYS + 86400,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            # New human decision after decay
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440003",
                "timestamp": 1700000100 + SEVEN_DAYS + 86500,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440004",
                "timestamp": 1700000100 + SEVEN_DAYS + 86600,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1100,  # Delta = 100
                "outcome": "QUOTE_ACCEPTED"
            },
            # Test event
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440005",
                "timestamp": 1700000100 + SEVEN_DAYS + 86700,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        # Last event should have bias=100 (only from new delta)
        # NOT influenced by old delta of 600
        audit = self.get_audit_log(audit_file, 5)
        assert audit['bias_applied_cents'] == 100

    def test_multiple_events_after_decay_dont_decay_again(self, tmp_path):
        """
        Scenario: Decay triggers once, then multiple events follow
        Expected: Decay only happens once, not on every event
        """
        SEVEN_DAYS = 7 * 24 * 60 * 60
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1400,  # Bias = 400
                "outcome": "QUOTE_ACCEPTED"
            },
            # Event 8 days later - should decay to 200
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440002",
                "timestamp": 1700000100 + SEVEN_DAYS + 86400,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            # Another event 1 minute later - should NOT decay again
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440003",
                "timestamp": 1700000100 + SEVEN_DAYS + 86460,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        # Both events should have same bias (200)
        audit2 = self.get_audit_log(audit_file, 2)
        audit3 = self.get_audit_log(audit_file, 3)
        assert audit2['bias_applied_cents'] == 200
        assert audit3['bias_applied_cents'] == 200  # Same, not decayed again

    def test_time_decay_persists_in_state(self, tmp_path):
        """
        Scenario: Time decay happens, state file should reflect decayed bias
        Expected: State file shows decayed bias, not original
        """
        SEVEN_DAYS = 7 * 24 * 60 * 60
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440001",
                "timestamp": 1700000100,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1400,  # Bias = 400
                "outcome": "QUOTE_ACCEPTED"
            },
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440002",
                "timestamp": 1700000100 + SEVEN_DAYS + 86400,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 1000,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        # Check state file
        with open(state_file, 'r') as f:
            state = json.load(f)
            assert state['items']['item1']['bias_cents'] == 200  # Decayed from 400


class TestEdgeCases:
    """Test edge cases and error conditions."""

    def create_event_file(self, tmp_path: Path, events: list) -> Path:
        event_file = tmp_path / "events.jsonl"
        with open(event_file, 'w') as f:
            for event in events:
                f.write(json.dumps(event) + '\n')
        return event_file

    def test_no_valid_price_source_error(self, tmp_path):
        """
        Scenario: Human rejected with no fallback prices
        Expected: Should raise error
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "HUMAN",
                "price_cents": 1000,
                "outcome": "QUOTE_REJECTED"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)

        with pytest.raises(ValueError, match="No valid price source"):
            engine.process_events(event_file)

    def test_price_zero(self, tmp_path):
        """
        Scenario: Prices can be zero
        Expected: Should work normally
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 0,
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        assert stats['events_processed'] == 1

    def test_very_large_prices(self, tmp_path):
        """
        Scenario: Very large prices (testing integer limits)
        Expected: Should work with large integers
        """
        events = [
            {
                "event_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": 1700000000,
                "item_id": "item1",
                "source": "SUPPLIER",
                "price_cents": 999999999,  # ~$10M
                "outcome": "NONE"
            }
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        assert stats['events_processed'] == 1


class TestDeterminism:
    """Test deterministic behavior."""

    def create_event_file(self, tmp_path: Path, events: list) -> Path:
        event_file = tmp_path / "events.jsonl"
        with open(event_file, 'w') as f:
            for event in events:
                f.write(json.dumps(event) + '\n')
        return event_file

    def test_same_events_same_hash(self, tmp_path):
        """
        Scenario: Process same events twice
        Expected: Final state hash should be identical
        """
        events = [
            {"event_id": "550e8400-e29b-41d4-a716-446655440000", "timestamp": 1700000000, "item_id": "item1", "source": "SUPPLIER", "price_cents": 1000, "outcome": "NONE"},
            {"event_id": "550e8400-e29b-41d4-a716-446655440001", "timestamp": 1700000100, "item_id": "item1", "source": "HUMAN", "price_cents": 1300, "outcome": "QUOTE_ACCEPTED"},
            {"event_id": "550e8400-e29b-41d4-a716-446655440002", "timestamp": 1700000200, "item_id": "item1", "source": "SUPPLIER", "price_cents": 1100, "outcome": "NONE"},
        ]
        event_file = self.create_event_file(tmp_path, events)

        # Process first time
        state_file1 = tmp_path / "state1.json"
        audit_file1 = tmp_path / "audit1.jsonl"
        engine1 = PricingEngine(state_file1, audit_file1)
        stats1 = engine1.process_events(event_file)

        # Process second time
        state_file2 = tmp_path / "state2.json"
        audit_file2 = tmp_path / "audit2.jsonl"
        engine2 = PricingEngine(state_file2, audit_file2)
        stats2 = engine2.process_events(event_file)

        # Hashes must match
        assert stats1['final_hash'] == stats2['final_hash']

    def test_multiple_items_tracked_independently(self, tmp_path):
        """
        Scenario: Multiple items being priced simultaneously
        Expected: Each item has independent bias
        """
        events = [
            # Item 1
            {"event_id": "550e8400-e29b-41d4-a716-446655440000", "timestamp": 1700000000, "item_id": "item1", "source": "SUPPLIER", "price_cents": 1000, "outcome": "NONE"},
            {"event_id": "550e8400-e29b-41d4-a716-446655440001", "timestamp": 1700000100, "item_id": "item1", "source": "HUMAN", "price_cents": 1300, "outcome": "QUOTE_ACCEPTED"},
            # Item 2
            {"event_id": "550e8400-e29b-41d4-a716-446655440002", "timestamp": 1700000200, "item_id": "item2", "source": "SUPPLIER", "price_cents": 2000, "outcome": "NONE"},
            {"event_id": "550e8400-e29b-41d4-a716-446655440003", "timestamp": 1700000300, "item_id": "item2", "source": "HUMAN", "price_cents": 2500, "outcome": "QUOTE_ACCEPTED"},
            # Test both
            {"event_id": "550e8400-e29b-41d4-a716-446655440004", "timestamp": 1700000400, "item_id": "item1", "source": "SUPPLIER", "price_cents": 1100, "outcome": "NONE"},
            {"event_id": "550e8400-e29b-41d4-a716-446655440005", "timestamp": 1700000500, "item_id": "item2", "source": "SUPPLIER", "price_cents": 2100, "outcome": "NONE"},
        ]
        event_file = self.create_event_file(tmp_path, events)
        state_file = tmp_path / "state.json"
        audit_file = tmp_path / "audit.jsonl"

        engine = PricingEngine(state_file, audit_file)
        stats = engine.process_events(event_file)

        # Check state - should have independent biases
        with open(state_file, 'r') as f:
            state = json.load(f)
            assert state['items']['item1']['bias_cents'] == 300  # 1300 - 1000
            assert state['items']['item2']['bias_cents'] == 500  # 2500 - 2000
