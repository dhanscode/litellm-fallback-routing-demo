#!/usr/bin/env python3
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env.example"
COMPOSE = [
    "docker",
    "compose",
    "--env-file",
    "config/pinned-images.env",
    "--env-file",
    ".env.example",
]


def load_environment():
    environment = os.environ.copy()
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator:
            raise ValueError(f"Invalid .env.example line: {line}")
        environment[key.strip()] = value.strip()
    return environment


def run(command, environment, check=True):
    return subprocess.run(
        command,
        cwd=ROOT,
        env=environment,
        check=check,
    )


def main():
    status = 0
    environment = load_environment()
    try:
        run(COMPOSE + ["up", "-d", "--build", "--wait"], environment)
        run([sys.executable, "scripts/demo.py"], environment)
    except subprocess.CalledProcessError as error:
        status = error.returncode or 1
    except OSError as error:
        print(error, file=sys.stderr)
        status = 1
    finally:
        try:
            down = run(
                COMPOSE + ["down", "-v", "--remove-orphans"],
                environment,
                check=False,
            )
            if status == 0 and down.returncode != 0:
                status = down.returncode
        except OSError as error:
            print(error, file=sys.stderr)
            if status == 0:
                status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
