"""Start Perjury: python run.py, then open http://localhost:8000

Works offline. Node is only needed if web/dist is missing or --build is given.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

WEB = Path(__file__).parent / "web"


def build_interface() -> None:
    npm = shutil.which("npm")
    if npm is None:
        sys.exit("web/dist is missing and npm is not installed. Install Node 20+ and try again.")
    if not (WEB / "node_modules").exists():
        subprocess.run([npm, "ci"], cwd=WEB, check=True)
    subprocess.run([npm, "run", "build"], cwd=WEB, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Perjury.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--build", action="store_true", help="rebuild the interface first")
    args = parser.parse_args()
    if args.build or not (WEB / "dist" / "index.html").exists():
        build_interface()

    import uvicorn

    print(f"Perjury is running at http://localhost:{args.port}")
    uvicorn.run("api.server:app", host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
