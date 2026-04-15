import timeit
import numpy as np
import sys
import os

# Add src to path to import AlphaEngine
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../src')))

from alpha_engine import AlphaEngine

def profile_alpha_engine():
    engine = AlphaEngine(exploration_param=2.0)
    n = 100_000
    
    # Data for UCB1
    agent_profits = np.random.random(10)
    agent_trades = np.random.randint(1, 1000, 10)
    total_trades = int(np.sum(agent_trades))
    
    # Data for Z-Score
    price_a = 150.0
    price_b = 100.0
    hedge_ratio = 1.5
    spread_history = np.random.normal(0, 1, n)
    
    # Data for VWAP
    prices = np.random.random(n) * 100
    volumes = np.random.randint(1, 100, n)

    # Profiling calculate_ucb1_scores
    def run_ucb1():
        engine.calculate_ucb1_scores(agent_profits, agent_trades, total_trades)
    
    ucb1_time = timeit.timeit(run_ucb1, number=1000) / 1000
    print(f"calculate_ucb1_scores (10 agents): {ucb1_time*1000:.4f} ms")

    # Profiling calculate_z_score
    def run_z_score():
        engine.calculate_z_score(price_a, price_b, hedge_ratio, spread_history)
    
    z_score_time = timeit.timeit(run_z_score, number=100) / 100
    print(f"calculate_z_score ({n} elements): {z_score_time*1000:.4f} ms")

    # Profiling calculate_vwap
    def run_vwap():
        engine.calculate_vwap(prices, volumes)
    
    vwap_time = timeit.timeit(run_vwap, number=100) / 100
    print(f"calculate_vwap ({n} elements): {vwap_time*1000:.4f} ms")

    # Summary and Evaluation
    print("\n--- Evaluation ---")
    total_critical_path_ms = (z_score_time + vwap_time) * 1000
    print(f"Total Critical Path Latency (Z-Score + VWAP): {total_critical_path_ms:.4f} ms")
    
    if total_critical_path_ms > 5.0:
        print("REJECTED: Execution time exceeds 5ms threshold.")
        return False
    else:
        print("PASSED: Execution time is within 5ms threshold.")
        return True

if __name__ == "__main__":
    profile_alpha_engine()
