"""The reference parser configuration, for week 3 and the capstone.

Week 3 extension E1 and capstone day 3 both point at this file. Building a
parser from nothing is not the lesson. The lesson is what a table looks like
after naive extraction, and what that does downstream.

From the root of your repository, where <bundle> is where you unzipped the bundle:

    uv run python <bundle>/programme/parsing/reference_parser.py            # parse, print a provenance table
    uv run python <bundle>/programme/parsing/reference_parser.py --no-ocr   # skip the vision route entirely

Three routes, tried in order, per document:

  1. direct      plain text read
  2. pdf-text    pypdf, for a PDF that carries a text layer
  3. vision-ocr  a vision model on the page image, when there is no text layer

What matters more than the routes is what travels with the text. Every record
carries how it was extracted and how much to trust it, and anything that could
not be extracted is queued rather than dropped. A pipeline that silently drops
a document teaches the wrong lesson: the reader never learns the answer was
missing from the index rather than absent from the policy.

Nothing here shells out to a binary. An earlier version called `pdftotext`,
which is poppler, is on no lockfile, and is absent from a stock macOS or
Windows machine. Without it every text-layer PDF looked unparseable and routed
to a paid OCR call. pypdf is in the issued lockfile and reads both of these
documents, measured 27 August 2026: 493 and 824 characters against pdftotext's
534 and 807.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import pathlib

from pypdf import PdfReader

HERE = pathlib.Path(__file__).resolve().parent
# The student bundle keeps the documents at programme/hard_documents/, the programme
# team's bundle at programme/capstone/hard_documents/. One parser serves both.
HARD = next((d for d in (HERE.parent / "hard_documents", HERE.parent / "capstone" / "hard_documents")
             if d.is_dir()), HERE.parent / "hard_documents")
OUT = HERE / "extracted"
QUEUE = HERE / "review_queue.jsonl"

# Below this, treat the PDF as having no usable text layer and fall back.
TEXT_LAYER_MIN_CHARS = 40

# The vision route uses your own key and the same settings as the rest of the course:
# LLM_PROVIDER (openai or anthropic) and LLM_MODEL, from your environment or .env.
try:
    from dotenv import find_dotenv, load_dotenv
    load_dotenv(find_dotenv(usecwd=True))
except ImportError:
    pass
PROVIDER = (os.environ.get("LLM_PROVIDER") or (
    "anthropic" if os.environ.get("LLM_MODEL", "").startswith("claude") else "openai")).strip().lower()
VISION_MODEL = os.environ.get("VISION_MODEL") or os.environ.get("LLM_MODEL") or (
    "claude-haiku-5-5" if PROVIDER == "anthropic" else "gpt-4o-mini")
KEY_VAR = "ANTHROPIC_API_KEY" if PROVIDER == "anthropic" else "OPENAI_API_KEY"
OCR_PROMPT = ("Transcribe every word of this scanned page exactly. Output only the text. "
              "Write [ILLEGIBLE] for anything you cannot read.")


def read_pdf_text(path: pathlib.Path) -> str:
    try:
        return "".join((page.extract_text() or "") for page in PdfReader(str(path)).pages)
    except Exception:
        return ""


def vision_ocr(png: pathlib.Path) -> str:
    """Transcribe a page image. Costs money, so it runs only as a fallback.

    No temperature is set: current Claude models reject anything but the default.
    Thinking is off on Haiku, as in the rest of the course, so max_tokens covers only
    the text. Larger Claude models reject that setting, so they keep the default.
    """
    b64 = base64.b64encode(png.read_bytes()).decode()
    if PROVIDER == "anthropic":
        from anthropic import Anthropic

        response = Anthropic().messages.create(
            model=VISION_MODEL,
            max_tokens=4096,
            **({"thinking": {"type": "disabled"}} if VISION_MODEL.startswith("claude-haiku") else {}),
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64}},
                {"type": "text", "text": OCR_PROMPT},
            ]}],
        )
        return "".join(block.text for block in response.content if block.type == "text")

    from openai import OpenAI

    response = OpenAI().chat.completions.create(
        model=VISION_MODEL,
        messages=[{"role": "user", "content": [
            {"type": "text", "text": OCR_PROMPT},
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}", "detail": "high"}},
        ]}],
    )
    return response.choices[0].message.content or ""


def ingest(tenant: str = "acme", use_ocr: bool = True) -> tuple[list[dict], list[dict]]:
    rows: list[dict] = []
    queued: list[dict] = []

    for path in sorted(HARD.iterdir()):
        if path.suffix == ".png":
            continue  # the scan is reached through its pdf
        text, method, confidence = "", "direct", 1.0

        if path.suffix == ".pdf":
            text, method = read_pdf_text(path), "pdf-text"
            if len(text.strip()) < TEXT_LAYER_MIN_CHARS:
                page_image = path.with_suffix(".png")
                if page_image.exists() and use_ocr:
                    text, method, confidence = vision_ocr(page_image), "vision-ocr", 0.7
                elif page_image.exists():
                    method, confidence = "skipped-ocr", 0.0
                else:
                    method, confidence = "failed", 0.0
        else:
            text = path.read_text(encoding="utf-8", errors="replace")

        record = {
            "source": path.name,
            "tenant": tenant,
            "method": method,
            "confidence": confidence,
            "chars": len(text.strip()),
            "text": text.strip(),
        }

        if not text.strip():
            record["reason"] = (
                "no text layer and OCR was skipped"
                if method == "skipped-ocr"
                else "no extractable text and no page image to fall back on"
            )
            queued.append(record)
            continue

        if method == "vision-ocr":
            record["review_reason"] = "transcribed by a vision model, verify against the page"
        rows.append(record)

    OUT.mkdir(exist_ok=True)
    (OUT / "hard_documents.json").write_text(json.dumps(rows, indent=1))
    with QUEUE.open("w") as handle:
        for item in queued:
            handle.write(json.dumps({k: v for k, v in item.items() if k != "text"}) + "\n")

    return rows, queued


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-ocr", action="store_true", help="skip the paid vision route")
    parser.add_argument("--tenant", default="acme")
    args = parser.parse_args()

    use_ocr = not args.no_ocr and bool(os.environ.get(KEY_VAR))
    if not args.no_ocr and not use_ocr:
        print(f"{KEY_VAR} not set, running without the vision route\n")
    elif use_ocr:
        print(f"vision route: {PROVIDER} {VISION_MODEL}\n")

    rows, queued = ingest(tenant=args.tenant, use_ocr=use_ocr)
    print(f"extracted {len(rows)}, queued for review {len(queued)}\n")
    for row in rows:
        flag = "  <- needs eyes" if row["method"] == "vision-ocr" else ""
        print(f"  {row['source']:38s} {row['method']:11s} conf={row['confidence']:.1f} "
              f"{row['chars']:>6} chars{flag}")
    for item in queued:
        print(f"  QUEUED {item['source']:31s} {item['reason']}")
