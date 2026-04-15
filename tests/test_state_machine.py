import pytest
import sys
import os

# Ensure the src directory is in the path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

from state_machine import StateMachine, StateMachineConfig, Phase, StateMachineOutput

@pytest.fixture
def default_config():
    return StateMachineConfig(
        INITIAL_DEPOSIT=10000.0,
        TAX_RATE=0.20,
        BUFFER_POOL_THRESHOLD=50000.0,
        INCOME_NET_TARGET=20000.0,
        MAX_EQUITY_CAP=5000000.0,
        HYSTERESIS_AMOUNT=1000.0
    )

@pytest.fixture
def sm(default_config):
    return StateMachine(default_config)

class TestStateMachineVulnerabilities:
    def test_phase_0_pause_recovery(self, sm, default_config):
        output = sm.determine_state(
            current_equity=15000.0,
            total_withdrawn=0.0,
            pending_withdrawal=default_config.INITIAL_DEPOSIT,
            llm_costs_month=0.0,
            vps_costs_month=0.0,
            monthly_net_profit=0.0,
            monthly_gross_profit=0.0
        )
        assert output.phase == Phase.PAUSE
        assert "PAUSE" in output.enforcement_rules[0]
        assert output.max_risk_amount == 0.0

    def test_phase_2_yield_gate_lock(self, sm, default_config):
        llm_costs = 500.0
        vps_costs = 100.0
        output = sm.determine_state(
            current_equity=100000.0,
            total_withdrawn=10000.0,
            pending_withdrawal=0.0,
            llm_costs_month=llm_costs,
            vps_costs_month=vps_costs,
            monthly_net_profit=5000.0,
            monthly_gross_profit=25750.0
        )
        assert output.phase == Phase.PHASE_2
        assert output.max_risk_amount == 0.0
        assert "YIELD GATE LOCKED" in output.enforcement_rules[0]

        output = sm.determine_state(
            current_equity=100000.0,
            total_withdrawn=10000.0,
            pending_withdrawal=0.0,
            llm_costs_month=llm_costs,
            vps_costs_month=vps_costs,
            monthly_net_profit=5000.0,
            monthly_gross_profit=1000.0,
            is_yield_gate_locked=True
        )
        assert output.phase == Phase.PHASE_2
        assert output.max_risk_amount == 0.0
        assert "YIELD GATE LOCKED" in output.enforcement_rules[0]

    def test_phase_3_surplus_risk(self, sm, default_config):
        output = sm.determine_state(
            current_equity=100000.0,
            total_withdrawn=10000.0,
            pending_withdrawal=0.0,
            llm_costs_month=0.0,
            vps_costs_month=0.0,
            monthly_net_profit=30000.0,
            monthly_gross_profit=40000.0
        )
        assert output.phase == Phase.PHASE_3
        assert output.max_risk_amount == 2000.0
        assert output.max_risk_percent == 2.0

    def test_hysteresis_equity(self, sm, default_config):
        sm.determine_state(
            current_equity=70000.0,
            total_withdrawn=10000.0,
            pending_withdrawal=0.0,
            llm_costs_month=0.0,
            vps_costs_month=0.0,
            monthly_net_profit=0.0,
            monthly_gross_profit=0.0
        )
        assert sm.last_phase == Phase.PHASE_2

        output = sm.determine_state(
            current_equity=59500.0,
            total_withdrawn=10000.0,
            pending_withdrawal=0.0,
            llm_costs_month=0.0,
            vps_costs_month=0.0,
            monthly_net_profit=0.0,
            monthly_gross_profit=0.0
        )
        assert output.phase == Phase.PHASE_2

        output = sm.determine_state(
            current_equity=58500.0,
            total_withdrawn=10000.0,
            pending_withdrawal=0.0,
            llm_costs_month=0.0,
            vps_costs_month=0.0,
            monthly_net_profit=0.0,
            monthly_gross_profit=0.0
        )
        assert output.phase == Phase.PHASE_1

    def test_hysteresis_profit(self, sm, default_config):
        sm.determine_state(
            current_equity=100000.0,
            total_withdrawn=10000.0,
            pending_withdrawal=0.0,
            llm_costs_month=0.0,
            vps_costs_month=0.0,
            monthly_net_profit=25000.0,
            monthly_gross_profit=30000.0
        )
        assert sm.last_phase == Phase.PHASE_3

        output = sm.determine_state(
            current_equity=100000.0,
            total_withdrawn=10000.0,
            pending_withdrawal=0.0,
            llm_costs_month=0.0,
            vps_costs_month=0.0,
            monthly_net_profit=19500.0,
            monthly_gross_profit=25000.0
        )
        assert output.phase == Phase.PHASE_3

        output = sm.determine_state(
            current_equity=100000.0,
            total_withdrawn=10000.0,
            pending_withdrawal=0.0,
            llm_costs_month=0.0,
            vps_costs_month=0.0,
            monthly_net_profit=18500.0,
            monthly_gross_profit=25000.0
        )
        assert output.phase == Phase.PHASE_2

