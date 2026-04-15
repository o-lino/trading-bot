import pytest
import numpy as np
import sys
import os

# Ensure the src directory is in the path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../src')))

from alpha_engine import AlphaEngine

class TestAlphaEngine:
    
    @pytest.fixture
    def engine(self):
        return AlphaEngine(exploration_param=2.0)

    # --- UCB1 Tests ---
    
    def test_ucb1_math_consistency(self, engine):
        """Verify UCB1 score calculation matches the formula: Average_Profit_i + C * sqrt(ln(Total_Trades) / Trades_i)"""
        agent_profits = np.array([0.1, 0.2])
        agent_trades = np.array([10, 20])
        total_trades = 30
        
        scores = engine.calculate_ucb1_scores(agent_profits, agent_trades, total_trades)
        
        expected_0 = 0.1 + 2.0 * np.sqrt(np.log(30) / 10)
        expected_1 = 0.2 + 2.0 * np.sqrt(np.log(30) / 20)
        
        assert scores[0] == pytest.approx(expected_0)
        assert scores[1] == pytest.approx(expected_1)

    def test_ucb1_division_by_zero_edge_case(self, engine):
        """Test how the engine handles agents with zero trades (should not crash)."""
        agent_profits = np.array([0.0])
        agent_trades = np.array([0])
        total_trades = 10
        
        # Should not raise ZeroDivisionError
        scores = engine.calculate_ucb1_scores(agent_profits, agent_trades, total_trades)
        assert np.isfinite(scores).all()
        assert scores[0] > 0

    def test_ucb1_allocation_single_agent(self, engine):
        """If there is only one agent, it should get 100% allocation."""
        scores = np.array([10.5])
        allocation = engine.get_ucb1_allocation(scores)
        assert allocation[0] == 1.0

    def test_ucb1_allocation_multiple_agents(self, engine):
        """The highest score gets 80%, others share 20%."""
        scores = np.array([10.0, 5.0, 5.0])
        allocation = engine.get_ucb1_allocation(scores)
        
        assert allocation[0] == 0.80
        assert allocation[1] == 0.10
        assert allocation[2] == 0.10
        assert np.sum(allocation) == pytest.approx(1.0)

    # --- StatArb Tests ---

    def test_z_score_calculation(self, engine):
        """Verify Z-Score: Z = (Spread - Mean(Spread)) / StdDev(Spread)"""
        price_a = 105
        price_b = 100
        hedge_ratio = 1.0
        # Spread = 105 - 100 = 5
        spread_history = np.array([1, 2, 3, 4, 5]) # Mean = 3, StdDev = sqrt(2)
        
        z = engine.calculate_z_score(price_a, price_b, hedge_ratio, spread_history)
        
        expected_z = (5 - 3) / np.std(spread_history)
        assert z == pytest.approx(expected_z)

    def test_z_score_zero_std_dev(self, engine):
        """Adversarial: Test Z-Score calculation when all historical spreads are identical (StdDev = 0)."""
        spread_history = np.array([5, 5, 5])
        z = engine.calculate_z_score(10, 5, 1.0, spread_history)
        assert z == 0.0

    def test_stat_arb_signals(self, engine):
        """Verify signals: Z > 2 (Sell A Buy B), Z < -2 (Buy A Sell B), Z ~ 0 (Close)."""
        assert engine.get_stat_arb_signal(2.5) == 'SELL_A_BUY_B'
        assert engine.get_stat_arb_signal(-2.5) == 'BUY_A_SELL_B'
        assert engine.get_stat_arb_signal(0.05) == 'CLOSE'
        assert engine.get_stat_arb_signal(1.0) == 'WAIT'

    # --- VWAP Tests ---

    def test_vwap_math(self, engine):
        """Verify VWAP: Sum(Price * Volume) / Sum(Volume)"""
        prices = np.array([100, 110, 120])
        volumes = np.array([10, 20, 30])
        
        vwap = engine.calculate_vwap(prices, volumes)
        
        expected = (100*10 + 110*20 + 120*30) / (10 + 20 + 30)
        assert vwap == pytest.approx(expected)

    def test_vwap_zero_volume(self, engine):
        """Adversarial: Test VWAP when total volume is zero."""
        prices = np.array([100, 110])
        volumes = np.array([0, 0])
        assert engine.calculate_vwap(prices, volumes) == 0.0

    def test_vwap_alignment_logic(self, engine):
        """Verify alignment: Price > VWAP (Buy only), Price < VWAP (Sell only)."""
        vwap = 100.0
        
        # Price > VWAP
        assert engine.check_vwap_alignment(105.0, vwap, 'BUY') is True
        assert engine.check_vwap_alignment(105.0, vwap, 'SELL') is False
        
        # Price < VWAP
        assert engine.check_vwap_alignment(95.0, vwap, 'SELL') is True
        assert engine.check_vwap_alignment(95.0, vwap, 'BUY') is False

    # --- Pyramiding Tests ---

    def test_pyramiding_buy_at_1r_profit(self, engine):
        """
        Test Pyramiding (BUY):
        Entry: 100, SL: 90 -> Risk: 10
        Price reaches 110 (+1R), Highest High: 110
        Expected: Stop Loss moves to 100 (breakeven), New order opened.
        """
        current_price = 110.0
        entry_price = 100.0
        original_sl = 90.0
        
        new_sl, new_order = engine.process_pyramiding(
            current_price, 
            entry_price, 
            original_sl, 
            highest_high=110.0, 
            lowest_low=0.0, 
            max_risk_amount=50.0, 
            is_buy=True
        )
        
        assert new_sl == pytest.approx(100.05, abs=1e-9)
        assert new_order is not None
        assert new_order['type'] == 'BUY'
        assert new_order['price'] == 110.0
        assert new_order['stop_loss'] == 100.0
        assert new_order['volume_factor'] == 0.5

    def test_pyramiding_risk_violation(self, engine):
        """
        Test Risk Violation:
        New order risk (10 * 0.5 = 5) exceeds max_risk_amount (2).
        Expected: Stop loss moves, but NO new order.
        """
        new_sl, new_order = engine.process_pyramiding(
            current_price=110.0,
            entry_price=100.0,
            original_sl=90.0,
            highest_high=110.0,
            lowest_low=0.0,
            max_risk_amount=2.0, # Less than 5.0
            is_buy=True
        )
        assert new_sl == pytest.approx(100.05, abs=1e-9)
        assert new_order is None

    def test_pyramiding_one_shot_trigger(self, engine):
        """
        Test One-Shot Trigger:
        If has_pyramided is True, no new order should be opened.
        """
        new_sl, new_order = engine.process_pyramiding(
            current_price=110.0,
            entry_price=100.0,
            original_sl=90.0,
            highest_high=110.0,
            lowest_low=0.0,
            max_risk_amount=50.0,
            has_pyramided=True,
            is_buy=True
        )
        assert new_sl == pytest.approx(100.05, abs=1e-9)
        assert new_order is None

    def test_pyramiding_highest_high_trailing(self, engine):
        """
        Test Trailing Stop with Highest High:
        Entry 100, SL 90, Risk 10. Price 125, Highest High 130.
        Trailing SL = 130 - 10 = 120.
        """
        new_sl, _ = engine.process_pyramiding(
            current_price=125.0,
            entry_price=100.0,
            original_sl=90.0,
            highest_high=130.0,
            lowest_low=0.0,
            max_risk_amount=50.0,
            is_buy=True
        )
        assert new_sl == 120.0

    def test_pyramiding_sell_at_1r_profit(self, engine):
        """
        Test Pyramiding (SELL):
        Entry: 100, SL: 110 -> Risk: 10
        Price reaches 90 (+1R), Lowest Low: 90
        Expected: Stop Loss moves to 100, New order opened.
        """
        current_price = 90.0
        entry_price = 100.0
        original_sl = 110.0
        
        new_sl, new_order = engine.process_pyramiding(
            current_price, 
            entry_price, 
            original_sl, 
            highest_high=0.0, 
            lowest_low=90.0, 
            max_risk_amount=50.0, 
            is_buy=False
        )
        
        assert new_sl == pytest.approx(99.95, abs=1e-9)
        assert new_order is not None
        assert new_order['type'] == 'SELL'
        assert new_order['price'] == 90.0
        assert new_order['stop_loss'] == 100.0
        assert new_order['volume_factor'] == 0.5

    def test_pyramiding_lowest_low_trailing(self, engine):
        """
        Test Trailing Stop with Lowest Low (SELL):
        Entry 100, SL 110, Risk 10. Price 75, Lowest Low 70.
        Trailing SL = 70 + 10 = 80.
        """
        new_sl, _ = engine.process_pyramiding(
            current_price=75.0,
            entry_price=100.0,
            original_sl=110.0,
            highest_high=0.0,
            lowest_low=70.0,
            max_risk_amount=50.0,
            is_buy=False
        )
        assert new_sl == 80.0

    def test_pyramiding_no_action_below_1r(self, engine):
        """Should not trigger pyramiding if profit is less than risk."""
        new_sl, new_order = engine.process_pyramiding(
            current_price=105.0, 
            entry_price=100.0, 
            original_sl=90.0,
            highest_high=105.0,
            lowest_low=0.0,
            max_risk_amount=50.0,
            is_buy=True
        )
        assert new_sl is None
        assert new_order is None

    def test_pyramiding_zero_risk_edge_case(self, engine):
        """Adversarial: entry_price == stop_loss."""
        new_sl, new_order = engine.process_pyramiding(
            current_price=110.0, 
            entry_price=100.0, 
            original_sl=100.0,
            highest_high=110.0,
            lowest_low=0.0,
            max_risk_amount=50.0,
            is_buy=True
        )
        assert new_sl is None
        assert new_order is None
