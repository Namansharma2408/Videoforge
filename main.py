#!/usr/bin/env python
"""VideoForge commands, run with plain Python.

    source .venv/bin/activate
    python main.py --help                         # list every command
    python main.py render specs/x.json --quality preview
    python main.py analytics sync

See COMMANDS.md for the full list.
"""
from videoforge.cli import app

if __name__ == "__main__":
    app(prog_name="python main.py")
