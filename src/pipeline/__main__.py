"""Pipeline CLI dispatcher: python -m src.pipeline <subcommand>"""

import sys


def _usage() -> None:
    print("Usage: python -m src.pipeline {dedup|cluster}")
    print("  dedup    — 跨源去重")
    print("  cluster  — 话题聚类")
    sys.exit(1)


def main() -> None:
    if len(sys.argv) < 2:
        _usage()

    cmd = sys.argv.pop(1)
    if cmd == "dedup":
        from src.pipeline.dedup import main as dedup_main

        dedup_main()
    elif cmd == "cluster":
        from src.pipeline.clustering import main as cluster_main

        cluster_main()
    else:
        print(f"Unknown subcommand: {cmd}")
        _usage()


main()
