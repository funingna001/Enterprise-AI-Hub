import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from deeprag.embeddings import HttpEmbeddings, ModelTimeout, ProcessingError
from deeprag.local_index import build_index, query_index_with_trace

from .dataset import DATASET_PATH, load_dataset_bytes
from .runner import TargetError, run
from .scoring import score
from .business import score_business


class MeteredEmbeddings(HttpEmbeddings):
    def reset_usage(self):
        self.calls = 0
        self.tokens = 0

    def embed(self, texts):
        self.calls += 1
        self.last_tokens = None
        try:
            return super().embed(texts)
        finally:
            # 部分调用缺少用量时，合计仍为未知，不能沿用上一题的 token 数。
            if self.last_tokens is None or self.tokens is None:
                self.tokens = None
            else:
                self.tokens += self.last_tokens

    def usage(self):
        return {"calls": self.calls, "tokens": self.tokens}


def evaluate(dataset_path, output_dir, provider, top_k, min_score):
    if top_k < 1 or not 0 <= min_score <= 1:
        raise ValueError("top-k 须为正数，min-score 须在 0 到 1 之间")
    raw = dataset_path.read_bytes()
    dataset, fingerprint = load_dataset_bytes(raw)
    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_dir) as temp:
        work = Path(temp)
        corpus = work / "documents"
        corpus.mkdir()
        for name, content in dataset["documents"].items():
            (corpus / name).write_bytes(content.encode("utf-8"))
        index = work / "index.json"
        provider.reset_usage()
        try:
            chunks = build_index(corpus, index, provider)
        except ProcessingError:
            chunks = None
        configuration = dict(target="deeprag.local_index", retrieval="cosine", answer_model="extract-v1",
                             model=provider.model, dimension=provider.dimension, top_k=top_k,
                             min_score=min_score, indexed_chunks=chunks, index_usage=provider.usage())

        def ask(question):
            provider.reset_usage()
            if chunks is None:
                raise TargetError("index_error", usage=provider.usage())
            try:
                result = query_index_with_trace(index, question, provider, top_k, min_score)
            except ModelTimeout:
                raise TargetError("timeout", usage=provider.usage()) from None
            except ProcessingError:
                raise TargetError("embedding_error", usage=provider.usage()) from None
            return dict(result, usage=provider.usage())

        # 先备齐报告和本次读取的题集，再发布目录。编辑原题集不会影响历史复核。
        archive = work / "archive"
        archive.mkdir()
        (archive / "dataset.json").write_bytes(raw)
        report = run(dataset, fingerprint, configuration, ask, archive)
        destination = output_dir / report.stem
        archive.rename(destination)
        return destination / report.name


def main(argv=None):
    parser = argparse.ArgumentParser(prog="agenteval", description="运行检索评测，离线复核检索与 Agent 业务结果")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("run", help="调用检索目标并归档原始记录")
    command.add_argument("--dataset", type=Path, default=DATASET_PATH)
    command.add_argument("--output-dir", type=Path, default=Path("runs"))
    command.add_argument("--top-k", type=int, default=5)
    command.add_argument("--min-score", type=float, default=0.55)
    scoring = commands.add_parser("score", help="从题集快照和运行记录输出 JSON 评分")
    scoring.add_argument("--dataset", type=Path, required=True)
    scoring.add_argument("--run", type=Path, required=True)
    business = commands.add_parser("score-business", help="按共同只读或写入业务闭环分别复判")
    business.add_argument("--dataset", type=Path, required=True)
    business.add_argument("--run", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command in ("score", "score-business"):
            scorer = score_business if args.command == "score-business" else score
            print(json.dumps(scorer(args.dataset, args.run), ensure_ascii=False, allow_nan=False, indent=2))
            return 0
        report = evaluate(args.dataset, args.output_dir, MeteredEmbeddings.from_env(),
                          args.top_k, args.min_score)
        print(report)
        cases = json.loads(report.read_bytes())["cases"]
        return int(any(case["status"] == "error" for case in cases))
    except (ValueError, OSError) as error:
        print(f"agenteval: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
