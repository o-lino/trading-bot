from enum import IntEnum
from dataclasses import dataclass, field
from typing import List, Optional


class Phase(IntEnum):
    PHASE_0 = 0
    PHASE_1 = 1
    PHASE_2 = 2
    PHASE_3 = 3
    PAUSE = 4


@dataclass(frozen=True)
class StateMachineConfig:
    INITIAL_DEPOSIT: float
    TAX_RATE: float = 0.20
    BUFFER_POOL_THRESHOLD: float = 50000.0
    INCOME_NET_TARGET: float = 20000.0
    MAX_EQUITY_CAP: float = 5000000.0
    HYSTERESIS_AMOUNT: float = 1000.0


@dataclass(frozen=True)
class StateMachineOutput:
    phase: Phase
    allowed_strategies: List[str]
    max_risk_amount: float
    max_risk_percent: float
    gross_target: Optional[float] = None
    enforcement_rules: List[str] = field(default_factory=list)


class StateMachine:
    def __init__(self, config: StateMachineConfig):
        self.config = config
        self.last_phase: Phase = Phase.PHASE_0

    def determine_state(
        self,
        current_equity: float,
        total_withdrawn: float,
        pending_withdrawal: float,
        llm_costs_month: float,
        vps_costs_month: float,
        monthly_net_profit: float,
        monthly_gross_profit: float,
        is_yield_gate_locked: bool = False
    ) -> StateMachineOutput:

        if total_withdrawn < self.config.INITIAL_DEPOSIT:
            if pending_withdrawal >= self.config.INITIAL_DEPOSIT:
                return self._create_output(
                    Phase.PAUSE,
                    [],
                    0.0,
                    0.0,
                    enforcement_rules=["PAUSE: Pending_Withdrawal >= INITIAL_DEPOSIT. Manual withdrawal required."]
                )

            return self._create_output(
                Phase.PHASE_0,
                ["Statistical Arbitrage (Pairs Trading)"],
                0.005 * current_equity,
                0.5,
                enforcement_rules=[
                    "REJECT single-leg directional trades",
                    "ONLY accept dual-leg hedged orders"
                ]
            )

        buffer_threshold = self.config.BUFFER_POOL_THRESHOLD
        if self.last_phase > Phase.PHASE_1:
            buffer_threshold -= self.config.HYSTERESIS_AMOUNT

        current_buffer = current_equity - self.config.INITIAL_DEPOSIT

        if current_buffer < buffer_threshold:
            return self._create_output(
                Phase.PHASE_1,
                ["StatArb", "Mean Reversion"],
                0.01 * current_equity,
                1.0
            )

        gross_target = (self.config.INCOME_NET_TARGET + llm_costs_month + vps_costs_month) / (1 - self.config.TAX_RATE)

        net_target = self.config.INCOME_NET_TARGET
        if self.last_phase == Phase.PHASE_3:
            net_target -= self.config.HYSTERESIS_AMOUNT

        if monthly_net_profit < net_target:
            if is_yield_gate_locked or monthly_gross_profit >= gross_target:
                return self._create_output(
                    Phase.PHASE_2,
                    [],
                    0.0,
                    0.0,
                    gross_target=gross_target,
                    enforcement_rules=[f"YIELD GATE LOCKED: Target {gross_target:.2f} reached. Trading halted for the month."]
                )

            return self._create_output(
                Phase.PHASE_2,
                ["VWAP / Order Flow Alignment"],
                0.02 * current_equity,
                2.0,
                gross_target=gross_target,
                enforcement_rules=[
                    "Reject BUY below Daily VWAP",
                    "Trade with institutional trend"
                ]
            )


        surplus = current_equity - (self.config.INITIAL_DEPOSIT + self.config.BUFFER_POOL_THRESHOLD)
        if surplus < 0:
            surplus = 0

        max_risk_amount = 0.05 * surplus
        max_risk_percent = (max_risk_amount / current_equity * 100) if current_equity > 0 else 0

        if current_equity < self.config.MAX_EQUITY_CAP:
            return self._create_output(
                Phase.PHASE_3,
                ["Trend Following with Pyramiding"],
                max_risk_amount,
                max_risk_percent,
                enforcement_rules=[
                    "FORCED Pyramiding: Add 50% volume at 1R profit",
                    "Move Stop Loss to breakeven at 1R profit",
                    f"Risk calculated ONLY on surplus: {surplus:.2f}"
                ]
            )

        return self._create_output(
            Phase.PHASE_3,
            ["Trend Following with Pyramiding"],
            max_risk_amount,
            max_risk_percent,
            enforcement_rules=["Target Equity Reached (5M)"]
        )

    def _create_output(self, phase: Phase, strategies: List[str], risk_amount: float, risk_percent: float, **kwargs) -> StateMachineOutput:
        object.__setattr__(self, 'last_phase', phase)
        return StateMachineOutput(
            phase=phase,
            allowed_strategies=strategies,
            max_risk_amount=risk_amount,
            max_risk_percent=risk_percent,
            **kwargs
        )
