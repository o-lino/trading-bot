import numpy as np
from typing import Dict, List, Optional, Tuple


class AlphaEngine:
    """
    AlphaEngine implements quantitative trading strategies and capital allocation logic.
    It includes UCB1 Bandit Allocator, Z-Score Statistical Arbitrage, VWAP Alignment,
    and Pyramiding logic.
    """

    def __init__(self, exploration_param: float = 2.0) -> None:
        """
        Initialize the AlphaEngine.

        Args:
            exploration_param (float): The 'C' parameter for UCB1 exploration.
        """
        self.c = exploration_param

    def calculate_ucb1_scores(
        self, 
        agent_profits: np.ndarray, 
        agent_trades: np.ndarray, 
        total_trades: int
    ) -> np.ndarray:
        """
        Calculate UCB1 scores for a set of agents.
        Score_i = Average_Profit_i + C * sqrt(ln(Total_Trades) / Trades_i)

        Args:
            agent_profits (np.ndarray): Historical average profit/win rate for each agent.
            agent_trades (np.ndarray): Number of trades performed by each agent.
            total_trades (int): Total number of trades across all agents.

        Returns:
            np.ndarray: UCB1 scores for each agent.
        """
        # Avoid division by zero for agents with no trades
        safe_trades = np.where(agent_trades == 0, 1e-9, agent_trades)
        
        exploration_term = self.c * np.sqrt(np.log(total_trades) / safe_trades)
        scores = agent_profits + exploration_term
        return scores

    def get_ucb1_allocation(self, scores: np.ndarray) -> np.ndarray:
        """
        Allocate capital based on UCB1 scores.
        Action: Routes 80% of Phase Margin to the Agent with the highest score.
        The remaining 20% is distributed among others (implicit requirement for exploration).

        Args:
            scores (np.ndarray): UCB1 scores for each agent.

        Returns:
            np.ndarray: Percentage allocation for each agent.
        """
        num_agents = len(scores)
        if num_agents == 0:
            return np.array([])
        
        allocation = np.zeros(num_agents)
        best_agent_idx = np.argmax(scores)
        
        allocation[best_agent_idx] = 0.80
        
        if num_agents > 1:
            remaining_share = 0.20 / (num_agents - 1)
            for i in range(num_agents):
                if i != best_agent_idx:
                    allocation[i] = remaining_share
        else:
            allocation[best_agent_idx] = 1.0  # Only one agent gets everything
            
        return allocation

    def calculate_z_score(self, price_a: float, price_b: float, hedge_ratio: float, spread_history: np.ndarray) -> float:
        """
        Calculate the Z-Score for a pair of assets.
        Spread = Price_A - (Hedge_Ratio * Price_B)
        Z = (Spread - Mean(Spread)) / StdDev(Spread)

        Args:
            price_a (float): Current price of asset A.
            price_b (float): Current price of asset B.
            hedge_ratio (float): Hedge ratio for the pair.
            spread_history (np.ndarray): Historical spread values.

        Returns:
            float: The current Z-Score.
        """
        current_spread = price_a - (hedge_ratio * price_b)
        mean_spread = np.mean(spread_history)
        std_spread = np.std(spread_history)
        
        if std_spread == 0:
            return 0.0
            
        z_score = (current_spread - mean_spread) / std_spread
        return float(z_score)

    def get_stat_arb_signal(self, z_score: float) -> str:
        """
        Determine StatArb signal based on Z-Score.
        - If Z > 2.0: Sell A, Buy B.
        - If Z < -2.0: Buy A, Sell B.
        - If Z crosses 0: Close both positions.

        Args:
            z_score (float): The current Z-Score.

        Returns:
            str: 'SELL_A_BUY_B', 'BUY_A_SELL_B', 'CLOSE', or 'WAIT'.
        """
        if z_score > 2.0:
            return 'SELL_A_BUY_B'
        elif z_score < -2.0:
            return 'BUY_A_SELL_B'
        elif abs(z_score) < 0.1:  # Using a small threshold for "crossing 0"
            return 'CLOSE'
        else:
            return 'WAIT'

    def calculate_vwap(self, prices: np.ndarray, volumes: np.ndarray) -> float:
        """
        Calculate Volume Weighted Average Price (VWAP).
        VWAP = Sum(Price * Volume) / Sum(Volume)

        Args:
            prices (np.ndarray): Array of prices.
            volumes (np.ndarray): Array of volumes.

        Returns:
            float: The VWAP value.
        """
        sum_volume = np.sum(volumes)
        if sum_volume == 0:
            return 0.0
            
        vwap = np.sum(prices * volumes) / sum_volume
        return float(vwap)

    def check_vwap_alignment(self, current_price: float, vwap: float, proposal_type: str) -> bool:
        """
        Verify if a trade proposal aligns with VWAP.
        - If Current_Price > VWAP: Only BUY proposals are accepted.
        - If Current_Price < VWAP: Only SELL proposals are accepted.

        Args:
            current_price (float): The current asset price.
            vwap (float): The current VWAP.
            proposal_type (str): 'BUY' or 'SELL'.

        Returns:
            bool: True if aligned, False otherwise.
        """
        if current_price > vwap and proposal_type == 'BUY':
            return True
        if current_price < vwap and proposal_type == 'SELL':
            return True
        return False

    def process_pyramiding(
        self, 
        current_price: float, 
        entry_price: float, 
        original_sl: float,
        highest_high: float,
        lowest_low: float,
        max_risk_amount: float,
        has_pyramided: bool = False,
        is_buy: bool = True,
        total_open_risk: float = 0.0,
        safety_buffer_pct: float = 0.005,
        pyramid_level: int = 0,
        max_pyramid_levels: int = 2
    ) -> Tuple[Optional[float], Optional[Dict[str, float]]]:
        """
        Implement Pyramiding & Trailing Stops logic.
        1. Moves Stop Loss to Breakeven when price reaches 1R profit.
        2. Opens NEW order with 50% original volume at 1R profit (if not already pyramided and within risk).
        3. Trails stop loss of all positions by 1R behind Highest High (BUY) or Lowest Low (SELL).

        Args:
            current_price (float): Current asset price.
            entry_price (float): Price at which the original position was opened.
            original_sl (float): Initial stop loss of the original position.
            highest_high (float): Highest price reached since trade entry (for BUY).
            lowest_low (float): Lowest price reached since trade entry (for SELL).
            max_risk_amount (float): Maximum allowed risk in currency (from StateMachine).
            has_pyramided (bool): Whether a pyramid order has already been placed for this trade.
            is_buy (bool): Direction of the trade.
            total_open_risk (float): Total accumulated risk from all open positions.
            safety_buffer_pct (float): Buffer percentage applied to breakeven to account for slippage.
            pyramid_level (int): Current pyramiding level (0 = original position).
            max_pyramid_levels (int): Maximum allowed pyramid levels.

        Returns:
            Tuple: (New Stop Loss, New Order Details if applicable)
        """
        risk = abs(entry_price - original_sl)
        if risk == 0:
            return None, None

        new_order = None
        final_stop = None
        
        breakeven_sl = entry_price + (risk * safety_buffer_pct) if is_buy else entry_price - (risk * safety_buffer_pct)

        if is_buy:
            profit = current_price - entry_price
            if profit >= risk:
                trailing_stop = highest_high - risk
                final_stop = max(breakeven_sl, trailing_stop)

                if not has_pyramided and pyramid_level < max_pyramid_levels:
                    new_order_risk = risk * 0.5
                    if total_open_risk + new_order_risk <= max_risk_amount:
                        new_order = {
                            'type': 'BUY',
                            'price': current_price,
                            'stop_loss': current_price - risk,
                            'volume_factor': 0.5
                        }
        else:
            profit = entry_price - current_price
            if profit >= risk:
                trailing_stop = lowest_low + risk
                final_stop = min(breakeven_sl, trailing_stop)

                if not has_pyramided and pyramid_level < max_pyramid_levels:
                    new_order_risk = risk * 0.5
                    if total_open_risk + new_order_risk <= max_risk_amount:
                        new_order = {
                            'type': 'SELL',
                            'price': current_price,
                            'stop_loss': current_price + risk,
                            'volume_factor': 0.5
                        }

        return final_stop, new_order
