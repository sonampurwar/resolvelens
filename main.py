"""CLI entry point:  python main.py [--provider mock|openai|gemini|ollama] [--email-mode template|llm]"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

from resolvelens.config import Settings
from resolvelens.llm import get_llm
from resolvelens.loaders import discover_files
from resolvelens.logger import setup_logging
from resolvelens.workflow import process_batch
from resolvelens.writers import write_outputs

logger = logging.getLogger("main")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="ResolveLens - AI complaint & case processing")
    p.add_argument("--provider", choices=["mock", "openai", "gemini", "ollama"], help="override LLM_PROVIDER")
    p.add_argument("--email-mode", choices=["template", "llm"], help="override EMAIL_MODE")
    p.add_argument("--input", type=Path, help="input folder (default: ./data)")
    p.add_argument("--output", type=Path, help="output folder (default: ./output)")
    p.add_argument("--workers", type=int, help="documents processed in parallel")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    settings = Settings()
    if args.provider:
        settings.provider = args.provider
    if args.email_mode:
        settings.email_mode = args.email_mode
    if args.input:
        settings.input_dir = args.input
    if args.output:
        settings.output_dir = args.output
    if args.workers:
        settings.max_workers = args.workers

    setup_logging(settings.log_dir)
    try:
        files, skipped = discover_files(settings.input_dir)
    except FileNotFoundError as exc:
        logger.error(exc)
        return 1
    for s in skipped:
        logger.warning("Skipping unsupported file: %s", s.name)
    if not files:
        logger.error("No supported documents (.txt/.pdf/.docx) in %s", settings.input_dir)
        return 1
    try:
        llm = get_llm(settings)
    except Exception as exc:
        logger.error("Could not initialise provider '%s': %s", settings.provider, exc)
        return 1

    logger.info("Processing %d document(s) | provider=%s | email_mode=%s | workers=%d",
                len(files), settings.provider, settings.email_mode, settings.max_workers)
    t0 = time.perf_counter()
    results = process_batch(files, llm, settings)
    report = write_outputs(results, settings.output_dir)
    ok = sum(r.status == "Success" for r in results)
    logger.info("Done in %.1fs: %d succeeded, %d failed", time.perf_counter() - t0, ok, len(results) - ok)
    logger.info("Report: %s", report)
    return 0 if ok == len(results) else 2


if __name__ == "__main__":
    sys.exit(main())
