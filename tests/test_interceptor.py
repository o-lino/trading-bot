import pytest
from unittest.mock import MagicMock, patch
from src.interceptor import HarnessInterceptor, OrderProposal, MT5Provider, PyramidTracker
from src.state_machine import StateMachine, StateMachineConfig, Phase, StateMachineOutput
from src.alpha_engine import AlphaEngine

# --- Mocks and Fixtures ---

class MockMT5(MT5Provider):
    def ping_mt5(self): return 10.0
    def get_symbol_info(self, symbol): return {"ask": 1.1000, "bid": 1.0990}
    def get_ohlcv(self, symbol, timeframe, count): return [{"close": 1.1, "tick_volume": 100}] * count
    def place_market_order(self, symbol, volume, order_type, deviation): return 12345
    def place_limit_order(self, symbol, volume, order_type, price, deviation): return 54321

@pytest.fixture
def state_machine():
    config = StateMachineConfig(INITIAL_DEPOSIT=100000.0)
    return StateMachine(config)

@pytest.fixture
def alpha_engine():
    return AlphaEngine()

@pytest.fixture
def pyramid_tracker():
    return PyramidTracker()

@pytest.fixture
def interceptor(state_machine, alpha_engine, pyramid_tracker):
    mt5 = MockMT5()
    return HarnessInterceptor(mt5, state_machine, alpha_engine, pyramid_tracker)

@pytest.fixture
def base_proposal():
    return {
        "agent_id": "test_agent",
        "symbol": "EURUSD",
        "volume": 0.1,
        "type": "BUY",
        "timeframe": "M5",
        "rationale": "Test order",
        "is_hedged": False
    }

@pytest.fixture
def phase_0_input():
    return {
        "current_equity": 100000.0,
        "total_withdrawn": 0.0,
        "pending_withdrawal": 0.0,
        "llm_costs_month": 0.0,
        "vps_costs_month": 0.0,
        "monthly_net_profit": 0.0,
        "monthly_gross_profit": 0.0
    }

# --- Tests ---

def test_latency_rejection_high(interceptor, base_proposal, phase_0_input):
    interceptor.mt5.ping_mt5 = MagicMock(return_value=600.0)
    result = interceptor.harness_place_order(base_proposal, phase_0_input)
    assert result["status"] == "REJECTED"
    assert "Latency too high" in result["reason"]

def test_latency_use_limit_order(interceptor, base_proposal, phase_0_input):
    interceptor.mt5.ping_mt5 = MagicMock(return_value=150.0)
    interceptor.mt5.place_limit_order = MagicMock(return_value=999)
    base_proposal["is_hedged"] = True
    
    result = interceptor.harness_place_order(base_proposal, phase_0_input)
    assert result["status"] == "ACCEPTED"
    assert result["limit_used"] is True
    interceptor.mt5.place_limit_order.assert_called()

def test_phase_0_single_leg_rejection(interceptor, base_proposal, phase_0_input):
    base_proposal["is_hedged"] = False
    result = interceptor.harness_place_order(base_proposal, phase_0_input)
    assert result["status"] == "REJECTED"
    assert "Phase 0 requires StatArb hedged pairs" in result["reason"]

def test_phase_2_vwap_alignment_rejection(interceptor, base_proposal, alpha_engine):
    phase_2_input = {
        "current_equity": 160000.0,
        "total_withdrawn": 100001.0,
        "pending_withdrawal": 0.0,
        "llm_costs_month": 0.0,
        "vps_costs_month": 0.0,
        "monthly_net_profit": 5000.0,
        "monthly_gross_profit": 5000.0
    }
    
    interceptor.alpha_engine.check_vwap_alignment = MagicMock(return_value=False)
    interceptor._fetch_current_vwap = MagicMock(return_value=1.1000)
    
    result = interceptor.harness_place_order(base_proposal, phase_2_input)
    assert result["status"] == "REJECTED"
    assert "Phase 2 requires VWAP alignment" in result["reason"]

def test_risk_limit_exceeded(interceptor, base_proposal, phase_0_input):
    base_proposal["is_hedged"] = True
    interceptor._calculate_financial_risk = MagicMock(return_value=10000.0) 
    
    result = interceptor.harness_place_order(base_proposal, phase_0_input)
    assert result["status"] == "REJECTED"
    assert "Risk exceeds limit" in result["reason"]

def test_phase_3_pyramid_registration(interceptor, base_proposal, pyramid_tracker):
    phase_3_input = {
        "current_equity": 200000.0,
        "total_withdrawn": 100001.0,
        "pending_withdrawal": 0.0,
        "llm_costs_month": 0.0,
        "vps_costs_month": 0.0,
        "monthly_net_profit": 25000.0,
        "monthly_gross_profit": 30000.0
    }
    
    interceptor.mt5.place_market_order = MagicMock(return_value=888)
    interceptor.mt5.ping_mt5 = MagicMock(return_value=10.0)
    
    result = interceptor.harness_place_order(base_proposal, phase_3_input)
    assert result["status"] == "ACCEPTED"
    assert 888 in pyramid_tracker.active_tickets

def test_mtf_consensus_rejection(interceptor, base_proposal, phase_0_input):
    base_proposal["is_hedged"] = True
    interceptor._check_mtf_consensus = MagicMock(return_value=False)
    
    result = interceptor.harness_place_order(base_proposal, phase_0_input)
    assert result["status"] == "REJECTED"
    assert "MTF Consensus failed" in result["reason"]

def test_market_data_enrichment(interceptor):
    interceptor.alpha_engine.calculate_vwap = MagicMock(return_value=1.0950)
    interceptor.alpha_engine.calculate_z_score = MagicMock(return_value=-1.5)
    interceptor._check_mtf_consensus = MagicMock(return_value=True)
    
    data = interceptor.harness_get_market_data("EURUSD", "M5")
    assert "indicators" in data
    assert data["indicators"]["vwap"] == 1.0950
    assert data["indicators"]["z_score"] == -1.5
    assert data["indicators"]["mtf_trend"] == "BULLISH"

