
## Path Resolution in Test Scripts (2026-04-14)
- **Problem**: Using `os.getcwd()` to build `sys.path` makes scripts fragile and dependent on the current working directory.
- **Solution**: Use `os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src'))` to ensure the `src` directory is found relative to the script's location, allowing it to be run from anywhere.
# Audit Learning: AlphaEngine Pyramiding
- Pyramiding logic must be "one-shot" per trigger level to avoid runaway volume.
- Trailing stop implementation needs to be aware of the "Highest High" (HWM) rather than just `current_price` to avoid premature stop-outs on minor pullbacks.
- Global risk limits (e.g., 5% Phase 3 cap) must be enforced at the Engine level, not just assumed by the order sizing logic.
