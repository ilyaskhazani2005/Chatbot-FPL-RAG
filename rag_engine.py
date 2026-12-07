"""Moteur RAG multilingue : PDF -> chunks -> embeddings -> ChromaDB persistant."""
from __future__ import annotations

import logging
import os

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")

import re  # noqa: E402
import threading  # noqa: E402
from collections import OrderedDict  # noqa: E402
from dataclasses import dataclass, field  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

import chromadb  # noqa: E402
from chromadb.config import Settings  # noqa: E402
from pypdf import PdfReader  # noqa: E402
from sentence_transformers import SentenceTransformer  # noqa: E402

log = logging.getLogger("fpl.rag")

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CHROMA_DIR = BASE_DIR / "chroma_db"
COLLECTION_NAME = "fpl_admin_docs"
EMBEDDING_MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"

CHUNK_CHARS = 600
CHUNK_OVERLAP_WORDS = 12
ADD_BATCH = 256

MAX_DISTANCE = float(os.getenv("RAG_MAX_DISTANCE", "0.62"))
DISTANCE_MARGIN = 0.15
MAX_CONTEXT_CHARS = 3000
EMBED_CACHE_SIZE = 256

LANG_BONUS = 0.07
CANDIDATE_POOL = 12
SUPPORTED_LANGS = ("FR", "AR", "EN")
_FILE_LANG_RE = re.compile(r"_(FR|AR|EN)_")


def file_language(filename: str) -> str:
    """Langue dÃ©duite du nom de fichier (``..._FR_...``), ou chaÃ®ne vide si inconnue."""
    match = _FILE_LANG_RE.search(filename)
    return match.group(1) if match else ""


@dataclass(slots=True)
class Passage:
    source: str
    page: int
    text: str
    distance: float

    @property
    def label(self) -> str:
        return f"{self.source} (p. {self.page})"


@dataclass(slots=True)
class RetrievalResult:
    passages: list[Passage] = field(default_factory=list)
    best_distance: float | None = None

    @property
    def relevant(self) -> bool:
        return bool(self.passages)

    @property
    def sources(self) -> list[str]:
        seen: list[str] = []
        for p in self.passages:
            if p.label not in seen:
                seen.append(p.label)
        return seen

    @property
    def context(self) -> str:
        return "\n\n---\n\n".join(f"[{p.label}]\n{p.text}" for p in self.passages)


class MultilingualRAGEngine:
    """Indexation PDF + recherche sÃ©mantique cross-lingue avec prioritÃ© linguistique."""

    def __init__(self) -> None:
        log.info("Chargement du modÃ¨le d'embeddings multilingue...")
        self.embedder = SentenceTransformer(EMBEDDING_MODEL_NAME)
        self.embedder.encode(["FPL Larache warmup"], normalize_embeddings=True)

        CHROMA_DIR.mkdir(exist_ok=True)
        DATA_DIR.mkdir(exist_ok=True)
        self.client = chromadb.PersistentClient(
            path=str(CHROMA_DIR), settings=Settings(anonymized_telemetry=False)
        )
        self._lock = threading.RLock()
        self._embed_cache: OrderedDict[str, list[float]] = OrderedDict()
        self._embed_lock = threading.Lock()
        self.collection = self._open_collection()

    def _open_collection(self) -> Any:
        return self.client.get_or_create_collection(
            name=COLLECTION_NAME, metadata={"hnsw:space": "cosine"}
        )

    @staticmethod
    def _chunk_text(text: str, chunk_size: int = CHUNK_CHARS) -> list[str]:
        words = text.split()
        chunks: list[str] = []
        current: list[str] = []
        current_len = 0
        for word in words:
            current.append(word)
            current_len += len(word) + 1
            if current_len >= chunk_size:
                chunks.append(" ".join(current))
                current = current[-CHUNK_OVERLAP_WORDS:]
                current_len = sum(len(w) + 1 for w in current)
        if current and (not chunks or len(current) > CHUNK_OVERLAP_WORDS):
            chunks.append(" ".join(current))
        return chunks

    def get_pdf_files(self) -> list[str]:
        DATA_DIR.mkdir(exist_ok=True)
        return sorted(p.name for p in DATA_DIR.iterdir() if p.suffix.lower() == ".pdf")

    def _embed_query(self, text: str) -> list[float]:
        with self._embed_lock:
            cached = self._embed_cache.get(text)
            if cached is not None:
                self._embed_cache.move_to_end(text)
                return cached
        vector = self.embedder.encode([text], normalize_embeddings=True)[0].tolist()
        with self._embed_lock:
            self._embed_cache[text] = vector
            while len(self._embed_cache) > EMBED_CACHE_SIZE:
                self._embed_cache.popitem(last=False)
        return vector

    def embed(self, text: str) -> list[float]:
        """Embedding normalisÃ© d'un texte (utilisÃ© aussi par le script d'Ã©valuation)."""
        return self._embed_query(text)

    def _read_pdf(self, filename: str) -> tuple[list[str], list[dict[str, Any]], list[str]]:
        documents: list[str] = []
        metadatas: list[dict[str, Any]] = []
        ids: list[str] = []
        try:
            reader = PdfReader(str(DATA_DIR / filename))
            pages = list(reader.pages)
        except Exception as exc:  # noqa: BLE001 - un PDF corrompu ne doit pas bloquer l'indexation
            log.warning("PDF illisible ignorÃ© : %s (%s)", filename, exc)
            return documents, metadatas, ids

        found_text = False
        for page_idx, page in enumerate(pages, start=1):
            try:
                raw = page.extract_text() or ""
            except Exception as exc:  # noqa: BLE001 - extraction pypdf : formats variÃ©s
                log.warning("Page %d illisible dans %s (%s)", page_idx, filename, exc)
                raw = ""
            cleaned = " ".join(raw.split())
            if not cleaned:
                continue
            found_text = True
            for n, chunk in enumerate(self._chunk_text(cleaned)):
                documents.append(chunk)
                metadatas.append({"source": filename, "page": page_idx})
                ids.append(f"{filename}::p{page_idx}::c{n}")
        if not found_text:
            log.warning("Aucun texte extractible (PDF scannÃ© ?) : %s", filename)
        return documents, metadatas, ids

    def build_index(self, force_rebuild: bool = False) -> int:
        with self._lock:
            if force_rebuild:
                try:
                    self.client.delete_collection(COLLECTION_NAME)
                except ValueError:
                    log.info("Aucune collection existante Ã  supprimer.")
                self.collection = self._open_collection()
                with self._embed_lock:
                    self._embed_cache.clear()
            elif self.collection.count() > 0:
                return int(self.collection.count())

            documents: list[str] = []
            metadatas: list[dict[str, Any]] = []
            ids: list[str] = []
            for filename in self.get_pdf_files():
                docs, metas, doc_ids = self._read_pdf(filename)
                documents.extend(docs)
                metadatas.extend(metas)
                ids.extend(doc_ids)

            for start in range(0, len(documents), ADD_BATCH):
                end = start + ADD_BATCH
                batch_docs = documents[start:end]
                embeddings = self.embedder.encode(
                    batch_docs,
                    normalize_embeddings=True,
                    batch_size=32,
                    show_progress_bar=False,
                ).tolist()
                self.collection.add(
                    documents=batch_docs,
                    embeddings=embeddings,
                    metadatas=metadatas[start:end],
                    ids=ids[start:end],
                )
            return len(documents)

    def count(self) -> int:
        with self._lock:
            return int(self.collection.count())

    def retrieve(
        self,
        query: str,
        top_k: int = 4,
        context_hint: str = "",
        preferred_lang: str = "",
    ) -> RetrievalResult:
        query_text = f"{context_hint} {query}".strip() if context_hint else query
        vector = self._embed_query(query_text)
        lang = preferred_lang.upper() if preferred_lang else ""
        if lang not in SUPPORTED_LANGS:
            lang = ""

        with self._lock:
            total = self.collection.count()
            if total == 0:
                return RetrievalResult()
            pool = min(max(top_k, CANDIDATE_POOL) if lang else top_k, total)
            results = self.collection.query(
                query_embeddings=[vector],
                n_results=pool,
                include=["documents", "metadatas", "distances"],
            )

        docs = (results.get("documents") or [[]])[0]
        metas = (results.get("metadatas") or [[]])[0]
        dists = (results.get("distances") or [[]])[0]
        if not docs:
            return RetrievalResult()

        scored: list[tuple[float, float, str, dict[str, Any]]] = []
        for doc, meta, dist in zip(docs, metas, dists, strict=False):
            raw = float(dist)
            adjusted = raw - LANG_BONUS if lang and file_language(str(meta["source"])) == lang else raw
            scored.append((adjusted, raw, doc, dict(meta)))
        scored.sort(key=lambda item: item[0])

        best_adjusted = scored[0][0]
        best_raw = min(item[1] for item in scored)
        passages: list[Passage] = []
        used = 0
        for adjusted, raw, doc, meta in scored:
            if len(passages) >= top_k:
                break
            if raw > MAX_DISTANCE or adjusted > best_adjusted + DISTANCE_MARGIN:
                continue
            if passages and used + len(doc) > MAX_CONTEXT_CHARS:
                break
            passages.append(
                Passage(source=str(meta["source"]), page=int(meta["page"]), text=doc, distance=raw)
            )
            used += len(doc)
        return RetrievalResult(passages=passages, best_distance=best_raw)

