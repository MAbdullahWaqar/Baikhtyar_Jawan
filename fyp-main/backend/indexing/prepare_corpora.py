"""Clean, filter, and structurally parse all Tier 1 (Curriculum PDFs) & Tier 2
(Textbooks, Tiered Course Lessons, & Leakage-Free Workshop Diagnostic/Urdu Cases)
into parent sections for LlamaIndex.

LEAKAGE-FREE TRAIN/TEST SPLIT POLICY (Choice 2):
- Loads `backend/data/eval/qa_benchmark_v1.jsonl` (350 frozen test cases) as a
  cryptographic blocklist (normalized question + normalized answer + parallel twins).
- 100% EXCLUDED from RAG:
    * 01_QA_English_Conceptual.json   (conceptual eval + flashcards; books already in 04)
    * 06_Reasoning_KTO_preference     (61.8% False completions — would poison RAG)
    * 07_Senior_Bloom_QA.json         (live Bloom quiz bank + eval split)
    * 08_Senior_Instruction_Tuning    (synthetic LLM outputs)
    * 09_Senior_Transcript_Chunks     (noisy ASR — exported ONLY as Uswa YouTube seed catalog)
    * fyp-main/content*/Course*QAs    (already in 07_Senior_Bloom_QA)
- LEAKAGE-FREE WORKSHOP LAYERS (strictly excluding every benchmark case & 01<->02 twins):
    * 02_QA_English_Diagnostic.json (`abdullah_extracted...` customer fault cases) -> DIAGNOSTIC_CASE
    * 03_QA_Urdu.json (Pakistani local-car workshop cases: Corolla AC, ABS/EPS)   -> WORKSHOP_UR
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Any, List, Set, Tuple

from pypdf import PdfReader

from indexing.taxonomy_mapper import map_to_taxonomy, normalize_language, normalize_skill_level

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent
FYP_ROOT = Path(os.getenv("FYP_ROOT", str(BACKEND_DIR.parents[3])))

CURRICULUM_DIR = FYP_ROOT / "Datasets" / "Curriculum"
SENIOR_DIR = FYP_ROOT / "Datasets" / "Content By Abdullah Senior"
CLEANED_DIR = FYP_ROOT / "Datasets" / "Cleaned_Dataset_FYP"
OUT_DIR = BACKEND_DIR / "data" / "processed_corpora"
BENCHMARK_PATH = BACKEND_DIR / "data" / "eval" / "qa_benchmark_v1.jsonl"

# Auto Electrician & EFI relevant units ONLY
BTEC_L2_ALLOWED_UNITS = {1, 2, 3, 5, 6, 7, 8, 10}
BTEC_L3_ALLOWED_UNITS = {1, 2, 9, 10}

_AUTO_ELEC_RE = re.compile(
    r"\b(battery|alternator|charging|starter|solenoid|ignition|spark\s+plug|coil|fuse|relay|"
    r"wiring|multimeter|voltage|current|resistance|ohm|ground|earth|headlight|lighting|"
    r"ecu|ecm|efi|injector|fuel\s+pump|sensor|crankshaft|camshaft|oxygen|o2|maf|map|tps|"
    r"dtc|obd|scanner|can\s+bus|abs|srs|airbag|blower|compressor|ac\b|cooling\s+fan|wiper|horn|"
    r"regulator|rectifier|diode|stator|rotor|misfire|crank|short\s+circuit|open\s+circuit|voltage\s+drop|"
    r"بیٹری|آلٹرنیٹر|چارجنگ|اسٹارٹر|اگنیشن|اسپارک|فیوز|ریلے|وائرنگ|ملٹی|سینسر|ای\s*سی\s*یو|اے\s*بی\s*ایس|اے\s*سی|کمپریسر|کرنٹ|وولٹیج)\b",
    re.IGNORECASE,
)

BTEC_BOILERPLATE_RE = [
    re.compile(r"Pearson BTEC.*?(?:Specification|Issue \d+)", re.I),
    re.compile(r"Edexcel.*?(?:Limited|Specification)", re.I),
    re.compile(r"Publications Code\s+[A-Z0-9]+", re.I),
    re.compile(r"©\s*Pearson Education Limited.*", re.I),
    re.compile(r"All the material in this publication is copyright.*", re.I),
    re.compile(r"^\s*\d+\s*$"),
]

WEB_BOILERPLATE_MARKERS = (
    "skip navigation",
    "cookie policy",
    "accept all cookies",
    "privacy policy",
    "terms of service",
    "all rights reserved",
    "publisher specifically disclaims",
    "library of congress cataloging",
    "subscribe to our newsletter",
    "long life mini bulls",
    "home products breaking lighting",
    "sign in / register",
)

URDU_FRONTMATTER_MARKERS = (
    "ناشر بالخصوص کسی بھی قسم کی ذمہ داری سے انکار",
    "دی گڈ ہارٹ-ولکاکس",
    "از جیمز ای ڈفی",
    "تمام حقوق محفوظ ہیں",
)

NAVTTC_DROP_PHRASES = (
    "graphic designing and video editing",
    "motivational lecture",
    "immigration laws of the most favored labor destination",
    "visa processing",
    "annexure-ii",
)


def _norm_blocklist_key(text: str) -> str:
    return re.sub(r"\W+", "", (text or "").lower())[:140]


def load_eval_blocklist() -> Tuple[Set[str], Set[str]]:
    """Load normalized question & answer hashes from the frozen 350-case QA benchmark."""
    q_keys: Set[str] = set()
    a_keys: Set[str] = set()
    if not BENCHMARK_PATH.is_file():
        return q_keys, a_keys
    with BENCHMARK_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            qk = _norm_blocklist_key(row.get("question", ""))
            ak = _norm_blocklist_key(row.get("gold_answer", ""))
            if len(qk) >= 12:
                q_keys.add(qk)
            if len(ak) >= 18:
                a_keys.add(ak)
    return q_keys, a_keys


def _clean_whitespace(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _clean_latex_artifacts(text: str) -> str:
    text = re.sub(r"\\?mathrm\s*CO\s*_\s*2", "CO2", text)
    text = re.sub(r"\\?mathrm\s*NO\s*_\s*x", "NOx", text)
    text = re.sub(r"\\?mathrm\s*([A-Za-z]+)", r"\1", text)
    text = re.sub(r"\s+([,.;:])", r"\1", text)
    return text


def _stable_id(prefix: str, key: str) -> str:
    h = hashlib.sha1(key.encode("utf-8")).hexdigest()[:10]
    safe = re.sub(r"[^a-zA-Z0-9_-]+", "-", prefix).strip("-")[:32]
    return f"{safe}-{h}"


def _make_parent_record(
    *,
    parent_id: str,
    title: str,
    text: str,
    curriculum_body: str,
    course_track: str,
    unit_or_module: str,
    page_number: str,
    skill_level: str,
    language: str,
    source_file: str,
) -> Dict[str, Any]:
    lang = normalize_language(language, text)
    lvl = normalize_skill_level(skill_level)
    tax = map_to_taxonomy(f"{title} {unit_or_module}", text)
    return {
        "parent_id": parent_id,
        "title": title[:200],
        "text": _clean_whitespace(text),
        "curriculum_body": curriculum_body,
        "course_track": course_track,
        "unit_or_module": unit_or_module[:180],
        "page_number": str(page_number),
        "skill_level": lvl,
        "language": lang,
        "source_file": source_file,
        **tax,
    }


def _strip_btec_boilerplate(raw: str) -> str:
    lines = []
    for line in (raw or "").splitlines():
        l = line.strip()
        if not l:
            continue
        if any(rx.search(l) for rx in BTEC_BOILERPLATE_RE):
            continue
        lines.append(l)
    return "\n".join(lines)


def _split_long_section(text: str, max_chars: int = 5500) -> List[str]:
    text = _clean_whitespace(text)
    if len(text) <= max_chars:
        return [text]
    paras = text.split("\n\n")
    parts: List[str] = []
    buf: List[str] = []
    buf_len = 0
    for p in paras:
        if buf and buf_len + len(p) > max_chars:
            parts.append("\n\n".join(buf))
            buf = [p]
            buf_len = len(p)
        else:
            buf.append(p)
            buf_len += len(p) + 2
    if buf:
        parts.append("\n\n".join(buf))
    return [x.strip() for x in parts if len(x.strip()) >= 80]


def parse_btec_pdf(
    pdf_path: Path,
    allowed_units: set[int],
    course_track: str,
    default_level: str,
    min_start_page: int,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    stats = {"pages_total": 0, "units_kept": 0, "units_dropped": 0, "sections": 0}
    if not pdf_path.is_file():
        return [], stats

    reader = PdfReader(str(pdf_path))
    stats["pages_total"] = len(reader.pages)

    unit_header_re = re.compile(r"(?:^|\n)Unit\s+(\d+)\s*:\s*([^\n]+)", re.IGNORECASE)
    spec_marker_re = re.compile(
        r"(Unit\s+code|QCF\s+Level|Credit\s+value|Guided\s+learning\s+hours|Unit\s+in\s+brief|Level\s*:\s*\d)",
        re.IGNORECASE,
    )

    units: List[Dict[str, Any]] = []
    current: Dict[str, Any] | None = None

    for page_idx, page in enumerate(reader.pages, start=1):
        if page_idx < min_start_page:
            continue
        cleaned = _strip_btec_boilerplate(page.extract_text() or "")
        if len(cleaned) < 40:
            continue

        # Take the LAST match followed by spec markers so a previous unit's running header never masks the new unit
        matched_unit = None
        for cand in unit_header_re.finditer(cleaned[:900]):
            after = cleaned[cand.end() : cand.end() + 500]
            if spec_marker_re.search(after):
                matched_unit = cand

        if matched_unit:
            u_num = int(matched_unit.group(1))
            u_title = re.sub(r"\s+\d+\s*$", "", matched_unit.group(2).strip())
            if current is not None:
                units.append(current)
            current = {
                "unit_num": u_num,
                "unit_title": f"Unit {u_num}: {u_title}",
                "pages": [page_idx],
                "texts": [cleaned],
            }
        elif current is not None:
            current["pages"].append(page_idx)
            current["texts"].append(cleaned)

    if current is not None:
        units.append(current)

    records: List[Dict[str, Any]] = []
    lo_re = re.compile(
        r"(?=(?:^|\n)(?:Learning\s+(?:outcomes?|aim\s+[A-Z])|Unit\s+content|Assessment\s+and\s+grading\s+criteria|Essential\s+guidance)\b)",
        re.IGNORECASE,
    )

    seen_units = set()
    for u in units:
        if u["unit_num"] not in allowed_units:
            stats["units_dropped"] += 1
            continue
        seen_units.add(u["unit_num"])
        p_start, p_end = u["pages"][0], u["pages"][-1]
        page_range = f"{p_start}-{p_end}" if p_start != p_end else str(p_start)
        full_text = "\n\n".join(u["texts"])

        sub_blocks = [b.strip() for b in lo_re.split(full_text) if len(b.strip()) >= 120]
        if not sub_blocks:
            sub_blocks = [full_text]

        for b_idx, block in enumerate(sub_blocks, start=1):
            first_line = block.splitlines()[0].strip()[:120]
            for p_idx, part in enumerate(_split_long_section(block, max_chars=4800), start=1):
                pid = _stable_id(f"{course_track}-u{u['unit_num']}", f"{b_idx}-{p_idx}-{part[:80]}")
                records.append(
                    _make_parent_record(
                        parent_id=pid,
                        title=f"{u['unit_title']} — {first_line}",
                        text=part,
                        curriculum_body="BTEC",
                        course_track=course_track,
                        unit_or_module=u["unit_title"],
                        page_number=page_range,
                        skill_level=default_level,
                        language="en",
                        source_file=pdf_path.name,
                    )
                )

    stats["units_kept"] = len(seen_units)
    stats["sections"] = len(records)
    return records, stats


def parse_tevta_pages(
    pages: List[Tuple[int, str]],
    course_track: str,
    default_level: str,
    source_file: str,
) -> List[Dict[str, Any]]:
    section_re = re.compile(
        r"^(?:TRAINING OBJECTIVES|SKILL PROFICIENCY|KNOWLEDGE PROFICIENCY|SCHEME OF STUDIES|DETAIL OF COURSE|COURSE CONTENT|PRACTICAL|THEORY|LIST OF TOOLS|MODULE\s*\d+|UNIT\s*\d+|\d+\.\s+[A-Z][A-Za-z &/,-]{4,})",
        re.IGNORECASE,
    )

    records: List[Dict[str, Any]] = []
    cur_title = f"TEVTA {course_track.upper()} Overview"
    cur_pages: List[int] = []
    cur_lines: List[str] = []

    def flush():
        nonlocal cur_lines, cur_pages
        body = _clean_whitespace("\n".join(cur_lines))
        if len(body) >= 120:
            p_rng = f"{cur_pages[0]}-{cur_pages[-1]}" if len(set(cur_pages)) > 1 else str(cur_pages[0])
            for idx, part in enumerate(_split_long_section(body, max_chars=4200), start=1):
                pid = _stable_id(f"{course_track}-p{cur_pages[0]}", f"{cur_title}-{idx}-{part[:60]}")
                records.append(
                    _make_parent_record(
                        parent_id=pid,
                        title=cur_title,
                        text=part,
                        curriculum_body="TEVTA",
                        course_track=course_track,
                        unit_or_module=cur_title,
                        page_number=p_rng,
                        skill_level=default_level,
                        language="en",
                        source_file=source_file,
                    )
                )
        cur_lines = []
        cur_pages = []

    for page_num, raw_text in pages:
        cleaned = _clean_whitespace(raw_text)
        if len(cleaned) < 40:
            continue
        lines = []
        for ln in cleaned.splitlines():
            s = ln.strip()
            if re.search(r"Developed by Curriculum Section.*TEVTA", s, re.I):
                continue
            if re.search(r"96-H,\s*GULBERG-II,\s*LAHORE", s, re.I):
                continue
            lines.append(s)

        for s in lines:
            if section_re.match(s) and len(cur_lines) >= 6:
                flush()
                cur_title = s[:120]
            if not cur_pages or cur_pages[-1] != page_num:
                cur_pages.append(page_num)
            cur_lines.append(s)

        if len(set(cur_pages)) >= 3 and len("\n".join(cur_lines)) >= 1400:
            flush()

    flush()
    return records


def parse_navttc_pdf(pdf_path: Path, course_track: str, default_level: str) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    stats = {"pages_total": 0, "dropped_filler_lines": 0, "sections": 0}
    if not pdf_path.is_file():
        return [], stats

    reader = PdfReader(str(pdf_path))
    stats["pages_total"] = len(reader.pages)

    week_re = re.compile(r"\b(Week\s+\d+)\b", re.IGNORECASE)
    records: List[Dict[str, Any]] = []
    cur_week = "Course Overview & Learning Outcomes"
    cur_pages: List[int] = []
    cur_blocks: List[str] = []

    def flush():
        nonlocal cur_pages, cur_blocks
        body = _clean_whitespace("\n\n".join(cur_blocks))
        if len(body) >= 120:
            p_rng = f"{cur_pages[0]}-{cur_pages[-1]}" if len(set(cur_pages)) > 1 else str(cur_pages[0])
            for idx, part in enumerate(_split_long_section(body, max_chars=4200), start=1):
                pid = _stable_id(f"{course_track}-{cur_week}", f"{p_rng}-{idx}-{part[:60]}")
                records.append(
                    _make_parent_record(
                        parent_id=pid,
                        title=f"NAVTTC {course_track.upper()} — {cur_week}",
                        text=part,
                        curriculum_body="NAVTTC",
                        course_track=course_track,
                        unit_or_module=cur_week,
                        page_number=p_rng,
                        skill_level=default_level,
                        language="en",
                        source_file=pdf_path.name,
                    )
                )
        cur_pages = []
        cur_blocks = []

    for page_idx, page in enumerate(reader.pages, start=1):
        raw = page.extract_text() or ""
        kept_lines = []
        for ln in raw.splitlines():
            s = ln.strip()
            low = s.lower()
            if not s:
                continue
            if any(phrase in low for phrase in NAVTTC_DROP_PHRASES):
                stats["dropped_filler_lines"] += 1
                continue
            kept_lines.append(s)

        page_text = "\n".join(kept_lines)
        if len(page_text) < 50:
            continue

        low_page = page_text.lower()
        if ("motivational lecture" in low_page and "engine" not in low_page and "electrical" not in low_page and "battery" not in low_page and "sensor" not in low_page):
            stats["dropped_filler_lines"] += 1
            continue
        if ("gulf countries" in low_page or "visa processing" in low_page) and "automotive" not in low_page:
            stats["dropped_filler_lines"] += 1
            continue

        m = week_re.search(page_text[:400])
        if m:
            wk = m.group(1).title()
            if wk != cur_week and cur_blocks:
                flush()
            cur_week = wk

        cur_pages.append(page_idx)
        cur_blocks.append(page_text)

        if len(cur_pages) >= 3 and len("\n\n".join(cur_blocks)) >= 1800:
            flush()

    flush()
    stats["sections"] = len(records)
    return records, stats


def parse_unstructured_english(path: Path) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    stats = {"input": 0, "dropped_boilerplate": 0, "dropped_short": 0, "sections": 0}
    if not path.is_file():
        return [], stats

    rows = json.load(path.open("r", encoding="utf-8"))
    stats["input"] = len(rows)

    grouped: Dict[Tuple[str, str], List[Tuple[int, str]]] = {}
    for idx, r in enumerate(rows):
        txt = _clean_latex_artifacts(_clean_whitespace(r.get("chunk_data") or ""))
        if len(txt) < 80:
            stats["dropped_short"] += 1
            continue
        low = txt.lower()
        if any(m in low for m in WEB_BOILERPLATE_MARKERS):
            stats["dropped_boilerplate"] += 1
            continue
        txt = re.sub(r"^[,;:\-\.\s]+", "", txt).strip()
        if len(txt) < 80:
            stats["dropped_short"] += 1
            continue

        src = str(r.get("source") or "textbook_en")
        topic = str(r.get("chunk_topic") or "Automotive Electrical").strip()
        try:
            sub_id = int(r.get("subgroup_id", idx))
        except (ValueError, TypeError):
            sub_id = idx
        grouped.setdefault((src, topic), []).append((sub_id, txt))

    records: List[Dict[str, Any]] = []
    for (src, topic), chunks in grouped.items():
        chunks.sort(key=lambda x: x[0])
        merged_text = "\n\n".join(t for _, t in chunks)
        parts = _split_long_section(merged_text, max_chars=4500)
        for p_idx, part in enumerate(parts, start=1):
            pid = _stable_id(f"txt-en-{topic[:18]}", f"{src}-{p_idx}-{part[:80]}")
            records.append(
                _make_parent_record(
                    parent_id=pid,
                    title=f"{topic} (Technical Reference)",
                    text=part,
                    curriculum_body="TEXTBOOK",
                    course_track="general",
                    unit_or_module=topic,
                    page_number=f"sec-{p_idx}",
                    skill_level="All",
                    language="en",
                    source_file=src,
                )
            )

    stats["sections"] = len(records)
    return records, stats


def _is_broken_urdu_asr(text: str) -> bool:
    tokens = text.split()
    if len(tokens) < 12:
        return True
    broken_single = sum(1 for t in tokens if t in {"گ", "ک", "س", "ت", "ن", "م", "ہ", "ل"})
    return (broken_single / len(tokens)) > 0.08


def parse_unstructured_urdu(path: Path) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    stats = {
        "input": 0,
        "dropped_non_urdu": 0,
        "dropped_frontmatter": 0,
        "dropped_asr_noise": 0,
        "sections": 0,
    }
    if not path.is_file():
        return [], stats

    rows = json.load(path.open("r", encoding="utf-8"))
    stats["input"] = len(rows)

    grouped: Dict[Tuple[str, str], List[Tuple[int, str]]] = {}
    for idx, r in enumerate(rows):
        txt = _clean_whitespace(r.get("chunk_data") or "")
        if len(txt) < 80:
            continue
        if normalize_language(r.get("chunk_language"), txt) != "ur":
            stats["dropped_non_urdu"] += 1
            continue
        if any(m in txt for m in URDU_FRONTMATTER_MARKERS):
            stats["dropped_frontmatter"] += 1
            continue
        src = str(r.get("source") or "textbook_ur")
        if "youtube_1" in src and _is_broken_urdu_asr(txt):
            stats["dropped_asr_noise"] += 1
            continue
        topic = str(r.get("chunk_topic") or "Automotive Electrical").strip()
        try:
            sub_id = int(r.get("subgroup_id", idx))
        except (ValueError, TypeError):
            sub_id = idx
        grouped.setdefault((src, topic), []).append((sub_id, txt))

    records: List[Dict[str, Any]] = []
    for (src, topic), chunks in grouped.items():
        chunks.sort(key=lambda x: x[0])
        merged = "\n\n".join(t for _, t in chunks)
        parts = _split_long_section(merged, max_chars=3800)
        for p_idx, part in enumerate(parts, start=1):
            pid = _stable_id(f"txt-ur-{topic[:18]}", f"{src}-{p_idx}-{part[:80]}")
            records.append(
                _make_parent_record(
                    parent_id=pid,
                    title=f"{topic} (Urdu Technical Material)",
                    text=part,
                    curriculum_body="TEXTBOOK_UR",
                    course_track="general",
                    unit_or_module=topic,
                    page_number=f"sec-{p_idx}",
                    skill_level="All",
                    language="ur",
                    source_file=src,
                )
            )

    stats["sections"] = len(records)
    return records, stats


def parse_repo_course_lessons() -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """Ingest unique TEVTA syllabus lessons from fyp-main/content1..3 (deduplicated across
    Easy/Intermediate/Advanced tiers by keeping the richest tier per subtopic so the vector
    index isn't bloated 3x with repetitive rewrites of the exact same subtopic).
    Strictly skips all Course*QAs.json files!
    """
    # Order richest first: Intermediate -> Advanced -> Easy fallback
    specs = [
        ("content1/IntermediateContentCourse1.json", "tevta_3m", "Intermediate"),
        ("content1/AdvancedContentCourse1.json", "tevta_3m", "Advanced"),
        ("content1/EasyContentCourse1.json", "tevta_3m", "Beginner"),
        ("content2/IntermediateContentCourse2.json", "tevta_6m", "Intermediate"),
        ("content2/AdvancedContentCourse2.json", "tevta_6m", "Advanced"),
        ("content2/EasyContentCourse2.json", "tevta_6m", "Beginner"),
        ("content3/Course3-1/IntermediateContentCourse3-1.json", "tevta_1yr", "Intermediate"),
        ("content3/Course3-1/AdvancedContentCourse3-1.json", "tevta_1yr", "Advanced"),
        ("content3/Course3-1/EasyContentCourse3-1.json", "tevta_1yr", "Beginner"),
        ("content3/Course3-2/IntermediateContentCourse3-2.json", "tevta_1yr", "Intermediate"),
        ("content3/Course3-2/AdvancedContentCourse3-2.json", "tevta_1yr", "Advanced"),
        ("content3/Course3-2/EasyContentCourse3-2.json", "tevta_1yr", "Beginner"),
    ]
    records: List[Dict[str, Any]] = []
    seen_subtopic_keys: Set[Tuple[str, str]] = set()
    stats = {"files": 0, "unique_subtopics_kept": 0, "skipped_tier_duplicates": 0, "sections": 0}

    for rel, track, level in specs:
        p = REPO_ROOT / rel
        if not p.is_file():
            continue
        stats["files"] += 1
        data = json.load(p.open("r", encoding="utf-8"))
        for subtopic, body in data.items():
            if not isinstance(body, str):
                continue
            txt = _clean_whitespace(body)
            if len(txt) < 120:
                continue
            clean_sub = subtopic.strip()
            sub_key = (track, re.sub(r"\s+", " ", clean_sub.lower()))
            if sub_key in seen_subtopic_keys:
                stats["skipped_tier_duplicates"] += 1
                continue
            seen_subtopic_keys.add(sub_key)
            stats["unique_subtopics_kept"] += 1
            h = hashlib.sha1(txt.encode("utf-8")).hexdigest()[:8]
            for p_idx, part in enumerate(_split_long_section(txt, max_chars=4500), start=1):
                pid = _stable_id(f"lesson-{track}", f"{clean_sub}-{p_idx}-{h}")
                records.append(
                    _make_parent_record(
                        parent_id=pid,
                        title=f"{clean_sub} ({track.upper()} Lesson)",
                        text=part,
                        curriculum_body="COURSE_LESSON",
                        course_track=track,
                        unit_or_module=clean_sub,
                        page_number=f"{p.stem}-{p_idx}",
                        skill_level="All",
                        language="en",
                        source_file=rel,
                    )
                )

    stats["sections"] = len(records)
    return records, stats


def parse_leakage_free_diagnostic_cases(
    path: Path,
    eval_q_keys: Set[str],
    eval_a_keys: Set[str],
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """Index non-overlapping customer-complaint diagnostic cases from 02_QA_English_Diagnostic.json.
    Uses ONLY `abdullah_extracted_english_qa_small_letters_non_empty.json` (0 overlap with 01!),
    cryptographically excludes every benchmark question/answer, filters to Auto Electrician/EFI,
    and groups 6 cases per parent section by curriculum taxonomy subtopic.
    """
    stats = {
        "input_total": 0,
        "skipped_parallel_01_source": 0,
        "blocked_eval_leakage": 0,
        "dropped_non_electrical": 0,
        "cases_kept": 0,
        "sections": 0,
    }
    if not path.is_file():
        return [], stats

    rows = json.load(path.open("r", encoding="utf-8"))
    stats["input_total"] = len(rows)

    by_subtopic: Dict[str, List[str]] = defaultdict(list)
    for r in rows:
        if "abdullah_extracted" not in str(r.get("source", "")):
            stats["skipped_parallel_01_source"] += 1
            continue
        q = _clean_whitespace(r.get("question") or "")
        a = _clean_whitespace(r.get("answer") or "")
        if len(q) < 25 or len(a) < 50:
            continue
        if _norm_blocklist_key(q) in eval_q_keys or _norm_blocklist_key(a) in eval_a_keys:
            stats["blocked_eval_leakage"] += 1
            continue
        if not _AUTO_ELEC_RE.search(q + " " + a):
            stats["dropped_non_electrical"] += 1
            continue

        tax = map_to_taxonomy(q, a)
        by_subtopic[tax["taxonomy_subtopic"]].append(f"Workshop Fault Scenario: {q}\nDiagnostic Guidance: {a}")
        stats["cases_kept"] += 1

    records: List[Dict[str, Any]] = []
    group_size = 5
    for subtopic, items in sorted(by_subtopic.items()):
        for idx in range(0, len(items), group_size):
            batch = items[idx : idx + group_size]
            body = "\n\n".join(batch)
            b_num = (idx // group_size) + 1
            pid = _stable_id(f"diag-{subtopic[:16]}", f"{b_num}-{body[:80]}")
            records.append(
                _make_parent_record(
                    parent_id=pid,
                    title=f"Workshop Fault Diagnostics: {subtopic} (Case Set {b_num})",
                    text=body,
                    curriculum_body="DIAGNOSTIC_CASE",
                    course_track="general",
                    unit_or_module=subtopic,
                    page_number=f"case-{b_num}",
                    skill_level="Intermediate",
                    language="en",
                    source_file="02_QA_English_Diagnostic.json (non-test train split)",
                )
            )

    stats["sections"] = len(records)
    return records, stats


def parse_leakage_free_urdu_workshop_cases(
    path: Path,
    eval_q_keys: Set[str],
    eval_a_keys: Set[str],
    max_cases: int = 3500,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """Index non-overlapping Pakistani local-vehicle Urdu workshop cases from 03_QA_Urdu.json.
    Cryptographically excludes every benchmark question/answer and groups 6 cases per parent section.
    """
    stats = {
        "input_total": 0,
        "blocked_eval_leakage": 0,
        "dropped_short_or_offtopic": 0,
        "cases_kept": 0,
        "sections": 0,
    }
    if not path.is_file():
        return [], stats

    rows = json.load(path.open("r", encoding="utf-8"))
    stats["input_total"] = len(rows)

    by_subtopic: Dict[str, List[str]] = defaultdict(list)
    for r in rows:
        if stats["cases_kept"] >= max_cases:
            break
        q = _clean_whitespace(r.get("question") or "")
        a = _clean_whitespace(r.get("answer") or "")
        if len(q) < 20 or len(a) < 55:
            stats["dropped_short_or_offtopic"] += 1
            continue
        if _norm_blocklist_key(q) in eval_q_keys or _norm_blocklist_key(a) in eval_a_keys:
            stats["blocked_eval_leakage"] += 1
            continue
        if normalize_language("ur", q + " " + a) != "ur":
            stats["dropped_short_or_offtopic"] += 1
            continue
        if not _AUTO_ELEC_RE.search(q + " " + a):
            stats["dropped_short_or_offtopic"] += 1
            continue

        tax = map_to_taxonomy(q, a)
        by_subtopic[tax["taxonomy_subtopic"]].append(f"ورکشاپ سوال: {q}\nعملی تشخیص و حل: {a}")
        stats["cases_kept"] += 1

    records: List[Dict[str, Any]] = []
    group_size = 6
    for subtopic, items in sorted(by_subtopic.items()):
        for idx in range(0, len(items), group_size):
            batch = items[idx : idx + group_size]
            body = "\n\n".join(batch)
            b_num = (idx // group_size) + 1
            pid = _stable_id(f"wk-ur-{subtopic[:14]}", f"{b_num}-{body[:80]}")
            records.append(
                _make_parent_record(
                    parent_id=pid,
                    title=f"Pakistani Urdu Workshop Cases: {subtopic} (Set {b_num})",
                    text=body,
                    curriculum_body="WORKSHOP_UR",
                    course_track="general",
                    unit_or_module=subtopic,
                    page_number=f"ur-case-{b_num}",
                    skill_level="Intermediate",
                    language="ur",
                    source_file="03_QA_Urdu.json (non-test train split)",
                )
            )

    stats["sections"] = len(records)
    return records, stats


def export_uswa_youtube_seed_catalog() -> Dict[str, Any]:
    """Export clean topic -> vetted YouTube URLs from 09_Senior_Transcript_Chunks.json
    for Uswa's Resource Recommendation Agent (NOT indexed into RAG).
    """
    src = CLEANED_DIR / "09_Senior_Transcript_Chunks.json"
    if not src.is_file():
        return {"topics": 0, "unique_urls": 0}
    rows = json.load(src.open("r", encoding="utf-8"))
    catalog: Dict[str, List[str]] = defaultdict(list)
    seen_pairs = set()
    all_urls = set()
    for r in rows:
        topic = (r.get("chunk_topic") or "").strip()
        url = (r.get("url") or "").strip()
        if not topic or not url.startswith("http"):
            continue
        if (topic, url) in seen_pairs:
            continue
        seen_pairs.add((topic, url))
        all_urls.add(url)
        catalog[topic].append(url)

    out_path = OUT_DIR / "uswa_youtube_seed_catalog.json"
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(dict(sorted(catalog.items())), f, indent=2, ensure_ascii=False)
    return {"topics": len(catalog), "unique_urls": len(all_urls), "file": str(out_path)}


def build_all_corpora() -> Dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    eval_q_keys, eval_a_keys = load_eval_blocklist()
    print(f"[Corpora] Loaded cryptographic eval blocklist: {len(eval_q_keys)} questions, {len(eval_a_keys)} answers.", flush=True)

    all_parents: List[Dict[str, Any]] = []
    manifest: Dict[str, Any] = {
        "policy": "Leakage-Free Train/Test Split (Choice 2)",
        "eval_blocklist_counts": {"questions": len(eval_q_keys), "answers": len(eval_a_keys)},
        "held_out_100_percent_from_rag": [
            "01_QA_English_Conceptual.json",
            "06_Reasoning_KTO_preference.jsonl",
            "07_Senior_Bloom_QA.json",
            "08_Senior_Instruction_Tuning.json",
            "09_Senior_Transcript_Chunks.json (exported as Uswa seed catalog only)",
            "fyp-main/content*/Course*QAs.json",
            "backend/data/eval/qa_benchmark_v1.jsonl (ALL 350 test cases cryptographically blocked)",
        ],
        "sources": {},
    }

    # 1. BTEC Level 2 (filtered units 1,2,3,5,6,7,8,10)
    btec_l2_recs, btec_l2_st = parse_btec_pdf(
        CURRICULUM_DIR / "BF033605-BTEC-L1-and-L2-Vehicle-Technology-Issue-3.pdf",
        allowed_units=BTEC_L2_ALLOWED_UNITS,
        course_track="btec_l2",
        default_level="Intermediate",
        min_start_page=33,
    )
    all_parents.extend(btec_l2_recs)
    manifest["sources"]["btec_l2"] = btec_l2_st

    # 2. BTEC International Level 3 (filtered units 1,2,9,10)
    btec_l3_recs, btec_l3_st = parse_btec_pdf(
        CURRICULUM_DIR / "btec-int-l3-vehicle-technology-motorsports-spec.pdf",
        allowed_units=BTEC_L3_ALLOWED_UNITS,
        course_track="btec_l3",
        default_level="Advanced",
        min_start_page=10,
    )
    all_parents.extend(btec_l3_recs)
    manifest["sources"]["btec_l3"] = btec_l3_st

    # 3. TEVTA 3M & 6M
    for fname, track, lvl in [
        ("course1.pdf", "tevta_3m", "Beginner"),
        ("course2.pdf", "tevta_6m", "Intermediate"),
    ]:
        pth = SENIOR_DIR / fname
        if pth.is_file():
            rdr = PdfReader(str(pth))
            pages = [(i + 1, p.extract_text() or "") for i, p in enumerate(rdr.pages)]
            recs = parse_tevta_pages(pages, track, lvl, fname)
            all_parents.extend(recs)
            manifest["sources"][track] = {"pages": len(pages), "sections": len(recs)}

    # 4. TEVTA 1-Year (local RapidOCR output)
    ocr_json = OUT_DIR / "tevta_1yr_ocr.json"
    if not ocr_json.is_file():
        raise FileNotFoundError(f"Missing {ocr_json}. Run `python -m indexing.ocr_tevta_1yr` first.")
    ocr_data = json.load(ocr_json.open("r", encoding="utf-8"))
    pages = [(int(p["page"]), p.get("text") or "") for p in ocr_data.get("pages", [])]
    recs = parse_tevta_pages(pages, "tevta_1yr", "Advanced", "course3.pdf (OCR)")
    all_parents.extend(recs)
    manifest["sources"]["tevta_1yr_ocr"] = {
        "pages": len(pages),
        "non_empty_pages": ocr_data.get("non_empty_pages", 0),
        "sections": len(recs),
    }

    # 5. NAVTTC 3M & 6M
    for fname, track, lvl in [
        ("TLM2024_HitechAutomotiveJuniorTechnician-3months.pdf", "navttc_3m", "Beginner"),
        ("HitechAutomotiveTechnician-6months.pdf", "navttc_6m", "Intermediate"),
    ]:
        recs, st = parse_navttc_pdf(CURRICULUM_DIR / fname, track, lvl)
        all_parents.extend(recs)
        manifest["sources"][track] = st

    # 6. Cleaned English Textbooks (04_Unstructured_English.json)
    en_recs, en_st = parse_unstructured_english(CLEANED_DIR / "04_Unstructured_English.json")
    all_parents.extend(en_recs)
    manifest["sources"]["textbooks_english_04"] = en_st

    # 7. Cleaned Urdu Technical Material (05_Unstructured_Urdu.json)
    ur_recs, ur_st = parse_unstructured_urdu(CLEANED_DIR / "05_Unstructured_Urdu.json")
    all_parents.extend(ur_recs)
    manifest["sources"]["textbooks_urdu_05"] = ur_st

    # 8. Deduplicated TEVTA Syllabus Lessons (fyp-main/content1..3)
    lesson_recs, lesson_st = parse_repo_course_lessons()
    all_parents.extend(lesson_recs)
    manifest["sources"]["course_lessons_content1_3"] = lesson_st

    # 9. Leakage-Free English Workshop Diagnostic Cases (02_QA_English_Diagnostic.json train split)
    diag_recs, diag_st = parse_leakage_free_diagnostic_cases(
        CLEANED_DIR / "02_QA_English_Diagnostic.json", eval_q_keys, eval_a_keys
    )
    all_parents.extend(diag_recs)
    manifest["sources"]["diagnostic_cases_02_train"] = diag_st

    # 10. Leakage-Free Pakistani Urdu Workshop Cases (03_QA_Urdu.json train split)
    wk_ur_recs, wk_ur_st = parse_leakage_free_urdu_workshop_cases(
        CLEANED_DIR / "03_QA_Urdu.json", eval_q_keys, eval_a_keys
    )
    all_parents.extend(wk_ur_recs)
    manifest["sources"]["workshop_cases_03_urdu_train"] = wk_ur_st

    # 11. Export Uswa YouTube seed catalog from 09 (NOT indexed into RAG)
    manifest["uswa_resource_seed_catalog"] = export_uswa_youtube_seed_catalog()

    # Final cryptographic leakage audit over ALL generated parent texts
    leaked_count = 0
    for r in all_parents:
        norm_body = _norm_blocklist_key(r["text"])
        for qk in eval_q_keys:
            if len(qk) >= 30 and qk in norm_body:
                leaked_count += 1
                break
    manifest["leakage_audit"] = {"eval_questions_leaked_into_parents": leaked_count}

    manifest["total_parent_sections"] = len(all_parents)
    manifest["by_curriculum_body"] = dict(Counter(r["curriculum_body"] for r in all_parents))
    manifest["by_language"] = dict(Counter(r["language"] for r in all_parents))
    manifest["by_skill_level"] = dict(Counter(r["skill_level"] for r in all_parents))
    manifest["by_taxonomy_pillar"] = dict(Counter(r["taxonomy_pillar"] for r in all_parents))

    out_jsonl = OUT_DIR / "parent_sections.jsonl"
    with out_jsonl.open("w", encoding="utf-8") as f:
        for r in all_parents:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    manifest_path = OUT_DIR / "corpus_manifest.json"
    with manifest_path.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print(f"[Corpora] Built {len(all_parents)} clean parent sections -> {out_jsonl}", flush=True)
    print(f"[Corpora] By body: {manifest['by_curriculum_body']}", flush=True)
    print(f"[Corpora] By language: {manifest['by_language']}", flush=True)
    print(f"[Corpora] Leakage audit: {manifest['leakage_audit']}", flush=True)
    return manifest


if __name__ == "__main__":
    build_all_corpora()
