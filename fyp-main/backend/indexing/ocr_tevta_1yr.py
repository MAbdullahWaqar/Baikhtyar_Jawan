"""Local OCR for the scanned TEVTA 1-Year Auto Electrician syllabus (`course3.pdf`).

Renders each page at 300 DPI with PyMuPDF (`fitz`) and runs RapidOCR (PaddleOCR ONNX)
locally. Saves structured page-by-page JSON and a human-reviewable plain-text dump
under `backend/data/processed_corpora/`.
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import List, Dict, Any

import pymupdf
from rapidocr_onnxruntime import RapidOCR

BACKEND_DIR = Path(__file__).resolve().parent.parent
FYP_ROOT = Path(os.getenv("FYP_ROOT", str(BACKEND_DIR.parents[3])))
COURSE3_PDF = FYP_ROOT / "Datasets" / "Content By Abdullah Senior" / "course3.pdf"
OUT_DIR = BACKEND_DIR / "data" / "processed_corpora"


def _clean_ocr_lines(lines: List[str]) -> str:
    cleaned: List[str] = []
    for line in lines:
        s = re.sub(r"\s+", " ", (line or "").strip())
        if not s:
            continue
        # Remove isolated single stray punctuation artifacts
        if len(s) == 1 and not s.isalnum():
            continue
        cleaned.append(s)
    return "\n".join(cleaned)


def run_ocr(pdf_path: Path = COURSE3_PDF, dpi: int = 250) -> Dict[str, Any]:
    if not pdf_path.is_file():
        raise FileNotFoundError(f"Scanned TEVTA 1-Year PDF not found: {pdf_path}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ocr = RapidOCR()
    doc = pymupdf.open(str(pdf_path))
    pages_out: List[Dict[str, Any]] = []
    t0 = time.perf_counter()

    print(f"[OCR] Starting local RapidOCR on {pdf_path.name} ({len(doc)} pages @ {dpi} DPI)...", flush=True)
    for idx, page in enumerate(doc, start=1):
        # First try native text in case a hybrid page exists
        native_text = (page.get_text("text") or "").strip()
        if len(native_text) >= 120:
            text = _clean_ocr_lines(native_text.splitlines())
            method = "native_text"
            avg_conf = 1.0
        else:
            pix = page.get_pixmap(dpi=dpi)
            img_bytes = pix.tobytes("png")
            result, _ = ocr(img_bytes)
            if result:
                # Sort reading order: top-to-bottom (bucketed by row), left-to-right
                items = []
                confs = []
                for box, txt, conf in result:
                    y_top = min(pt[1] for pt in box)
                    x_left = min(pt[0] for pt in box)
                    items.append((round(y_top / 18), x_left, txt))
                    confs.append(float(conf))
                items.sort(key=lambda x: (x[0], x[1]))
                # Join tokens on same visual row with spaces
                rows: Dict[int, List[str]] = {}
                for row_bucket, _, txt in items:
                    rows.setdefault(row_bucket, []).append(txt.strip())
                lines = [" ".join(rows[k]) for k in sorted(rows.keys())]
                text = _clean_ocr_lines(lines)
                avg_conf = round(sum(confs) / max(len(confs), 1), 4)
            else:
                text = ""
                avg_conf = 0.0
            method = "rapidocr"

        pages_out.append({
            "page": idx,
            "method": method,
            "avg_confidence": avg_conf,
            "char_count": len(text),
            "text": text,
        })
        if idx % 5 == 0 or idx == len(doc):
            print(f"  [OCR] Page {idx}/{len(doc)} ({len(text)} chars, conf={avg_conf:.2f})", flush=True)

    doc.close()
    elapsed = round(time.perf_counter() - t0, 2)

    payload = {
        "source_file": pdf_path.name,
        "curriculum_body": "TEVTA",
        "course_track": "tevta_1yr",
        "total_pages": len(pages_out),
        "non_empty_pages": sum(1 for p in pages_out if p["char_count"] >= 30),
        "total_chars": sum(p["char_count"] for p in pages_out),
        "elapsed_seconds": elapsed,
        "pages": pages_out,
    }

    json_path = OUT_DIR / "tevta_1yr_ocr.json"
    with json_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    review_path = OUT_DIR / "tevta_1yr_ocr_review.txt"
    with review_path.open("w", encoding="utf-8") as f:
        f.write(f"# TEVTA 1-Year Auto Electrician OCR Review ({pdf_path.name})\n")
        f.write(f"# Pages: {payload['non_empty_pages']}/{payload['total_pages']} | Total chars: {payload['total_chars']}\n\n")
        for p in pages_out:
            f.write(f"================ PAGE {p['page']} (conf={p['avg_confidence']}) ================\n")
            f.write(p["text"] + "\n\n")

    print(f"[OCR] Done in {elapsed}s -> {json_path} ({payload['total_chars']} chars)", flush=True)
    return payload


if __name__ == "__main__":
    run_ocr()
