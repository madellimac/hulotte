#!/usr/bin/env python3
"""Run Hulotte from a checkout without installing it: python3 hulotte.py <command>.

Once installed (pip install .), the same command line is `hulotte <command>`.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from hulotte.cli import *  # noqa: E402,F401,F403  the functions, for scripts and tests that load this file
from hulotte import __version__  # noqa: E402,F401
from hulotte.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
