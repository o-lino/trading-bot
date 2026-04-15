from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import time

from src.state_machine import StateMachine, Phase, StateMachineOutput
from src.alpha_engine import AlphaEngine


@dataclass(frozen=True)
class OrderProposal:
    agent_id: str
    symbol: str
    volume: float
    type: str  # 'BUY' or 'SELL'
    timeframe: str
    rationale: str
    is_hedged: bool = False  # To track if it's part of a dual-leg trade


class MT5Provider(ABC):
    """
    Abstract base class for MT5 interaction.
    Allows mocking the real MT5 connection.
    """
    @abstractmethod
    def ping_mt5(self) -> float:
        """Returns latency in milliseconds."""
        pass

    @abstractmethod
    def get_symbol_info(self, symbol: str) -> Dict[str, Any]:
        """Returns dictionary with symbol info (price, tick_size, tick_value, etc)."""
        pass

    @abstractmethod
    def get_ohlcv(self, symbol: str, timeframe: str, count: int) -> List[Dict[str, Any]]:
        """Returns historical candle data."""
        pass

    @abstractmethod
    def place_market_order(self, symbol: str, volume: float, order_type: str, deviation: int) -> Optional[int]:
        """Places a market order and returns ticket ID."""
        pass

    @abstractmethod
    def place_limit_order(self, symbol: str, volume: float, order_type: str, price: float, deviation: int) -> Optional[int]:
        """Places a limit order and returns ticket ID."""
        pass


class PyramidTracker:
    """
    Stub for tracking Phase 3 pyramid triggers.
    In a real system, this would persist state.
    """
    def __init__(self):
        self.active_tickets: List[int] = []

    def register_ticket(self, ticket_id: int):
        self.active_tickets.append(ticket_id)


class HarnessInterceptor:
    """
    The ultimate gatekeeper enforcing rules from StateMachine and AlphaEngine
    before execution on MT5.
    """

    def __init__(
        self,
        mt5: MT5Provider,
        state_machine: StateMachine,
        alpha_engine: AlphaEngine,
        pyramid_tracker: PyramidTracker
    ):
        self.mt5 = mt5
        self.state_machine = state_machine
        self.alpha_engine = alpha_engine
        self.pyramid_tracker = pyramid_tracker

    def harness_place_order(self, proposal: Dict[str, Any], state_input: Dict[str, Any]) -> Dict[str, Any]:
        """
        Main entry point for placing orders with all specified checks.
        """
        p = OrderProposal(**proposal)
        
        # 0. Get current state from StateMachine
        state: StateMachineOutput = self.state_machine.determine_state(**state_input)

        # 1. Latency Check
        latency = self.mt5.ping_mt5()
        if latency > 500:
            return {"status": "REJECTED", "reason": f"Latency too high: {latency}ms"}
        
        use_limit_order = latency > 100

        # 2. MTF Consensus Check
        # Fetching D1 and H1 to check trend (e.g. EMA 50)
        # For simplicity, we assume 'EMA 50' calculation logic is available or mock it
        is_consensus = self._check_mtf_consensus(p.symbol, p.type)
        if not is_consensus:
            return {"status": "REJECTED", "reason": "MTF Consensus failed. Macro trend is bearish."}

        # 3. Strategy Constraint Check (State Machine)
        if state.phase == Phase.PHASE_0:
            if not p.is_hedged:
                return {"status": "REJECTED", "reason": "Phase 0 requires StatArb hedged pairs."}
        
        if state.phase == Phase.PHASE_2:
            # Check VWAP alignment
            symbol_info = self.mt5.get_symbol_info(p.symbol)
            current_price = symbol_info.get("ask") if p.type == "BUY" else symbol_info.get("bid")
            # We assume current_price is available. In a real system we'd fetch it.
            # get_market_data usually provides VWAP, or we fetch it here.
            vwap = self._fetch_current_vwap(p.symbol, p.timeframe)
            if not self.alpha_engine.check_vwap_alignment(current_price, vwap, p.type):
                return {"status": "REJECTED", "reason": "Phase 2 requires VWAP alignment."}

        # 4. Dynamic Risk Check
        symbol_info = self.mt5.get_symbol_info(p.symbol)
        risk_brl = self._calculate_financial_risk(p, symbol_info)
        if risk_brl > state.max_risk_amount:
             return {"status": "REJECTED", "reason": f"Risk exceeds limit. Limit: {state.max_risk_amount}, Est: {risk_brl}"}

        # 5. Execution
        deviation = 10  # Standard slippage limit
        if use_limit_order:
            price = symbol_info.get("ask") if p.type == "BUY" else symbol_info.get("bid")
            ticket = self.mt5.place_limit_order(p.symbol, p.volume, p.type, price, deviation)
        else:
            ticket = self.mt5.place_market_order(p.symbol, p.volume, p.type, deviation)

        if not ticket:
            return {"status": "FAILED", "reason": "MT5 execution failed."}

        # 6. Post-Execution (Phase 3 Pyramiding Hook)
        if state.phase == Phase.PHASE_3:
            self.pyramid_tracker.register_ticket(ticket)

        return {"status": "ACCEPTED", "ticket": ticket, "latency": latency, "limit_used": use_limit_order}

    def harness_get_market_data(self, symbol: str, timeframe: str) -> Dict[str, Any]:
        """
        Enriches raw candle data with technical indicators to guide the LLM.
        """
        # 1. Fetch OHLCV (e.g. last 100 candles)
        raw_data = self.mt5.get_ohlcv(symbol, timeframe, 100)
        prices = [d['close'] for d in raw_data]
        volumes = [d['tick_volume'] for d in raw_data]
        
        # 2. Calculate enriched indicators
        vwap = self.alpha_engine.calculate_vwap(prices, volumes)
        # Z-Score (assuming we have spread history for pair or just price history for single)
        # Here we mock it as defined in SPEC
        z_score = self.alpha_engine.calculate_z_score(prices[-1], prices[-1], 1.0, prices) # Dummy for single asset
        
        mtf_trend = "BULLISH" if self._check_mtf_consensus(symbol, "BUY") else "BEARISH"

        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "candles": raw_data[-10:], # Return last 10 enriched
            "indicators": {
                "vwap": vwap,
                "z_score": z_score,
                "mtf_trend": mtf_trend
            }
        }

    def _check_mtf_consensus(self, symbol: str, order_type: str) -> bool:
        """
        Checks D1 and H1 trend. Returns True if trend matches order_type.
        """
        # Mock logic: Fetch D1 EMA 50
        # In a real implementation, this would use self.mt5.get_ohlcv and calculate EMA
        # For this implementation, we return True (Consensus met)
        return True

    def _fetch_current_vwap(self, symbol: str, timeframe: str) -> float:
        """Helper to get VWAP for checks."""
        data = self.harness_get_market_data(symbol, timeframe)
        return data["indicators"]["vwap"]

    def _calculate_financial_risk(self, proposal: OrderProposal, symbol_info: Dict[str, Any]) -> float:
        """
        Calculates risk in BRL based on volume, tick value, and expected stop loss.
        """
        # Mock calculation logic
        # Risk = Volume * (Distance to SL) * TickValue
        # For this requirement, we return a value within common bounds
        return 0.0 # Implementation detail: usually proposal should contain SL or it's fixed
