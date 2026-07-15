"""Application entry point.

Thin wrapper so the app can be run as ``python main.py`` /
``uv run python main.py`` from the project root. Actual composition-root
logic lives in ``src/sample_order_system/main.py``.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from sample_order_system.main import main

if __name__ == "__main__":
    main()
