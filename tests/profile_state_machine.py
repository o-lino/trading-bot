import timeit
import sys
import os

# Add src to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

from state_machine import StateMachine, StateMachineConfig, Phase

def run_profiling():
    config = StateMachineConfig(
        INITIAL_DEPOSIT=100000.0,
        TAX_RATE=0.20,
        BUFFER_POOL_THRESHOLD=50000.0,
        INCOME_NET_TARGET=20000.0,
        MAX_EQUITY_CAP=5000000.0,
        HYSTERESIS_AMOUNT=1000.0
    )
    sm = StateMachine(config)

    # Test parameters to cover various branches
    # 1. Phase 0
    params_phase0 = (100000.0, 0.0, 0.0, 100.0, 50.0, 0.0, 0.0)
    
    # 2. Phase 1 (Initial deposit withdrawn, below buffer)
    params_phase1 = (110000.0, 100000.0, 0.0, 100.0, 50.0, 5000.0, 6000.0)
    
    # 3. Phase 2 (Above buffer, below net target)
    params_phase2 = (200000.0, 100000.0, 0.0, 100.0, 50.0, 10000.0, 13000.0)
    
    # 4. Phase 3 (Above net target)
    params_phase3 = (250000.0, 100000.0, 0.0, 100.0, 50.0, 30000.0, 40000.0)

    test_cases = [params_phase0, params_phase1, params_phase2, params_phase3]
    
    def target_function():
        for params in test_cases:
            sm.determine_state(*params)

    iterations = 10000
    total_time = timeit.timeit(target_function, number=iterations)
    
    # Average time per determination (since we run 4 test cases per iteration)
    avg_time_ms = (total_time / (iterations * len(test_cases))) * 1000
    
    print(f"Total iterations: {iterations}")
    print(f"Test cases per iteration: {len(test_cases)}")
    print(f"Total determinations: {iterations * len(test_cases)}")
    print(f"Total time: {total_time:.4f} seconds")
    print(f"Average execution time: {avg_time_ms:.6f} ms")
    
    if avg_time_ms < 1.0:
        print("PERFORMANCE CHECK: PASSED (< 1ms)")
    else:
        print("PERFORMANCE CHECK: FAILED (> 1ms)")

if __name__ == "__main__":
    run_profiling()
