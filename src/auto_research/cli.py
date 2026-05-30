from __future__ import annotations

import argparse
import os
from datetime import date

from .analyzer import analyze_candidates
from .config import load_config
from .fetcher import candidate_from_url, hydrate_candidates
from .feishu import send_feishu_webhook
from .io import load_candidates
from .paper_pipeline import analyze_arxiv_paper
from .report import write_weekly_report


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if args.command == "run":
        run(args)
    elif args.command == "paper":
        run_paper(args)
    else:
        parser.print_help()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="auto-research",
        description="Generate weekly ad bidding and ROAS research intelligence reports.",
    )
    subparsers = parser.add_subparsers(dest="command")

    run_parser = subparsers.add_parser("run", help="Run the MVP pipeline")
    run_parser.add_argument("--input", help="Candidate file: jsonl/json/csv")
    run_parser.add_argument("--url", action="append", default=[], help="Article URL. Can be repeated.")
    run_parser.add_argument("--urls-file", help="Text file with one URL per line")
    run_parser.add_argument("--config", default="config/research_config.json", help="Research config JSON")
    run_parser.add_argument("--output-dir", default="reports", help="Report output directory")
    run_parser.add_argument("--top-n", type=int, default=50, help="Candidate list size")
    run_parser.add_argument("--focus-n", type=int, default=20, help="Deep-read item count")
    run_parser.add_argument("--fetch-missing", action="store_true", help="Fetch URL text when content is empty")
    run_parser.add_argument(
        "--feishu-webhook",
        default=os.getenv("FEISHU_WEBHOOK_URL", ""),
        help="Optional Feishu bot webhook URL",
    )

    paper_parser = subparsers.add_parser("paper", help="Analyze one or more arXiv papers")
    paper_parser.add_argument("--arxiv", action="append", default=[], help="arXiv URL or id. Can be repeated.")
    paper_parser.add_argument("--arxiv-file", help="Text file with one arXiv URL/id per line")
    paper_parser.add_argument("--output-dir", default="paper_reports", help="Paper report output directory")
    paper_parser.add_argument("--model", default=os.getenv("OPENAI_MODEL", "gpt-4.1"), help="OpenAI model name")
    paper_parser.add_argument("--max-tex-chars", type=int, default=180_000, help="Max TeX chars sent to LLM")
    paper_parser.add_argument("--max-pages", type=int, default=8, help="Max PDF page images sent to LLM")
    paper_parser.add_argument("--skip-llm", action="store_true", help="Only download/extract/render paper assets")
    return parser


def run(args: argparse.Namespace) -> None:
    config = load_config(args.config)
    candidates = collect_candidates(args)
    candidates = hydrate_candidates(candidates, fetch_missing=args.fetch_missing)
    analyses = analyze_candidates(candidates, config=config)
    report_path = write_weekly_report(
        analyses,
        output_dir=args.output_dir,
        report_date=date.today(),
        top_n=args.top_n,
        focus_n=args.focus_n,
    )

    print(f"Loaded candidates: {len(candidates)}")
    print(f"Generated report: {report_path}")
    if analyses:
        print(f"Top item: {analyses[0].candidate.title} ({analyses[0].score:.2f})")

    if args.feishu_webhook:
        send_feishu_webhook(args.feishu_webhook, report_path)
        print("Sent Feishu webhook notification.")


def collect_candidates(args: argparse.Namespace):
    candidates = []
    if args.input:
        candidates.extend(load_candidates(args.input))

    urls = list(args.url or [])
    if args.urls_file:
        urls.extend(load_urls_file(args.urls_file))

    for url in urls:
        print(f"Fetching URL: {url}")
        candidates.append(candidate_from_url(url))

    if not candidates:
        raise SystemExit("No input found. Use --input, --url, or --urls-file.")

    return candidates


def load_urls_file(path: str) -> list[str]:
    urls: list[str] = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            urls.append(line)
    return urls


def run_paper(args: argparse.Namespace) -> None:
    arxiv_items = list(args.arxiv or [])
    if args.arxiv_file:
        arxiv_items.extend(load_urls_file(args.arxiv_file))
    if not arxiv_items:
        raise SystemExit("No arXiv input found. Use --arxiv or --arxiv-file.")

    for item in arxiv_items:
        print(f"Preparing arXiv paper: {item}")
        bundle, deep_report, demo = analyze_arxiv_paper(
            item,
            output_dir=args.output_dir,
            model=args.model,
            max_tex_chars=args.max_tex_chars,
            max_pages=args.max_pages,
            skip_llm=args.skip_llm,
        )
        print(f"Paper assets: {bundle.work_dir}")
        print(f"Source files: {len(bundle.tex_files)}")
        print(f"Page images: {len(bundle.page_images)}")
        if deep_report:
            print(f"Deep read report: {deep_report}")
        if demo:
            print(f"Demo report: {demo}")


if __name__ == "__main__":
    main()
