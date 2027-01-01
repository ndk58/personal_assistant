"""Compatibility entry point for the shared dashboard builder."""
import sys
from pathlib import Path

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[4] / 'dashboard'))
    from build import main
    main()
