import argparse
import json
from pathlib import Path
import sys

from .embeddings import HttpEmbeddings
from .local_index import RETRIEVAL_METHODS, build_index, query_index


def main(argv=None):
    parser = argparse.ArgumentParser(prog="deeprag", description="本地 TXT/Markdown 检索")
    commands = parser.add_subparsers(dest="command", required=True)
    index = commands.add_parser("index", help="从 UTF-8 语料目录建立 JSON 索引")
    index.add_argument("directory", type=Path)
    ask = commands.add_parser("ask", help="从索引检索原文依据")
    ask.add_argument("question")
    ask.add_argument("--top-k", type=int, default=5)
    ask.add_argument("--min-score", type=float, help="余弦默认 0.55；BM25 默认保留全部正分候选")
    for command in (index, ask):
        command.add_argument("--index", type=Path, required=True)
        command.add_argument("--retrieval", choices=RETRIEVAL_METHODS, default="cosine",
                             help="默认 cosine；bm25 可离线运行")
    args = parser.parse_args(argv)
    try:
        provider = HttpEmbeddings.from_env() if args.retrieval == "cosine" else None
        if args.command == "index":
            result = dict(chunks=build_index(args.directory, args.index, provider, retrieval=args.retrieval))
        else:
            result = query_index(args.index, args.question, provider, args.top_k, args.min_score,
                                 retrieval=args.retrieval)
    except (OSError, ValueError) as error:
        print(f"deeprag: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
