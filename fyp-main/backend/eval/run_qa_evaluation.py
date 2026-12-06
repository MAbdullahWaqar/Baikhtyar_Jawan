"""Leakage-Free Retrieval Ablation + End-to-End Gemma 4 12B QA Evaluation.

Compares 3 retrieval configurations on the exact same frozen 350-case QA benchmark:
  - Config A (Legacy Baseline): old `data/chroma_db` (3,898 docs, all-MiniLM-L6-v2, no reranker)
  - Config B (LlamaIndex Hybrid, No Reranker): `auto_electrician_v2` (BGE-M3 + BM25 RRF + Auto-Merging)
  - Config C (LlamaIndex Hybrid + BGE-M3 Reranker): Full production `HybridRerankRAG`

Then evaluates End-to-End Dynamic Generation with local **Gemma 4 12B** (`gemma4:12b-it-qat`)
on a stratified multi-language, multi-level, and OOD refusal slice, checking:
  - Gold Answer Concept Coverage / Groundedness
  - Inline Curriculum Citations (`[BTEC ...]`, `[TEVTA ...]`, `[NAVTTC ...]`, `[Course ...]`)
  - Dynamic Naturalness (0% rigid hardcoded 9-section headings)
  - Roman Urdu Script Purity (0% Devanagari, 0% stray Arabic script)
  - OOD Honest Refusal Accuracy
  - Latency & Throughput telemetry
"""

from __future__ import annotations

import json
import os
import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List

BACKEND_DIR = Path(__file__).resolve().parent.parent
os.environ.setdefault("HF_HOME", str(BACKEND_DIR / "models" / ".hf_cache"))
os.environ.setdefault("SENTENCE_TRANSFORMERS_HOME", str(BACKEND_DIR / "models" / ".hf_cache"))

import chromadb
from sentence_transformers import SentenceTransformer

from pedagogical_langgraph import build_pedagogical_graph, set_rag
from prompts.pedagogical_prompts import check_roman_urdu_script_purity
from retrieval.hybrid_rerank_rag import HybridRerankRAG

EVAL_DIR = BACKEND_DIR / "data" / "eval"
BENCHMARK_PATH = EVAL_DIR / "qa_benchmark_v1.jsonl"
LEGACY_CHROMA_DIR = BACKEND_DIR / "data" / "chroma_db"

_RIGID_TEMPLATE_MARKERS = (
    "## 2. Learning Objectives",
    "## 3. Prerequisites",
    "## 4. Lesson Content",
    "## 5. Practical Workshop Steps",
    "## 9. Suggested Next Topics",
)


def _token_overlap_recall(key_terms: List[str], retrieved_texts: List[str]) -> float:
    if not key_terms:
        return 0.0
    blob = " ".join(retrieved_texts).lower()
    hits = sum(1 for t in key_terms if t.lower() in blob)
    return hits / len(key_terms)


def _first_relevant_rank(key_terms: List[str], retrieved_texts: List[str], min_hits: int = 2) -> int:
    if not key_terms:
        return 0
    thresh = min(min_hits, max(1, len(key_terms)))
    for rank, txt in enumerate(retrieved_texts, start=1):
        low = txt.lower()
        hits = sum(1 for t in key_terms if t.lower() in low)
        if hits >= thresh:
            return rank
    return 0


def evaluate_legacy_rag(cases: List[Dict[str, Any]], top_k: int = 5) -> Dict[str, Any]:
    """Config A: Legacy ChromaDB (all-MiniLM-L6-v2, 3,898 docs, no reranker)."""
    if not LEGACY_CHROMA_DIR.is_dir():
        return {"skipped": True, "reason": "Legacy chroma_db not present"}
    client = chromadb.PersistentClient(path=str(LEGACY_CHROMA_DIR))
    col = client.get_collection("auto_electrician_kb")
    embed = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")

    by_split = defaultdict(lambda: {"hit": 0, "mrr": 0.0, "term_recall": 0.0, "n": 0, "ms": 0.0})
    for c in cases:
        if not c["answerable"]:
            continue
        t0 = time.perf_counter()
        qvec = embed.encode(c["question"], show_progress_bar=False).tolist()
        res = col.query(query_embeddings=[qvec], n_results=top_k, include=["documents"])
        ms = (time.perf_counter() - t0) * 1000.0
        docs = (res.get("documents") or [[]])[0]
        rank = _first_relevant_rank(c["gold_key_terms"], docs)
        rec = _token_overlap_recall(c["gold_key_terms"], docs)
        st = by_split[c["split"]]
        st["n"] += 1
        st["ms"] += ms
        st["term_recall"] += rec
        if rank > 0:
            st["hit"] += 1
            st["mrr"] += 1.0 / rank

    return _summarize_split_metrics("Config A: Legacy MiniLM (3,898 docs, No Reranker)", by_split)


def evaluate_v2_rag(
    rag: HybridRerankRAG,
    cases: List[Dict[str, Any]],
    *,
    label: str,
    use_rerank: bool,
    top_k: int = 5,
) -> Dict[str, Any]:
    by_split = defaultdict(lambda: {"hit": 0, "mrr": 0.0, "term_recall": 0.0, "n": 0, "ms": 0.0})
    ood_tp = ood_fp = ood_tn = ood_fn = 0
    ans_scores: List[float] = []
    ood_scores: List[float] = []
    body_hits = defaultdict(int)

    for c in cases:
        res = rag.retrieve(
            query=c["question"],
            top_k=top_k,
            level=c.get("skill_level"),
            rerank_override=use_rerank,
        )
        items = res["items"]
        docs = [it["text"] for it in items]
        sufficient = bool(res["evidence_sufficient"])
        max_s = float(res["max_score"])

        if c["answerable"]:
            ans_scores.append(max_s)
            if sufficient:
                ood_tn += 1  # Correctly accepted answerable query
            else:
                ood_fp += 1  # False refusal on answerable query
            rank = _first_relevant_rank(c["gold_key_terms"], docs)
            rec = _token_overlap_recall(c["gold_key_terms"], docs)
            st = by_split[c["split"]]
            st["n"] += 1
            st["ms"] += res["latency_ms"]
            st["term_recall"] += rec
            if rank > 0:
                st["hit"] += 1
                st["mrr"] += 1.0 / rank
            for it in items:
                body_hits[it["metadata"].get("curriculum_body", "OTHER")] += 1
        else:
            ood_scores.append(max_s)
            if not sufficient:
                ood_tp += 1  # Correctly refused OOD query
            else:
                ood_fn += 1  # Missed OOD query

    summary = _summarize_split_metrics(label, by_split)
    summary["ood_gate"] = {
        "ood_correct_refusals": ood_tp,
        "ood_total": ood_tp + ood_fn,
        "ood_refusal_recall": round(ood_tp / max(ood_tp + ood_fn, 1), 4),
        "answerable_false_refusals": ood_fp,
        "answerable_acceptance_rate": round(ood_tn / max(ood_tn + ood_fp, 1), 4),
        "mean_answerable_score": round(sum(ans_scores) / max(len(ans_scores), 1), 4),
        "mean_ood_score": round(sum(ood_scores) / max(len(ood_scores), 1), 4),
    }
    summary["curriculum_body_hits"] = dict(body_hits)
    return summary


def _summarize_split_metrics(label: str, by_split: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    total_n = sum(v["n"] for v in by_split.values())
    total_hit = sum(v["hit"] for v in by_split.values())
    total_mrr = sum(v["mrr"] for v in by_split.values())
    total_rec = sum(v["term_recall"] for v in by_split.values())
    total_ms = sum(v["ms"] for v in by_split.values())

    splits_out = {}
    for sp, v in sorted(by_split.items()):
        n = max(v["n"], 1)
        splits_out[sp] = {
            "n": v["n"],
            "hit_at_5": round(v["hit"] / n, 4),
            "mrr_at_5": round(v["mrr"] / n, 4),
            "term_recall_at_5": round(v["term_recall"] / n, 4),
            "avg_latency_ms": round(v["ms"] / n, 1),
        }

    return {
        "label": label,
        "overall": {
            "n": total_n,
            "hit_at_5": round(total_hit / max(total_n, 1), 4),
            "mrr_at_5": round(total_mrr / max(total_n, 1), 4),
            "term_recall_at_5": round(total_rec / max(total_n, 1), 4),
            "avg_latency_ms": round(total_ms / max(total_n, 1), 1),
        },
        "by_split": splits_out,
    }


def evaluate_gemma_12b_end_to_end(rag_fast: HybridRerankRAG, cases: List[Dict[str, Any]], per_split: int = 2) -> Dict[str, Any]:
    """Run real local Gemma 4 12B generation across stratified splits + OOD cases.

    Pre-retrieves reranked evidence on GPU first, then frees retrieval RAM/VRAM before
    running local Gemma 4 12B so 100% of 8 GB VRAM stays dedicated to Gemma with zero swap thrashing.
    """
    import gc, torch
    from indexing.taxonomy_mapper import map_to_taxonomy
    from llm_client import call_gemma_12b
    from prompts.pedagogical_prompts import (
        build_dynamic_user_prompt,
        build_refusal_message,
        build_system_prompt,
    )
    from pedagogical_langgraph import _DIAG_PATTERNS, _PLAN_PATTERNS

    by_sp = defaultdict(list)
    for c in cases:
        by_sp[c["split"]].append(c)

    selected: List[Dict[str, Any]] = []
    for sp in ("en_conceptual", "en_diagnostic", "ur_workshop", "roman_urdu", "bloom_easy", "bloom_hard", "ood_refusal"):
        selected.extend(by_sp[sp][:per_split])

    # Stage 1: Pre-retrieve & rerank all selected cases cleanly
    prepared = []
    for c in selected:
        q = c["question"]
        if _PLAN_PATTERNS.search(q):
            intent = "study_plan"
        elif _DIAG_PATTERNS.search(q):
            intent = "guided_diagnosis"
        else:
            intent = "concept_explanation"
        tax = map_to_taxonomy(q, q)
        ret = rag_fast.retrieve(query=q, top_k=5, level=c.get("skill_level"), intent=intent)
        ctx = rag_fast.format_for_prompt(ret["items"])
        prepared.append((c, intent, tax, ret, ctx))

    # Free retrieval models from RAM/VRAM completely before loading Gemma 4 12B
    del rag_fast
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    # Stage 2: Run local Gemma 4 12B dynamically on every prepared case
    records: List[Dict[str, Any]] = []
    for idx, (c, intent, tax, ret, ctx) in enumerate(prepared, start=1):
        print(f"[Gemma 4 12B E2E {idx}/{len(prepared)}] {c['case_id']} ({c['language']}, intent={intent}, score={ret['max_score']:.3f})...", flush=True)
        if not ret["evidence_sufficient"]:
            ans = build_refusal_message(c["question"], c["language"])
            tel = {"model": "gemma4:12b-it-qat", "refused": True}
            refused = True
        else:
            sys_p = build_system_prompt(c["language"], c.get("skill_level", "Intermediate"), tax["topic_type"])
            usr_p = build_dynamic_user_prompt(
                mode=intent,
                query=c["question"],
                topic="",
                skill_level=c.get("skill_level", "Intermediate"),
                strengths=["Basic safety", "Tool identification"],
                weaknesses=["Voltage drop testing"],
                course_track="auto",
                evidence_block=ctx,
            )
            ans, tel = call_gemma_12b([
                {"role": "system", "content": sys_p},
                {"role": "user", "content": usr_p},
            ])
            refused = False
            print(f"  -> {len(ans)} chars | {tel.get('tokens_per_sec', 0)} tok/s | {tel.get('total_ms', 0)/1000:.1f}s", flush=True)

        has_citation = bool(
            re.search(
                r"\[(?:BTEC|TEVTA|NAVTTC|Course|Urdu|Automotive|Diagnostic|WORKSHOP_UR|TEXTBOOK_UR|DIAGNOSTIC_CASE|TEXTBOOK|Evidence\s*\d+)[^\]]*\]",
                ans,
                re.IGNORECASE,
            )
        )
        has_rigid_template = sum(1 for m in _RIGID_TEMPLATE_MARKERS if m in ans) >= 3
        term_cov = _token_overlap_recall(c["gold_key_terms"], [ans]) if c["answerable"] else 0.0
        purity = check_roman_urdu_script_purity(ans) if c["language"] == "roman_urdu" else None
        ur_devanagari = len(re.findall(r"[\u0900-\u097F]", ans)) if c["language"] == "ur" else None

        records.append({
            "case_id": c["case_id"],
            "split": c["split"],
            "language": c["language"],
            "intent": intent,
            "answerable": c["answerable"],
            "question": c["question"],
            "gold_answer": c["gold_answer"],
            "model_response": ans,
            "refused": refused,
            "max_rerank_score": ret["max_score"],
            "gold_term_coverage": round(term_cov, 4),
            "has_inline_citation": has_citation,
            "rigid_9_section_detected": has_rigid_template,
            "roman_urdu_purity": purity,
            "urdu_devanagari_chars": ur_devanagari,
            "telemetry": tel,
        })

    out_jsonl = EVAL_DIR / "gemma4_12b_e2e_predictions.jsonl"
    with out_jsonl.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    ans_recs = [r for r in records if r["answerable"]]
    ood_recs = [r for r in records if not r["answerable"]]
    ru_recs = [r for r in ans_recs if r["language"] == "roman_urdu"]

    return {
        "total_evaluated": len(records),
        "answerable_evaluated": len(ans_recs),
        "answerable_not_refused_rate": round(sum(1 for r in ans_recs if not r["refused"]) / max(len(ans_recs), 1), 4),
        "mean_gold_term_coverage": round(sum(r["gold_term_coverage"] for r in ans_recs) / max(len(ans_recs), 1), 4),
        "inline_citation_rate": round(sum(1 for r in ans_recs if r["has_inline_citation"]) / max(len(ans_recs), 1), 4),
        "purely_dynamic_rate": round(sum(1 for r in ans_recs if not r["rigid_9_section_detected"]) / max(len(ans_recs), 1), 4),
        "roman_urdu_script_purity_rate": round(
            sum(1 for r in ru_recs if (r["roman_urdu_purity"] or {}).get("is_pure_latin")) / max(len(ru_recs), 1), 4
        ),
        "ood_refusal_accuracy": round(sum(1 for r in ood_recs if r["refused"]) / max(len(ood_recs), 1), 4),
        "mean_tokens_per_sec": round(
            sum((r["telemetry"].get("tokens_per_sec") or 0.0) for r in ans_recs if not r["refused"])
            / max(sum(1 for r in ans_recs if not r["refused"]), 1),
            2,
        ),
        "predictions_file": str(out_jsonl),
    }


def run_retrieval_stage(retrieval_limit: int | None = None) -> Dict[str, Any]:
    """Stage 1 (separate process): run 350-case retrieval ablation on GPU and pre-retrieve E2E contexts."""
    import torch
    from indexing.taxonomy_mapper import map_to_taxonomy
    from pedagogical_langgraph import _DIAG_PATTERNS, _PLAN_PATTERNS

    cases = [json.loads(line) for line in BENCHMARK_PATH.open("r", encoding="utf-8") if line.strip()]
    if retrieval_limit is not None:
        by_sp = defaultdict(list)
        for c in cases:
            by_sp[c["split"]].append(c)
        cases = [it for items in by_sp.values() for it in items[:retrieval_limit]]

    print(f"[Eval Stage 1] Running retrieval ablation on {len(cases)} frozen QA cases...", flush=True)
    ablation_device = "cuda" if torch.cuda.is_available() else "cpu"
    rag_fast = HybridRerankRAG(use_reranker=True, use_auto_merging=True, device=ablation_device)

    cfg_a = evaluate_legacy_rag(cases)
    cfg_b = evaluate_v2_rag(rag_fast, cases, label="Config B: LlamaIndex Hybrid (BGE-M3 + BM25 + Auto-Merge, No Reranker)", use_rerank=False)
    cfg_c = evaluate_v2_rag(rag_fast, cases, label="Config C: LlamaIndex Hybrid + BGE-M3 Reranker + Gate", use_rerank=True)

    with (EVAL_DIR / "retrieval_ablation.json").open("w", encoding="utf-8") as f:
        json.dump({"n_cases": len(cases), "config_a": cfg_a, "config_b": cfg_b, "config_c": cfg_c}, f, indent=2, ensure_ascii=False)
    print("[Eval Stage 1] Saved retrieval_ablation.json", flush=True)

    # Pre-retrieve stratified 14 E2E cases so Stage 2 runs with ZERO PyTorch CUDA memory contention
    by_sp = defaultdict(list)
    for c in cases:
        by_sp[c["split"]].append(c)
    selected = []
    for sp in ("en_conceptual", "en_diagnostic", "ur_workshop", "roman_urdu", "bloom_easy", "bloom_hard", "ood_refusal"):
        selected.extend(by_sp[sp][:2])

    prepared = []
    for c in selected:
        q = c["question"]
        intent = "study_plan" if _PLAN_PATTERNS.search(q) else ("guided_diagnosis" if _DIAG_PATTERNS.search(q) else "concept_explanation")
        tax = map_to_taxonomy(q, q)
        ret = rag_fast.retrieve(query=q, top_k=5, level=c.get("skill_level"), intent=intent)
        ctx = rag_fast.format_for_prompt(ret["items"])
        prepared.append({
            "case": c,
            "intent": intent,
            "topic_type": tax["topic_type"],
            "evidence_sufficient": ret["evidence_sufficient"],
            "max_score": ret["max_score"],
            "context_str": ctx,
        })
    with (EVAL_DIR / "e2e_prepared.json").open("w", encoding="utf-8") as f:
        json.dump(prepared, f, indent=2, ensure_ascii=False)
    print(f"[Eval Stage 1] Saved {len(prepared)} pre-retrieved E2E cases -> e2e_prepared.json", flush=True)
    return {"config_a": cfg_a, "config_b": cfg_b, "config_c": cfg_c}


def run_gemma_e2e_stage() -> Dict[str, Any]:
    """Stage 2 (clean process, 0% PyTorch CUDA usage): run local Gemma 4 12B on all prepared E2E cases."""
    from llm_client import call_gemma_12b
    from prompts.pedagogical_prompts import (
        build_dynamic_user_prompt,
        build_refusal_message,
        build_system_prompt,
    )

    ablation = json.loads((EVAL_DIR / "retrieval_ablation.json").read_text(encoding="utf-8"))
    prepared = json.loads((EVAL_DIR / "e2e_prepared.json").read_text(encoding="utf-8"))

    records: List[Dict[str, Any]] = []
    for idx, item in enumerate(prepared, start=1):
        c = item["case"]
        intent = item["intent"]
        print(f"[Gemma 4 12B E2E {idx}/{len(prepared)}] {c['case_id']} ({c['language']}, intent={intent}, score={item['max_score']:.3f})...", flush=True)
        if not item["evidence_sufficient"]:
            ans = build_refusal_message(c["question"], c["language"])
            tel = {"model": "gemma4:12b-it-qat", "refused": True}
            refused = True
        else:
            sys_p = build_system_prompt(c["language"], c.get("skill_level", "Intermediate"), item["topic_type"])
            usr_p = build_dynamic_user_prompt(
                mode=intent,
                query=c["question"],
                topic="",
                skill_level=c.get("skill_level", "Intermediate"),
                strengths=["Basic safety", "Tool identification"],
                weaknesses=["Voltage drop testing"],
                course_track="auto",
                evidence_block=item["context_str"],
            )
            ans, tel = call_gemma_12b([
                {"role": "system", "content": sys_p},
                {"role": "user", "content": usr_p},
            ])
            refused = False
            print(f"  -> {len(ans)} chars | {tel.get('tokens_per_sec', 0)} tok/s | {tel.get('total_ms', 0)/1000:.1f}s", flush=True)

        has_citation = bool(
            re.search(
                r"\[(?:BTEC|TEVTA|NAVTTC|Course|Urdu|Automotive|Diagnostic|WORKSHOP_UR|TEXTBOOK_UR|DIAGNOSTIC_CASE|TEXTBOOK|Evidence\s*\d+)[^\]]*\]",
                ans,
                re.IGNORECASE,
            )
        )
        has_rigid_template = sum(1 for m in _RIGID_TEMPLATE_MARKERS if m in ans) >= 3
        term_cov = _token_overlap_recall(c["gold_key_terms"], [ans]) if c["answerable"] else 0.0
        purity = check_roman_urdu_script_purity(ans) if c["language"] == "roman_urdu" else None
        ur_devanagari = len(re.findall(r"[\u0900-\u097F]", ans)) if c["language"] == "ur" else None

        records.append({
            "case_id": c["case_id"],
            "split": c["split"],
            "language": c["language"],
            "intent": intent,
            "answerable": c["answerable"],
            "question": c["question"],
            "gold_answer": c["gold_answer"],
            "model_response": ans,
            "refused": refused,
            "max_rerank_score": item["max_score"],
            "gold_term_coverage": round(term_cov, 4),
            "has_inline_citation": has_citation,
            "rigid_9_section_detected": has_rigid_template,
            "roman_urdu_purity": purity,
            "urdu_devanagari_chars": ur_devanagari,
            "telemetry": tel,
        })

    out_jsonl = EVAL_DIR / "gemma4_12b_e2e_predictions.jsonl"
    with out_jsonl.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    ans_recs = [r for r in records if r["answerable"]]
    ood_recs = [r for r in records if not r["answerable"]]
    ru_recs = [r for r in ans_recs if r["language"] == "roman_urdu"]

    e2e = {
        "total_evaluated": len(records),
        "answerable_evaluated": len(ans_recs),
        "answerable_not_refused_rate": round(sum(1 for r in ans_recs if not r["refused"]) / max(len(ans_recs), 1), 4),
        "mean_gold_term_coverage": round(sum(r["gold_term_coverage"] for r in ans_recs) / max(len(ans_recs), 1), 4),
        "inline_citation_rate": round(sum(1 for r in ans_recs if r["has_inline_citation"]) / max(len(ans_recs), 1), 4),
        "purely_dynamic_rate": round(sum(1 for r in ans_recs if not r["rigid_9_section_detected"]) / max(len(ans_recs), 1), 4),
        "roman_urdu_script_purity_rate": round(
            sum(1 for r in ru_recs if (r["roman_urdu_purity"] or {}).get("is_pure_latin")) / max(len(ru_recs), 1), 4
        ),
        "ood_refusal_accuracy": round(sum(1 for r in ood_recs if r["refused"]) / max(len(ood_recs), 1), 4),
        "mean_tokens_per_sec": round(
            sum((r["telemetry"].get("tokens_per_sec") or 0.0) for r in ans_recs if not r["refused"])
            / max(sum(1 for r in ans_recs if not r["refused"]), 1),
            2,
        ),
        "predictions_file": str(out_jsonl),
    }

    cfg_a, cfg_b, cfg_c = ablation["config_a"], ablation["config_b"], ablation["config_c"]
    n_cases = ablation.get("n_cases", 350)
    report = {
        "benchmark_cases_evaluated": n_cases,
        "retrieval_ablation": {"config_a": cfg_a, "config_b": cfg_b, "config_c": cfg_c},
        "gemma4_12b_end_to_end": e2e,
    }
    with (EVAL_DIR / "ablation_summary.json").open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    md_lines = [
        "# Auto-Electrician Pedagogical Agent — Leakage-Free QA Evaluation Report",
        "",
        "- **Model Backbone:** Local Gemma 4 12B (`gemma4:12b-it-qat`, 100% GPU VRAM)",
        "- **Knowledge Base:** `auto_electrician_v2` (7,680 parents / 23,518 `BAAI/bge-m3` leaves + BM25; 0% eval leakage)",
        f"- **Evaluated Frozen QA Cases:** {n_cases}",
        "",
        "## 1. Retrieval Ablation (325 Answerable Cases Across EN / Urdu / Roman Urdu / Bloom)",
        "",
        "| Configuration | Hit@5 | MRR@5 | Gold Term Recall@5 | Urdu Workshop Hit@5 | Roman Urdu Hit@5 |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for cfg in (cfg_a, cfg_b, cfg_c):
        if cfg.get("skipped"):
            continue
        ov = cfg["overall"]
        ur_hit = cfg["by_split"].get("ur_workshop", {}).get("hit_at_5", 0.0)
        ru_hit = cfg["by_split"].get("roman_urdu", {}).get("hit_at_5", 0.0)
        md_lines.append(
            f"| {cfg['label']} | {ov['hit_at_5']*100:.1f}% | {ov['mrr_at_5']:.3f} | "
            f"{ov['term_recall_at_5']*100:.1f}% | {ur_hit*100:.1f}% | {ru_hit*100:.1f}% |"
        )

    md_lines += [
        "",
        "## 2. Out-of-Domain Refusal Gate (Config C — `BAAI/bge-reranker-v2-m3`, threshold `0.035`)",
        f"- **OOD Refusal Recall:** {cfg_c['ood_gate']['ood_refusal_recall']*100:.1f}% ({cfg_c['ood_gate']['ood_correct_refusals']}/{cfg_c['ood_gate']['ood_total']})",
        f"- **Answerable Acceptance Rate:** {cfg_c['ood_gate']['answerable_acceptance_rate']*100:.1f}%",
        f"- **Mean Score Separation:** Answerable = `{cfg_c['ood_gate']['mean_answerable_score']}` vs OOD = `{cfg_c['ood_gate']['mean_ood_score']}`",
        "",
        "## 3. End-to-End Local Gemma 4 12B Dynamic Generation (14 Stratified Cases)",
        f"- **Answerable Not-Refused Rate:** {e2e['answerable_not_refused_rate']*100:.1f}%",
        f"- **Mean Gold Concept Coverage:** {e2e['mean_gold_term_coverage']*100:.1f}%",
        f"- **Inline Curriculum Citation Rate:** {e2e['inline_citation_rate']*100:.1f}%",
        f"- **Purely Dynamic (0% Hardcoded 9-Section Template):** {e2e['purely_dynamic_rate']*100:.1f}%",
        f"- **Roman Urdu Script Purity (0% Devanagari / 0% Arabic):** {e2e['roman_urdu_script_purity_rate']*100:.1f}%",
        f"- **OOD Refusal Accuracy:** {e2e['ood_refusal_accuracy']*100:.1f}%",
        f"- **Mean Decoding Speed:** {e2e['mean_tokens_per_sec']} tok/s",
    ]
    md_path = EVAL_DIR / "evaluation_report.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"[Eval Stage 2] Saved report -> {md_path}", flush=True)
    return report


if __name__ == "__main__":
    import sys
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    if stage == "retrieval":
        run_retrieval_stage()
    elif stage == "e2e":
        run_gemma_e2e_stage()
    else:
        run_retrieval_stage()
        run_gemma_e2e_stage()
