import argparse
import json

from .demo import demo
from .domain import Fault


def main():
    parser = argparse.ArgumentParser(prog="duet", description="One-to-one research lab")
    parser.add_argument("command", choices=["demo"])
    parser.parse_args()
    try:
        result = demo()
        print(json.dumps(result, allow_nan=False, indent=2))
        return 0
    except Fault as error:
        print(json.dumps({"error": error.code, "detail": str(error)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
