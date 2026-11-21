"""Explicit CLI: preflight, train, evaluate-final. Never automatically trains."""
from pathlib import Path
import sys

AI = Path(__file__).resolve().parents[2]
if str(AI) not in sys.path:
    sys.path.insert(0, str(AI))
from training.recommendation_scorer_v1.safe_workflow import main

if __name__ == "__main__":
    main()
