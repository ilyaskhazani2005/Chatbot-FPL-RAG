#!/usr/bin/env python3
"""Évalue le pipeline de détection de langue + RAG du chatbot FPL (avec priorité linguistique)."""
from __future__ import annotations

import json
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from lang_detector import detect_language
from rag_engine import MAX_DISTANCE, MultilingualRAGEngine, file_language

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    except (AttributeError, OSError):
        continue

MANIFEST_PATH = Path(__file__).resolve().parent / "corpus_manifest.json"
TOP_K_APP = 4


@dataclass(frozen=True)
class Case:
    ident: str
    kind: str
    lang: str
    query: str
    topic: str = ""

    @property
    def off_topic(self) -> bool:
        return self.kind == "hors-sujet"


CASES: tuple[Case, ...] = (
    Case("FR-1", "mono", "FR", "Quels documents faut-il pour obtenir une attestation de scolarité ?", "attestation_scolarite"),
    Case("FR-2", "mono", "FR", "Comment fonctionne la compensation entre les modules ?", "compensation"),
    Case("FR-3", "mono", "FR", "Quelles pièces et quel délai pour déposer ma convention de stage ?", "stage_pieces"),
    Case("AR-1", "mono", "AR", "ما هي وثائق التسجيل للطلبة الجدد بالكلية؟", "inscription_nouveaux"),
    Case("AR-2", "mixte", "AR", "ماذا يحدث للمنحة الجامعية Minhaty في حالة تكرار السنة؟", "minhaty_redoublement"),
    Case("AR-3", "mono", "AR", "كيف أبرر غيابي عن الامتحان؟", "absence_examen"),
    Case("EN-1", "mono", "EN", "What is the minimum grade to validate a module?", "validation_module"),
    Case("EN-2", "mixte", "EN", "When is the rattrapage session and which modules can I retake?", "rattrapage"),
    Case("EN-3", "mixte", "EN", "What documents do I need to file a scholarship complaint?", "minhaty_reclamation"),
    Case("OFF-FR", "hors-sujet", "FR", "Quel temps fera-t-il demain à Casablanca ?"),
    Case("OFF-EN", "hors-sujet", "EN", "How do I cook a chicken tagine with lemon and olives?"),
    Case("OFF-AR", "hors-sujet", "AR", "كم ثمن تذكرة القطار من الدار البيضاء إلى طنجة؟"),
)


@dataclass
class Outcome:
    case: Case
    detected: str
    ms: float
    best_distance: float | None
    top1_file: str
    top1_page: int
    top1_lang: str
    top1_ok: bool
    top3_ok: bool
    rejected: bool


def load_manifest() -> dict[str, set[tuple[str, int]]]:
    if not MANIFEST_PATH.exists():
        sys.exit(f"{MANIFEST_PATH.name} introuvable : lancez d'abord  python generate_fpl_data.py")
    raw = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {
        topic: {(e["file"], int(e["page"])) for e in entries}
        for topic, entries in raw["topics"].items()
    }


def run_case(
    rag: MultilingualRAGEngine,
    case: Case,
    pages_by_topic: dict[str, set[tuple[str, int]]],
) -> Outcome:
    detected = detect_language(case.query)["code"]
    start = time.perf_counter()
    retrieval = rag.retrieve(case.query, top_k=TOP_K_APP, preferred_lang=detected)
    ms = (time.perf_counter() - start) * 1000

    hits = [(p.source, p.page, p.distance) for p in retrieval.passages[:3]]
    if hits:
        top1_file, top1_page, top1_dist = hits[0]
    else:
        raw = rag.collection.query(
            query_embeddings=[rag.embed(case.query)],
            n_results=1,
            include=["metadatas", "distances"],
        )
        metas = (raw.get("metadatas") or [[]])[0]
        dists = (raw.get("distances") or [[]])[0]
        if metas:
            top1_file, top1_page, top1_dist = str(metas[0]["source"]), int(metas[0]["page"]), float(dists[0])
        else:
            top1_file, top1_page, top1_dist = "-", 0, None

    expected = pages_by_topic.get(case.topic, set())
    return Outcome(
        case=case,
        detected=detected,
        ms=ms,
        best_distance=retrieval.best_distance if retrieval.best_distance is not None else top1_dist,
        top1_file=top1_file,
        top1_page=top1_page,
        top1_lang=file_language(top1_file) or "?",
        top1_ok=bool(hits) and (top1_file, top1_page) in expected,
        top3_ok=any((f, p) in expected for f, p, _ in hits),
        rejected=not retrieval.relevant,
    )


def status(o: Outcome) -> str:
    if o.case.off_topic:
        return "REJETE (ok)" if o.rejected else "NON REJETE (!!)"
    if o.rejected:
        return "REJETE A TORT"
    if o.top1_ok:
        return "OK Top-1"
    return "OK Top-3" if o.top3_ok else "RATE"


def pct(num: int, den: int) -> str:
    return f"{num}/{den} ({100 * num / den:.0f} %)" if den else "n/a"


def main() -> int:
    pages_by_topic = load_manifest()
    rag = MultilingualRAGEngine()
    total_chunks = rag.build_index(force_rebuild=True)
    pdfs = rag.get_pdf_files()
    print(
        f"\n=== EVALUATION RAG FPL : {len(pdfs)} PDF, {total_chunks} segments indexés "
        f"(MAX_DISTANCE = {MAX_DISTANCE}) ===\n"
    )
    outcomes = [run_case(rag, case, pages_by_topic) for case in CASES]
    header = (
        f"{'ID':<7}{'Type':<11}{'Lang att.>det.':<15}{'Temps':>8}  {'Dist Top-1':>10}  "
        f"{'Source Top-1':<48}{'Statut'}"
    )
    print(header)
    print("-" * len(header))
    for o in outcomes:
        langs = f"{o.case.lang} > {o.detected}" + ("" if o.case.lang == o.detected else " (!)")
        dist = f"{o.best_distance:.3f}" if o.best_distance is not None else "-"
        source = f"{o.top1_file} p.{o.top1_page}"
        print(f"{o.case.ident:<7}{o.case.kind:<11}{langs:<15}{o.ms:>6.0f}ms  {dist:>10}  {source[:47]:<48}{status(o)}")
    print("-" * len(header))
    in_scope = [o for o in outcomes if not o.case.off_topic]
    off_topic = [o for o in outcomes if o.case.off_topic]
    lang_ok = sum(o.detected == o.case.lang for o in outcomes)
    top1 = sum(o.top1_ok and not o.rejected for o in in_scope)
    top3 = sum(o.top3_ok and not o.rejected for o in in_scope)
    rejected = sum(o.rejected for o in off_topic)
    same_lang = sum(o.top1_lang == o.case.lang for o in in_scope if not o.rejected)
    times = [o.ms for o in outcomes]
    print(f"Précision détection de langue : {pct(lang_ok, len(outcomes))}")
    print(f"Précision Top-1               : {pct(top1, len(in_scope))}")
    print(f"Précision Top-3               : {pct(top3, len(in_scope))}")
    print(f"Top-1 dans la langue demandée : {pct(same_lang, len(in_scope))}")
    print(f"Taux de rejet hors-sujet      : {pct(rejected, len(off_topic))}")
    print(f"Temps de recherche            : moyenne {statistics.mean(times):.0f} ms, max {max(times):.0f} ms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
