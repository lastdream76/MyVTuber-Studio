"""Optional source-tree entry point; the Windows installer is built by camera_setup."""

import sys
from pathlib import Path


def main():
    project_root = Path(__file__).resolve().parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    from main import main as run_application

    return run_application()


if __name__ == "__main__":
    raise SystemExit(main())
