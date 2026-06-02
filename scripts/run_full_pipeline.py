#!/usr/bin/env python3
"""Run the complete decision intelligence pipeline."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.pipeline.orchestrator import run_full_pipeline

if __name__ == "__main__":
    use_real = "--real" in sys.argv
    args = [a for a in sys.argv[1:] if a != "--real"]
    n = int(args[0]) if args else 5000
    run_full_pipeline(
        n_customers=n,
        generate=not use_real,
        use_real_data=use_real,
    )
