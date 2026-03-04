"""Pipeline CLI dispatcher: python -m src.pipeline <subcommand>"""

import sys


def _usage() -> None:
    print("Usage: python -m src.pipeline {dedup|cluster|score|summarize|classify|browse}")
    print("  dedup      — 跨源去重")
    print("  cluster    — 话题聚类")
    print("  score      — 多源共识评分")
    print("  summarize  — 中文摘要生成")
    print("  classify   — 热/温自动分类")
    print("  browse     — 候选话题列表浏览")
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
    elif cmd == "score":
        from src.pipeline.scoring import main as score_main

        score_main()
    elif cmd == "summarize":
        from src.pipeline.summarizer import main as summarize_main

        summarize_main()
    elif cmd == "classify":
        from src.pipeline.classifier import main as classify_main

        classify_main()
    elif cmd == "browse":
        from src.pipeline.browser import main as browse_main

        browse_main()
    else:
        print(f"Unknown subcommand: {cmd}")
        _usage()


if __name__ == "__main__":
    main()
