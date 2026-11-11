"""Startskript (auch Einstiegspunkt für den .exe-Build)."""
import sys

from remmy.app import main

if __name__ == "__main__":
    sys.exit(main())
