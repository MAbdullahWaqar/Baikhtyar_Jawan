"""Read-only JSON retrieval: BM25 plus English automotive concept equivalence.

Qwen handles translation and semantic query reformulation. This module never
translates Urdu, writes an index, or opens Chroma. Scores are ranking heuristics,
not calibrated probabilities. Topic labels are not claimed to be video titles.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import hashlib
import ipaddress
import json
import math
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from ..utils.url_utils import normalize_url

STOP = set(("a an the to of on in for with and or is are be that this it its as by from at into "
            "find lesson lessons tutorial tutorials video videos resource resources learn learning explain "
            "please want need would like show me how can i my using use about beginner beginners basic "
            "automotive automobile car vehicle practical do does why what when where which while check "
            "under understand work works working learn teach engine system test testing diagnose diagnosis").split())
ALIASES = {"accumulator": "battery", "batteries": "battery", "charging": "charge",
           "charged": "charge", "charges": "charge", "earthing": "ground", "earth": "ground",
           "grounding": "ground", "wires": "wire", "wiring": "wire", "relays": "relay",
           "fuses": "fuse", "blowing": "blow", "blown": "blow", "cranking": "crank",
           "headlights": "headlamp", "headlight": "headlamp", "headlamps": "headlamp",
           "resistors": "resistor", "ohms": "ohm", "amps": "ampere", "amperage": "current",
           "cable": "wire", "cables": "wire", "electric": "electrical"}
# Retrieval equivalences, not translations or fault diagnoses.
CONCEPTS = {
    "concept_drain": (r"parasitic|quiescent|key.off|current draw|battery.{0,45}(?:flat|overnight|drain|losing charge|loses charge|discharg)|(?:flat|dead).{0,15}battery"),
    "concept_drop": r"voltage drop|potential difference|voltage loss|lost voltage",
    "concept_starter": r"starter|no.crank|won.t crank|does not crank|not turn over|not turning over|cranking motor",
    "concept_charge": r"alternator|charging circuit|charging system|charge warning|battery warning|battery light",
    "concept_ohm": r"ohm.s law|ohms law|voltage.{0,30}(?:resistance|resistor)|resistance.{0,30}(?:current|voltage)",
}


def terms(text: str) -> list[str]:
    lowered = text.lower()
    # Equivalent English phrases share terms as well as a concept marker.
    lowered = re.sub(r"\b(?:potential difference|voltage loss|lost voltage)\b", "voltage drop", lowered)
    lowered = re.sub(r"\b(?:current leak(?:age)?|leakage current)\b", "parasitic current draw", lowered)
    if "battery" in lowered:
        lowered = re.sub(r"\bflat\b", "drain", lowered)
    words = [ALIASES.get(w, w) for w in re.findall(r"[a-z0-9]+|[\u0600-\u06ff]+", lowered)
             if len(w) > 1 and w not in STOP]
    return words + [name for name, pattern in CONCEPTS.items() if re.search(pattern, lowered)]


def in_domain(text: str) -> bool:
    vocabulary = set("battery alternator starter relay fuse wire ground diode transistor capacitor resistor "
                     "voltage current electricity electrical electronic resistance ohm circuit headlamp "
                     "multimeter oscilloscope solenoid sensor ecu ignition parallel series continuity "
                     "short open charging charge crank lamp automotive vehicle automobile engine car "
                     "wiring obd canbus can bus connector terminal cable motor generator".split())
    return bool(set(terms(text)) & vocabulary or re.search(r"\b(?:automotive|vehicle|car|engine)\b", text.lower()))


def valid_public_url(value) -> bool:
    if not isinstance(value, str) or len(value) > 2048 or re.search(r"[\s\x00-\x1f]", value):
        return False
    try:
        p = urlsplit(value)
        host = p.hostname or ""
        if p.scheme not in ("http", "https") or not host or p.username or p.password or p.port not in (None, 80, 443):
            return False
        if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
            return False
        try:
            return ipaddress.ip_address(host).is_global
        except ValueError:
            return "." in host and bool(re.fullmatch(r"[a-zA-Z0-9.-]+", host))
    except ValueError:
        return False


def canonical_url(url: str) -> str:
    if not valid_public_url(url):
        return ""
    p = urlsplit(url)
    host = (p.hostname or "").removeprefix("www.").removeprefix("m.")
    video = None
    if host == "youtu.be":
        video = p.path.strip("/").split("/")[0]
    elif host == "youtube.com":
        video = parse_qs(p.query).get("v", [None])[0]
        if not video and p.path.startswith(("/shorts/", "/embed/", "/live/")):
            video = p.path.split("/")[2]
    if video:
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video):
            return ""
        return "youtube:" + video
    return normalize_url(url)


def source_excerpt(text: str, query: str, limit: int = 600) -> str:
    wanted = set(terms(query))
    if len(text) <= limit:
        return text
    starts = range(0, len(text), max(100, limit // 2))
    best = max(starts, key=lambda i: (len(set(terms(text[i:i + limit])) & wanted), -i))
    return text[best:best + limit]


@dataclass
class Resource:
    resource_id: str
    url: str
    title: str = ""
    topics: set[str] = field(default_factory=set)
    source_files: set[str] = field(default_factory=set)
    document_refs: set[str] = field(default_factory=set)


class LocalResourceIndex:
    def __init__(self, paths):
        self.resources: dict[str, Resource] = {}
        self.chunks: list[tuple[str, str, str]] = []
        self.postings = defaultdict(list)
        self.lengths = []
        self.diagnostics = []
        self.skipped_entries = 0
        seen = set()
        files = set()
        for path in map(Path, paths):
            if not path.exists():
                self.diagnostics.append(f"missing_resource_path:{path.name}")
            elif path.is_file():
                files.add(path)
            else:
                files.update(path.rglob("*.json"))
        for path in sorted(files):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, ValueError):
                self.diagnostics.append(f"unreadable_resource_file:{path.name}")
                continue
            if isinstance(data, dict):
                groups = data.items()
            elif isinstance(data, list):
                groups = [("", data)]
            else:
                self.diagnostics.append(f"unsupported_resource_format:{path.name}")
                continue
            for topic, rows in groups:
                if not isinstance(rows, list):
                    self.skipped_entries += 1
                    continue
                for row in rows:
                    if not isinstance(row, dict):
                        self.skipped_entries += 1
                        continue
                    url = row.get("url")
                    key = canonical_url(url) if isinstance(url, str) else ""
                    text = row.get("transcript") or row.get("description") or ""
                    title = row.get("title") or ""
                    if not key or not isinstance(text, str) or not isinstance(title, str) or not (text.strip() or title.strip()):
                        self.skipped_entries += 1
                        continue
                    rid = "local_" + hashlib.sha256(key.encode()).hexdigest()[:16]
                    resource = self.resources.setdefault(rid, Resource(rid, url))
                    resource.title = resource.title or title.strip()
                    if topic:
                        resource.topics.add(str(topic))
                    resource.source_files.add(path.name)
                    for ref in (row.get("docId"), row.get("chunkId")):
                        if isinstance(ref, (str, int)):
                            resource.document_refs.add(str(ref))
                    marker = (rid, text, str(topic), title)
                    if marker in seen:
                        continue
                    seen.add(marker)
                    self.chunks.append((rid, text.strip(), title or str(topic)))
        for idx, (_, text, title) in enumerate(self.chunks):
            # Rank the actual transcript, with a modest topic/title boost.
            counts = Counter(terms(text))
            counts.update(terms(title))
            length = max(1, sum(counts.values()))
            self.lengths.append(length)
            for term, frequency in counts.items():
                self.postings[term].append((idx, frequency))
        self.avg_length = sum(self.lengths) / max(1, len(self.lengths))
        if self.skipped_entries:
            self.diagnostics.append(f"skipped_malformed_entries:{self.skipped_entries}")

    def _scores(self, query):
        wanted = set(terms(query))
        scores, matched, concepts_matched = defaultdict(float), Counter(), Counter()
        concepts = {t for t in wanted if t.startswith("concept_")}
        n = len(self.chunks)
        for term in wanted:
            postings = self.postings.get(term, [])
            idf = math.log(1 + (n - len(postings) + 0.5) / (len(postings) + 0.5))
            for idx, frequency in postings:
                denom = frequency + 1.5 * (0.25 + 0.75 * self.lengths[idx] / self.avg_length)
                scores[idx] += idf * frequency * 2.5 / denom
                matched[idx] += 1
                if term in concepts:
                    concepts_matched[idx] += 1
        return {idx: (matched[idx] / max(1, len(wanted))) * score / (score + 1) *
                (0.3 + 0.7 * concepts_matched[idx] / len(concepts) if concepts else 1)
                for idx, score in scores.items()}

    def search(self, query, limit=6, anchor=None):
        if not in_domain(anchor or query):
            return []
        scores = self._scores(query)
        anchor_scores = self._scores(anchor) if anchor and anchor != query else scores
        best = {}
        for idx in scores.keys() | anchor_scores.keys():
            # Refinement cannot make a resource qualify by abandoning learner intent.
            score = min(anchor_scores.get(idx, 0), 0.7 * anchor_scores.get(idx, 0) + 0.3 * scores.get(idx, 0))
            if score <= 0:
                continue
            rid, text, label = self.chunks[idx]
            if rid in best and best[rid][0] >= score:
                continue
            best[rid] = (score, text, label)
        out = []
        for rid, (score, text, label) in sorted(best.items(), key=lambda item: (-item[1][0], item[0]))[:limit]:
            r = self.resources[rid]
            out.append({"resource_id": rid, "url": r.url,
                        "title": r.title or label or "Local resource",
                        "title_kind": "provided" if r.title else "topic_label",
                        "description": source_excerpt(text, anchor or query),
                        "source": urlsplit(r.url).hostname or "local",
                        "origin": "local", "relevance_score": round(score, 5),
                        "topics": sorted(r.topics), "source_files": sorted(r.source_files),
                        "document_refs": sorted(r.document_refs), "accessibility": "not_checked_offline"})
        return out

    def inspect(self, resource_id, query):
        matching = [text for rid, text, _ in self.chunks if rid == resource_id]
        wanted = set(terms(query))
        text = max(matching, key=lambda s: len(set(terms(s)) & wanted), default="")
        return source_excerpt(text, query, 1400)
