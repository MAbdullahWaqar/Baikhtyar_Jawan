"""Hybrid Multilingual RAG + LlamaIndex Auto-Merging + BGE-M3 Cross-Encoder Reranker.

Pipeline per query:
1. Multilingual / Roman Urdu Query Normalization & Automotive Synonym Expansion
2. Dense Retrieval (BAAI/bge-m3 in ChromaDB v2) + Lexical BM25 Retrieval
3. Reciprocal Rank Fusion (RRF) with optional soft track & skill-level boosting
4. LlamaIndex Parent-Child Auto-Merging (promotes sibling leaves to full curriculum parent)
5. Multilingual Cross-Encoder Reranking (BAAI/bge-reranker-v2-m3, calibrated sigmoid [0, 1])
6. Evidence Confidence Gate (triggers honest refusal when max rerank_score < threshold)
"""

from __future__ import annotations

import json
import math
import os
import pickle
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BACKEND_DIR = Path(__file__).resolve().parent.parent

# Pin HuggingFace cache onto New Volume (never fill /home!)
os.environ.setdefault("HF_HOME", str(BACKEND_DIR / "models" / ".hf_cache"))
os.environ.setdefault("SENTENCE_TRANSFORMERS_HOME", str(BACKEND_DIR / "models" / ".hf_cache"))
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import chromadb
from sentence_transformers import CrossEncoder, SentenceTransformer

from indexing.build_llamaindex_kb import (
    CHROMA_V2_DIR,
    COLLECTION_NAME,
    EMBED_MODEL_NAME,
    STORE_DIR,
    tokenize_multilingual,
)

RERANK_MODEL_NAME = os.getenv("RERANK_MODEL_NAME", "BAAI/bge-reranker-v2-m3")
EMBED_DEVICE = os.getenv("RAG_DEVICE", "cpu")
DEFAULT_RERANK_THRESHOLD = float(os.getenv("RERANK_MIN_SCORE", "0.035"))

# Pakistani workshop Roman Urdu & Urdu -> English automotive technical expansion dictionary
_WORKSHOP_EXPANSIONS: Dict[str, str] = {
    # Roman Urdu workshop phrasing
    "dynamo": "alternator charging system",
    "self": "starter motor cranking solenoid",
    "self starter": "starter motor cranking solenoid",
    "crank nahi": "engine not cranking starter motor battery voltage",
    "start nahi": "engine no start cranking ignition starter fuel",
    "click karta": "starter solenoid clicking low battery voltage drop",
    "charge nahi": "alternator not charging battery voltage regulator",
    "overcharge": "battery overcharging voltage regulator alternator high voltage",
    "overcharging": "battery overcharging voltage regulator alternator high voltage",
    "battery light": "charging system warning indicator light alternator",
    "battery kamzor": "weak discharged battery state of charge load test",
    "current nahi": "no power voltage open circuit blown fuse relay",
    "short ho": "short circuit blown fuse insulation wiring fault",
    "light dim": "dim headlights high resistance voltage drop poor ground",
    "wiper": "wiper motor switch fuse relay circuit",
    "horn": "horn relay switch ground circuit",
    "fuse bar bar": "repeatedly blowing fuse short circuit overload",
    "ac thanda nahi": "air conditioning AC compressor clutch refrigerant fan",
    "ac on nahi": "air conditioning AC clutch relay pressure switch fuse",
    "check engine": "check engine light MIL DTC OBD-II ECU sensor",
    "scanner": "OBD-II diagnostic scanner DTC live data",
    "multimeter": "digital multimeter DMM DC voltage resistance continuity",
    "meter se": "digital multimeter voltage resistance test",
    "gari garam": "engine overheating cooling fan radiator thermostat ECT sensor",
    "petrol zyada": "high fuel consumption oxygen sensor MAF injector ECU",
    "missing": "engine misfire spark plug ignition coil injector",
    "misfire": "engine misfire spark plug ignition coil compression",
    "cng": "CNG compressed natural gas stoichiometric air fuel ratio ignition",
    "airbag": "SRS airbag warning light clock spring safety precautions",
    "abs light": "ABS anti-lock braking wheel speed sensor diagnostic",
    "power window": "power window motor regulator switch BCM relay",
    "wiring": "automotive wiring harness schematic color code ground",
    "earth": "ground earth return circuit voltage drop corrosion",
    "terminal": "battery terminal corrosion loose connection voltage drop",
    "kharab": "faulty defective troubleshooting diagnosis check",
    "wajah": "cause fault reason diagnosis",
    "kaise check": "how to test inspect diagnose step by step",
    "kaise kaam": "working principle operation function",
    "kya karta": "function role operation purpose",
    # Urdu script phrasing
    "بیٹری": "battery voltage charging state of charge",
    "آلٹرنیٹر": "alternator charging system rectifier voltage regulator",
    "چارجنگ": "charging system alternator battery voltage",
    "اسٹارٹر": "starter motor solenoid cranking",
    "اگنیشن": "ignition system spark plug coil distributor",
    "اسپارک پلگ": "spark plug ignition misfire",
    "ایئر کنڈیشنر": "air conditioning AC compressor clutch",
    "ایئر کنڈیشننگ": "air conditioning HVAC system",
    "کمپریسر": "AC compressor clutch relay",
    "فیوز": "fuse circuit protection short circuit",
    "ریلے": "relay switch control circuit",
    "وائرنگ": "wiring harness circuit diagram",
    "ملٹی میٹر": "digital multimeter voltage resistance test",
    "سینسر": "automotive sensor ECU signal diagnosis",
    "ای سی یو": "ECU ECM engine control unit",
    "اے بی ایس": "ABS wheel speed sensor brake system",
    "ای پی ایس": "EPS electric power steering",
    "ہیڈ لائٹ": "headlight headlamp lighting relay switch",
    "کولنگ فین": "radiator cooling fan relay temperature sensor",
    "انجیکٹر": "fuel injector EFI petrol injection",
    "فیول پمپ": "fuel pump relay pressure EFI",
    "کرنٹ": "electrical current voltage circuit",
    "وولٹیج": "voltage measurement multimeter",
    "مزاحمت": "resistance ohms ohmmeter continuity",
}


def _sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def detect_query_script(text: str) -> str:
    sample = (text or "").strip()
    if not sample:
        return "en"
    arabic = sum(1 for c in sample if 0x0600 <= ord(c) <= 0x06FF)
    if arabic >= 4:
        return "ur"
    low = sample.lower()
    roman_markers = (
        "kya", "kaise", "kyun", "nahi", "hain", "hai", "karein", "karna",
        "hota", "hoti", "agar", "wajah", "batao", "samjhao", "mujhe", "gari", "mein", "se",
    )
    hits = sum(1 for w in roman_markers if re.search(rf"\b{w}\b", low))
    if hits >= 2:
        return "roman_urdu"
    return "en"


def expand_multilingual_query(query: str) -> Tuple[str, str, str]:
    """Return (clean_query, expanded_query_for_search, detected_script)."""
    clean = re.sub(r"\s+", " ", (query or "").strip())
    script = detect_query_script(clean)
    if not clean:
        return "", "", "en"

    low = clean.lower()
    added_terms: List[str] = []
    seen = set()

    for key, expansion in _WORKSHOP_EXPANSIONS.items():
        matched = False
        if key.isascii():
            if len(key) <= 4 and " " not in key:
                matched = bool(re.search(rf"\b{re.escape(key)}\b", low))
            else:
                matched = key in low
        else:
            matched = key in clean

        if matched:
            for tok in expansion.split():
                tl = tok.lower()
                if tl not in seen and tl not in low:
                    seen.add(tl)
                    added_terms.append(tok)

    if added_terms:
        expanded = f"{clean} ({' '.join(added_terms[:18])})"
    else:
        expanded = clean
    return clean, expanded, script


def format_citation_label(meta: Dict[str, Any]) -> str:
    body = str(meta.get("curriculum_body") or "Reference")
    track = str(meta.get("course_track") or "")
    unit = str(meta.get("unit_or_module") or meta.get("title") or "").strip()
    page = str(meta.get("page_number") or "").strip()

    if body == "BTEC":
        lvl_tag = "BTEC L3" if "l3" in track else "BTEC L2"
        u_short = unit.split(":")[0] if ":" in unit else unit[:35]
        return f"[{lvl_tag} {u_short}, p.{page}]" if page else f"[{lvl_tag} {u_short}]"
    if body == "TEVTA":
        t_tag = {"tevta_3m": "TEVTA 3M", "tevta_6m": "TEVTA 6M", "tevta_1yr": "TEVTA 1-Yr"}.get(track, "TEVTA")
        return f"[{t_tag}, p.{page}]" if page else f"[{t_tag}]"
    if body == "NAVTTC":
        n_tag = "NAVTTC 3M" if "3m" in track else "NAVTTC 6M"
        return f"[{n_tag} {unit[:24]}, p.{page}]" if page else f"[{n_tag} {unit[:24]}]"
    if body == "COURSE_LESSON":
        t_tag = {"tevta_3m": "Course 1", "tevta_6m": "Course 2", "tevta_1yr": "Course 3"}.get(track, "Course")
        return f"[{t_tag}: {unit[:36]}]"
    if body == "DIAGNOSTIC_CASE":
        return f"[Diagnostic Case: {unit[:32]}]"
    if body == "WORKSHOP_UR":
        return f"[Urdu Workshop: {unit[:32]}]"
    if body == "TEXTBOOK_UR":
        return f"[Urdu Ref: {unit[:32]}]"
    return f"[Automotive Ref: {unit[:36]}]"


class HybridRerankRAG:
    """LlamaIndex Parent–Child Hybrid Retriever (BGE-M3 Dense + BM25 RRF + Auto-Merging + BGE Reranker)."""

    def __init__(
        self,
        chroma_dir: Path | str = CHROMA_V2_DIR,
        store_dir: Path | str = STORE_DIR,
        collection_name: str = COLLECTION_NAME,
        embed_model_name: str = EMBED_MODEL_NAME,
        rerank_model_name: str = RERANK_MODEL_NAME,
        device: str = EMBED_DEVICE,
        use_reranker: bool = True,
        use_auto_merging: bool = True,
        rerank_threshold: float = DEFAULT_RERANK_THRESHOLD,
    ):
        self.chroma_dir = Path(chroma_dir)
        self.store_dir = Path(store_dir)
        self.collection_name = collection_name
        self.embed_model_name = embed_model_name
        self.rerank_model_name = rerank_model_name
        self.device = device
        self.use_reranker = use_reranker
        self.use_auto_merging = use_auto_merging
        self.rerank_threshold = rerank_threshold

        self.client = chromadb.PersistentClient(path=str(self.chroma_dir))
        self.collection = self.client.get_collection(name=self.collection_name)

        self._embed_model: Optional[SentenceTransformer] = None
        self._rerank_model: Optional[CrossEncoder] = None
        self._bm25_data: Optional[Dict[str, Any]] = None
        self._parent_map: Optional[Dict[str, Any]] = None

        self._load_aux_stores()

    def _load_aux_stores(self) -> None:
        parent_path = self.store_dir / "parent_map.json"
        if parent_path.is_file():
            with parent_path.open("r", encoding="utf-8") as f:
                self._parent_map = json.load(f)
        else:
            self._parent_map = {}

        bm25_path = self.store_dir / "bm25_index.pkl"
        if bm25_path.is_file():
            with bm25_path.open("rb") as f:
                self._bm25_data = pickle.load(f)
        else:
            self._bm25_data = None

    def _get_embed_model(self) -> SentenceTransformer:
        if self._embed_model is None:
            print(f"[RAG] Loading multilingual embedding model '{self.embed_model_name}' on {self.device}...", flush=True)
            try:
                self._embed_model = SentenceTransformer(
                    self.embed_model_name,
                    device=self.device,
                    local_files_only=True,
                )
            except Exception:
                self._embed_model = SentenceTransformer(self.embed_model_name, device=self.device)
            self._embed_model.max_seq_length = 512
        return self._embed_model

    def _get_rerank_model(self) -> CrossEncoder:
        if self._rerank_model is None:
            print(f"[RAG] Loading multilingual reranker '{self.rerank_model_name}' on {self.device}...", flush=True)
            try:
                self._rerank_model = CrossEncoder(
                    self.rerank_model_name,
                    device=self.device,
                    local_files_only=True,
                    max_length=512,
                )
            except Exception:
                self._rerank_model = CrossEncoder(
                    self.rerank_model_name,
                    device=self.device,
                    max_length=512,
                )
        return self._rerank_model

    def count(self) -> int:
        return self.collection.count()

    def parent_count(self) -> int:
        return len(self._parent_map or {})

    def _dense_search(self, query_text: str, top_k: int = 24) -> List[Dict[str, Any]]:
        model = self._get_embed_model()
        q_vec = model.encode(query_text, normalize_embeddings=True, show_progress_bar=False).tolist()
        res = self.collection.query(
            query_embeddings=[q_vec],
            n_results=min(top_k, max(self.collection.count(), 1)),
            include=["documents", "metadatas", "distances"],
        )
        out: List[Dict[str, Any]] = []
        if res and res.get("ids") and res["ids"][0]:
            for node_id, doc, meta, dist in zip(
                res["ids"][0],
                res["documents"][0],
                res["metadatas"][0],
                res["distances"][0],
            ):
                out.append({
                    "node_id": node_id,
                    "text": doc,
                    "metadata": meta or {},
                    "dense_sim": max(0.0, 1.0 - float(dist)),
                })
        return out

    def _bm25_search(self, query_text: str, top_k: int = 24) -> List[Dict[str, Any]]:
        if not self._bm25_data:
            return []
        tokens = tokenize_multilingual(query_text)
        if not tokens:
            return []
        scores = self._bm25_data["bm25"].get_scores(tokens)
        # Get top_k positive-scoring indices efficiently
        indexed = [(i, float(s)) for i, s in enumerate(scores) if s > 0.0]
        indexed.sort(key=lambda x: x[1], reverse=True)
        out: List[Dict[str, Any]] = []
        ids = self._bm25_data["leaf_ids"]
        texts = self._bm25_data["leaf_texts"]
        metas = self._bm25_data["leaf_metas"]
        for i, s in indexed[:top_k]:
            out.append({
                "node_id": ids[i],
                "text": texts[i],
                "metadata": metas[i] or {},
                "bm25_score": s,
            })
        return out

    def _rrf_fuse(
        self,
        dense_hits: List[Dict[str, Any]],
        bm25_hits: List[Dict[str, Any]],
        course_track: Optional[str] = None,
        skill_level: Optional[str] = None,
        intent: Optional[str] = None,
        k_rrf: int = 60,
        dense_weight: float = 0.65,
        bm25_weight: float = 0.35,
    ) -> List[Dict[str, Any]]:
        fused: Dict[str, Dict[str, Any]] = {}

        for rank, item in enumerate(dense_hits, start=1):
            nid = item["node_id"]
            entry = fused.setdefault(nid, {
                "node_id": nid,
                "text": item["text"],
                "metadata": item["metadata"],
                "dense_sim": item.get("dense_sim", 0.0),
                "bm25_score": 0.0,
                "rrf_score": 0.0,
            })
            entry["rrf_score"] += dense_weight * (1.0 / (k_rrf + rank))

        for rank, item in enumerate(bm25_hits, start=1):
            nid = item["node_id"]
            entry = fused.setdefault(nid, {
                "node_id": nid,
                "text": item["text"],
                "metadata": item["metadata"],
                "dense_sim": 0.0,
                "bm25_score": item.get("bm25_score", 0.0),
                "rrf_score": 0.0,
            })
            entry["bm25_score"] = item.get("bm25_score", 0.0)
            entry["rrf_score"] += bm25_weight * (1.0 / (k_rrf + rank))

        track_norm = (course_track or "").strip().lower()
        level_norm = (skill_level or "").strip().lower()
        intent_norm = (intent or "").strip().lower()

        for entry in fused.values():
            meta = entry["metadata"]
            body = str(meta.get("curriculum_body", ""))
            boost = 1.0
            # Soft curriculum track boost (prioritizes enrolled TEVTA/NAVTTC/BTEC without excluding textbooks)
            if track_norm and track_norm not in ("all", "auto", "general"):
                if str(meta.get("course_track", "")).lower() == track_norm:
                    boost *= 1.15
                elif track_norm in body.lower():
                    boost *= 1.08
            # Intent-aware layer boost: troubleshooting boosts real workshop fault cases; lessons boost curricula/textbooks
            if intent_norm == "guided_diagnosis" and body in ("DIAGNOSTIC_CASE", "WORKSHOP_UR"):
                boost *= 1.12
            elif intent_norm in ("interactive_lesson", "study_plan") and body in ("BTEC", "TEVTA", "NAVTTC"):
                boost *= 1.22
            elif intent_norm in ("interactive_lesson", "study_plan") and body in ("COURSE_LESSON", "TEXTBOOK"):
                boost *= 1.08
            # Soft skill level alignment boost
            if level_norm and level_norm in ("beginner", "intermediate", "advanced"):
                if str(meta.get("skill_level", "")).lower() == level_norm:
                    boost *= 1.06
            entry["rrf_score"] *= boost

        ranked = sorted(fused.values(), key=lambda x: x["rrf_score"], reverse=True)
        return ranked

    def _auto_merge_parents(
        self,
        candidates: List[Dict[str, Any]],
        ratio_thresh: float = 0.5,
        min_siblings: int = 2,
        max_parent_chars: int = 3200,
    ) -> List[Dict[str, Any]]:
        """LlamaIndex-style Auto-Merging: promote sibling leaf chunks to their parent curriculum section."""
        if not self.use_auto_merging or not self._parent_map:
            for c in candidates:
                c["merged_from_parent"] = False
            return candidates

        by_parent: Dict[str, List[Dict[str, Any]]] = {}
        for c in candidates:
            pid = str(c["metadata"].get("parent_id") or "")
            if pid:
                by_parent.setdefault(pid, []).append(c)

        merged_results: List[Dict[str, Any]] = []
        promoted_parents: set[str] = set()

        for c in candidates:
            pid = str(c["metadata"].get("parent_id") or "")
            if pid in promoted_parents:
                continue

            siblings = by_parent.get(pid, [])
            parent_info = self._parent_map.get(pid) if pid else None
            total_children = len(parent_info["child_ids"]) if parent_info else 0

            should_merge = (
                parent_info is not None
                and total_children >= 2
                and (
                    len(siblings) >= min_siblings
                    or (len(siblings) / max(total_children, 1)) >= ratio_thresh and len(siblings) >= 2
                )
            )

            if should_merge:
                promoted_parents.add(pid)
                p_text = (parent_info["text"] or "").strip()
                if len(p_text) > max_parent_chars:
                    # Keep the most relevant window centered around matched sibling text
                    anchor = siblings[0]["text"][:120]
                    pos = p_text.find(anchor)
                    if pos >= 0:
                        start = max(0, pos - 600)
                        p_text = p_text[start : start + max_parent_chars].rsplit(" ", 1)[0]
                    else:
                        p_text = p_text[:max_parent_chars].rsplit(" ", 1)[0]
                best_rrf = max(s["rrf_score"] for s in siblings)
                merged_results.append({
                    "node_id": pid,
                    "text": p_text,
                    "metadata": dict(parent_info["metadata"]),
                    "dense_sim": max(s.get("dense_sim", 0.0) for s in siblings),
                    "bm25_score": max(s.get("bm25_score", 0.0) for s in siblings),
                    "rrf_score": best_rrf,
                    "merged_from_parent": True,
                    "merged_leaf_count": len(siblings),
                })
            else:
                item = dict(c)
                item["merged_from_parent"] = False
                merged_results.append(item)

        return merged_results

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        level: Optional[str] = None,
        course_track: Optional[str] = None,
        intent: Optional[str] = None,
        candidate_pool: int = 20,
        rerank_override: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Execute full hybrid + auto-merging + reranking retrieval.

        Returns a dict with:
          - items: ranked top-k evidence nodes
          - evidence_sufficient: bool (True if top rerank score >= threshold)
          - max_score: float
          - expanded_query: str
          - detected_script: str
          - latency_ms: float
        """
        t0 = time.perf_counter()
        clean_q, expanded_q, script = expand_multilingual_query(query)
        if not clean_q:
            return {
                "items": [],
                "evidence_sufficient": False,
                "max_score": 0.0,
                "expanded_query": "",
                "detected_script": "en",
                "latency_ms": 0.0,
            }

        # Stage 1: Hybrid Dense + BM25
        dense_hits = self._dense_search(expanded_q, top_k=max(candidate_pool, 20))
        bm25_hits = self._bm25_search(expanded_q, top_k=max(candidate_pool, 20))
        fused = self._rrf_fuse(
            dense_hits,
            bm25_hits,
            course_track=course_track,
            skill_level=level,
            intent=intent,
        )[:candidate_pool]

        # Stage 2: LlamaIndex Auto-Merging
        merged = self._auto_merge_parents(fused)[: min(candidate_pool, 12)]

        # Stage 3: Multilingual Cross-Encoder Reranking
        do_rerank = self.use_reranker if rerank_override is None else rerank_override
        if do_rerank and merged:
            reranker = self._get_rerank_model()
            pairs = [
                (expanded_q, f"{m['metadata'].get('unit_or_module','')}\n{m['text'][:1200]}")
                for m in merged
            ]
            raw_scores = reranker.predict(pairs)
            # sentence-transformers >= 3 applies Sigmoid() automatically for single-label CrossEncoders.
            # Avoid double-sigmoid (which maps 0.0001 -> 0.5000 and breaks OOD rejection!).
            has_builtin_sigmoid = "sigmoid" in type(getattr(reranker, "activation_fn", None)).__name__.lower()
            max_rrf = max((m.get("rrf_score", 0.0) for m in merged), default=1.0) or 1.0
            for item, raw_s in zip(merged, raw_scores):
                val = float(raw_s)
                prob = val if has_builtin_sigmoid else _sigmoid(val)
                prob = max(0.0, min(1.0, prob))
                item["rerank_score"] = round(prob, 4)
                # Hybrid-calibrated rank score preserves BGE-M3 dense+BM25 signal on code-switched Roman Urdu
                # while keeping pure cross-encoder `rerank_score` for the strict OOD refusal gate.
                rrf_norm = item.get("rrf_score", 0.0) / max_rrf
                item["final_rank_score"] = round(0.72 * prob + 0.28 * rrf_norm, 4)
            merged.sort(key=lambda x: x["final_rank_score"], reverse=True)
            top_items = merged[:top_k]
            max_score = max((it["rerank_score"] for it in top_items), default=0.0)
            sufficient = max_score >= self.rerank_threshold
        else:
            for item in merged:
                item["rerank_score"] = round(float(item.get("dense_sim", 0.0)), 4)
            top_items = merged[:top_k]
            max_score = top_items[0]["rerank_score"] if top_items else 0.0
            sufficient = max_score >= 0.35

        # Attach human-readable citation tags and snippet previews
        for item in top_items:
            item["citation"] = format_citation_label(item["metadata"])
            item["snippet"] = item["text"][:280].replace("\n", " ").strip()

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        return {
            "items": top_items,
            "evidence_sufficient": sufficient,
            "max_score": max_score,
            "expanded_query": expanded_q,
            "detected_script": script,
            "latency_ms": latency_ms,
        }

    def format_for_prompt(
        self,
        retrieved_items: List[Dict[str, Any]],
        max_total_chars: int = 5400,
    ) -> str:
        """Pack top reranked evidence blocks cleanly within a 4096-token-safe budget (incl. Urdu)."""
        if not retrieved_items:
            return "NO RETRIEVED EVIDENCE AVAILABLE."

        blocks: List[str] = []
        used = 0
        per_item_cap = max(950, max_total_chars // max(len(retrieved_items), 1))

        for idx, it in enumerate(retrieved_items, start=1):
            meta = it.get("metadata") or {}
            citation = it.get("citation") or format_citation_label(meta)
            body = meta.get("curriculum_body", "Reference")
            unit = meta.get("unit_or_module", "Automotive Electrical")
            sub = meta.get("taxonomy_subtopic", "")
            score = it.get("rerank_score", 0.0)
            merged_flag = " | Parent-Merged" if it.get("merged_from_parent") else ""

            text = (it.get("text") or "").strip()
            remaining = max_total_chars - used
            cap = min(per_item_cap, remaining)
            if cap < 200:
                break
            if len(text) > cap:
                text = text[:cap].rsplit(" ", 1)[0] + " ..."

            block = (
                f"### Evidence {idx} {citation} (Relevance: {score:.2f}{merged_flag})\n"
                f"Body: {body} | Module: {unit} | Curriculum Area: {sub}\n"
                f"{text}"
            )
            blocks.append(block)
            used += len(block)

        return "\n\n---\n\n".join(blocks)
