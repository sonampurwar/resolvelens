"""Workflow orchestration.

Per document:
    load text -> [1] ONE extraction call (full document)
                    |-- customer email : template (default, no LLM) or LLM (EMAIL_MODE=llm)
                    `-- [2] management summary : small LLM call from extracted data only
Across documents: a thread pool processes files in a batch.
"""
from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable, List, TypeVar

from .config import Settings
from .llm import BaseLLM
from .loaders import load_document
from .schemas import ProcessingResult
from .templating import render_customer_email

logger = logging.getLogger(__name__)
T = TypeVar("T")


def with_retry(fn: Callable[[], T], retries: int, label: str) -> T:
    """Retry transient LLM/API failures with exponential backoff."""
    for attempt in range(1, retries + 1):
        try:
            return fn()
        except Exception as exc:
            if attempt == retries:
                raise
            wait = 2 ** attempt
            logger.warning("%s failed (attempt %d/%d): %s - retrying in %ds",
                           label, attempt, retries, exc, wait)
            time.sleep(wait)
    raise RuntimeError("unreachable")


def process_document(path: Path, llm: BaseLLM, settings: Settings) -> ProcessingResult:
    start = time.perf_counter()
    name = path.name
    try:
        text = load_document(path)

        # Step 1 - the only call that sends the full document
        data = with_retry(lambda: llm.extract(text), settings.max_retries, f"extract[{name}]")
        logger.info("%s -> category=%s status=%s complaint=%s",
                    name, data.complaint_category, data.case_status, data.is_complaint)

        email, email_mode, f_email = None, None, None
        with ThreadPoolExecutor(max_workers=2, thread_name_prefix="task") as pool:
            # Step 2 - management summary, from extracted data only
            f_summary = pool.submit(with_retry, lambda: llm.write_summary(data),
                                    settings.max_retries, f"summary[{name}]")
            # Step 3 - customer email (complaints only)
            if data.is_complaint == "Yes":
                email_mode = settings.email_mode
                if email_mode == "llm":
                    f_email = pool.submit(with_retry, lambda: llm.write_email(data),
                                          settings.max_retries, f"email[{name}]")
                else:
                    email = render_customer_email(data, settings)  # instant, no LLM
            else:
                logger.info("%s is not a complaint - skipping customer email", name)
            summary = f_summary.result()
            if f_email:
                email = f_email.result()

        return ProcessingResult(file_name=name, status="Success", data=data, email=email,
                                email_mode=email_mode if email else None, summary=summary,
                                duration_sec=round(time.perf_counter() - start, 2))
    except Exception as exc:  # one bad file must not stop the batch
        logger.error("FAILED %s: %s", name, exc)
        return ProcessingResult(file_name=name, status="Failed", error=str(exc),
                                duration_sec=round(time.perf_counter() - start, 2))


def process_batch(files: List[Path], llm: BaseLLM, settings: Settings) -> List[ProcessingResult]:
    results: List[ProcessingResult] = []
    with ThreadPoolExecutor(max_workers=settings.max_workers, thread_name_prefix="doc") as pool:
        futures = {pool.submit(process_document, f, llm, settings): f for f in files}
        for fut in as_completed(futures):
            results.append(fut.result())
    return sorted(results, key=lambda r: r.file_name)
