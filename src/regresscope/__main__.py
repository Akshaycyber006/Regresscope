"""Allow Regresscope to run with python -m regresscope."""

import sys

from regresscope.cli import main

if __name__ == "__main__":
    sys.exit(main())
