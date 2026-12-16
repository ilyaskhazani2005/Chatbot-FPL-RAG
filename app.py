from __future__ import annotations

import logging
import os
import secrets
import sys
import threading
import time
import uuid
from collections import OrderedDict, deque
from pathlib import Path
from typing import Any, cast

from flask import (
    Flask,
    Response,
    jsonify,
    render_template,
    request,
    send_from_directory,
    session,
)
from lang_detector import LangInfo, detect_language
from llm_client import Exchange, GeminiRAGClient
from rag_engine import DATA_DIR, MultilingualRAGEngine, Passage
from werkzeug.exceptions import HTTPException

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    except (AttributeError, OSError):
        continue

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("fpl.app")

REQUEST_BUDGET_S = float(os.getenv("REQUEST_BUDGET_S", "15.0"))
MAX_MESSAGE_CHARS = 1500
MEMORY_TURNS = 3
MEMORY_TTL_S = 30 * 60
MAX_SESSIONS = 1000
FOLLOWUP_MAX_WORDS = 8
TOP_K = 4

ERROR_TEXTS = {
    "FR": "Une erreur interne est survenue. Veuillez réessayer.",
    "AR": "حدث خطأ داخلي. يرجى المحاولة مرة أخرى.",
    "EN": "An internal error occurred. Please try again.",
}


class SessionMemory:
    """Mémoire conversationnelle légère : N derniers échanges par session, avec expiration."""

    def __init__(self, max_turns: int, ttl_s: int, max_sessions: int) -> None:
        self._max_turns = max_turns
        self._ttl = ttl_s
        self._max_sessions = max_sessions
        self._data: OrderedDict[str, tuple[float, deque[Exchange]]] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, sid: str) -> list[Exchange]:
        with self._lock:
            self._evict()
            item = self._data.get(sid)
            return list(item[1]) if item else []

    def add(self, sid: str, question: str, answer: str) -> None:
        with self._lock:
            _, turns = self._data.get(sid, (0.0, deque(maxlen=self._max_turns)))
            turns.append(Exchange(question, answer))
            self._data[sid] = (time.monotonic(), turns)
            self._data.move_to_end(sid)
            self._evict()

    def clear(self, sid: str) -> None:
        with self._lock:
            self._data.pop(sid, None)

    def _evict(self) -> None:
        now = time.monotonic()
        for sid in [s for s, (ts, _) in self._data.items() if now - ts > self._ttl]:
            del self._data[sid]
        while len(self._data) > self._max_sessions:
            self._data.popitem(last=False)


app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True)
app.json.ensure_ascii = False  # type: ignore[attr-defined]

rag = MultilingualRAGEngine()
indexed_count = rag.build_index()
pdf_count = len(rag.get_pdf_files())
llm = GeminiRAGClient()
memory = SessionMemory(MEMORY_TURNS, MEMORY_TTL_S, MAX_SESSIONS)
log.info(
    "%d PDF | %d segments | modèle=%s | repli=%s",
    pdf_count, indexed_count, llm.model_id, llm.fallback_model_id,
)


def _session_id() -> str:
    sid = session.get("sid")
    if not sid:
        sid = uuid.uuid4().hex
        session["sid"] = sid
    return str(sid)


def _serialize_sources(passages: list[Passage]) -> list[dict[str, Any]]:
    """Sources uniques (fichier + page) avec lien direct vers la page du PDF."""
    seen: set[tuple[str, int]] = set()
    items: list[dict[str, Any]] = []
    for p in passages:
        key = (p.source, p.page)
        if key in seen:
            continue
        seen.add(key)
        items.append({
            "label": p.label,
            "file": p.source,
            "page": p.page,
            "url": f"/documents/{p.source}#page={p.page}",
        })
    return items


@app.route("/")
def index() -> str:
    return render_template("index.html", indexed_chunks=rag.count(), pdf_count=len(rag.get_pdf_files()))


VISUAL_DIR = Path(DATA_DIR).parent / "docs_visual"


@app.route("/documents/<path:filename>")
def documents(filename: str) -> Response:
    """Sert les PDF visuels si disponibles, sinon ceux de data/."""
    if not filename.lower().endswith(".pdf"):
        return Response("Not found", status=404)
    target_dir = VISUAL_DIR if (VISUAL_DIR / filename).is_file() else DATA_DIR
    return send_from_directory(str(target_dir), filename, mimetype="application/pdf")


@app.route("/health", methods=["GET"])
def health() -> Response:
    return jsonify({
        "status": "healthy",
        "pdfs": len(rag.get_pdf_files()),
        "indexed_chunks": rag.count(),
        "model": llm.model_id,
        "llm": llm.status(),
    })


@app.route("/chat", methods=["POST"])
def chat() -> tuple[Response, int] | Response:
    start = time.monotonic()
    deadline = start + REQUEST_BUDGET_S

    data = request.get_json(silent=True) or {}
    user_message = str(data.get("message") or "").strip()
    if not user_message:
        return jsonify({"error": "Message vide."}), 400
    if len(user_message) > MAX_MESSAGE_CHARS:
        return jsonify({"error": f"Message trop long (max {MAX_MESSAGE_CHARS} caractères)."}), 400

    requested_lang = str(data.get("lang") or "").strip().upper()
    lang_info: LangInfo = detect_language(user_message)
    if requested_lang in {"FR", "AR", "EN"}:
        lang_names = {"FR": "Français", "AR": "العربية", "EN": "English"}
        updated: dict[str, Any] = dict(lang_info)
        updated["code"] = requested_lang
        updated["name"] = lang_names[requested_lang]
        updated["forced"] = True
        if "rtl" in updated:
            updated["rtl"] = requested_lang == "AR"
        lang_info = cast(LangInfo, updated)

    try:
        sid = _session_id()
        history = memory.get(sid)

        quick = llm.quick_reply(user_message, lang_info["code"])
        passages: list[Passage] = []
        best: float | None = None
        if quick:
            answer, cached, mode = quick, True, "greeting"
        else:
            words = set(user_message.lower().replace("?", " ").replace(",", " ").split())
            markers = {
                "et", "and", "ou", "or", "ca", "cela", "ce", "cette", "ces",
                "delai", "combien", "quand", "it", "this", "that", "these", "those", "when", "where",
            }
            is_followup = bool(words & markers)
            hint = history[-1].question if history and len(user_message.split()) <= FOLLOWUP_MAX_WORDS and is_followup else ""
            retrieval = rag.retrieve(
                user_message,
                top_k=TOP_K,
                context_hint=hint,
                preferred_lang=lang_info["code"],
            )
            result = llm.generate_answer(
                question=user_message,
                passages=retrieval.passages,
                lang_info=lang_info,
                history=history,
                deadline=deadline,
            )
            answer, cached, mode = result.text, result.cached, result.mode
            passages = retrieval.passages if retrieval.relevant else []
            best = retrieval.best_distance
            if mode != "no_context":
                memory.add(sid, user_message, answer)
    except Exception as exc:  # noqa: BLE001 - dernier filet de sécurité de la route
        log.exception("Erreur /chat : %s", type(exc).__name__)
        return jsonify({"error": ERROR_TEXTS.get(lang_info["code"], ERROR_TEXTS["FR"])}), 500

    sources = _serialize_sources(passages)
    elapsed = round(time.monotonic() - start, 2)
    best_txt = f"{best:.2f}" if best is not None else "-"
    log.info(
        "Lang=%s | Mode=%s | Time=%ss | Cached=%s | Dist=%s | Sources=%d",
        lang_info["code"], mode, elapsed, cached, best_txt, len(sources),
    )

    return jsonify({
        "language": lang_info,
        "answer": answer,
        "sources": sources,
        "mode": mode,
        "response_time": elapsed,
    })


@app.route("/clear", methods=["POST"])
def clear() -> Response:
    memory.clear(_session_id())
    return jsonify({"status": "ok"})


@app.route("/reindex", methods=["POST"])
def reindex() -> tuple[Response, int] | Response:
    admin_token = os.getenv("ADMIN_TOKEN", "").strip()
    if admin_token:
        auth = request.headers.get("Authorization", "")
        token = auth.removeprefix("Bearer ").strip() if auth.startswith("Bearer ") else request.headers.get("X-Admin-Token", "").strip()
        if not secrets.compare_digest(token, admin_token):
            return jsonify({"status": "error", "message": "Non autorisé."}), 403
    elif request.remote_addr not in {"127.0.0.1", "::1"}:
        return jsonify({"status": "error", "message": "Accès local uniquement."}), 403
    try:
        count = rag.build_index(force_rebuild=True)
        files = rag.get_pdf_files()
        llm.clear_cache()
        return jsonify({"status": "ok", "indexed_chunks": count, "pdf_count": len(files), "files": files})
    except Exception as exc:  # noqa: BLE001 - toute erreur d'indexation est renvoyée au client
        log.exception("Erreur /reindex : %s", type(exc).__name__)
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.errorhandler(Exception)
def handle_unexpected(exc: Exception) -> HTTPException | tuple[Response, int]:
    if isinstance(exc, HTTPException):
        return exc
    log.exception("Exception non gérée : %s", type(exc).__name__)
    return jsonify({"error": "Erreur interne du serveur."}), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5050")), debug=False, threaded=True)