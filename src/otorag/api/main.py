import time
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from otorag.safety import red_flag_alert

STATIC = Path(__file__).with_name("static")


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    mode: Literal["hybrid", "dense", "bm25"] = "hybrid"
    rerank: bool = True


class Citation(BaseModel):
    id: str
    source: str
    page: int | None
    text: str
    snippet: str     # pasaje recortado a oraciones completas
    key: str         # oración más relevante dentro del snippet


class AskResponse(BaseModel):
    answer: str
    grounded: bool
    citations: list[Citation]
    trace: list[dict]
    ms: int
    alert: str | None = None


class PageResponse(BaseModel):
    source: str
    page: int
    text: str
    start: int | None   # posición del pasaje citado dentro de `text`
    end: int | None


@lru_cache
def get_agent(mode: str = "hybrid", rerank: bool = True):
    from otorag.factory import build_agent
    return build_agent(mode, rerank)


def _warm_up() -> None:
    """Carga modelos en segundo plano para que la primera consulta no pague la carga."""
    import threading

    def run():
        try:
            get_agent("hybrid", True).ask("vértigo")
        except Exception:  # el calentamiento nunca debe tumbar el servidor
            pass
    threading.Thread(target=run, daemon=True).start()


@asynccontextmanager
async def lifespan(_: FastAPI):
    _warm_up()
    yield


app = FastAPI(title="OtoRAG", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


def _citation(c, passages: dict) -> Citation:
    p = passages.get(c.id, {})
    return Citation(id=c.id, source=c.source, page=c.page, text=c.text,
                    snippet=p.get("text", c.text), key=p.get("key", ""))


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest) -> AskResponse:
    t0 = time.time()
    answer, trace = get_agent(req.mode, req.rerank).ask(req.question)
    return AskResponse(
        answer=answer.text, grounded=answer.grounded, trace=trace.steps,
        ms=int((time.time() - t0) * 1000), alert=red_flag_alert(req.question),
        citations=[_citation(c, {p["id"]: p for p in answer.passages}) for c in answer.citations])


@lru_cache(maxsize=256)
def _page_text(filename: str, page: int) -> str:
    from pypdf import PdfReader
    from otorag.config import path
    from otorag.ingestion.pipeline import clean
    reader = PdfReader(str(path("raw") / filename), strict=False)
    return " ".join(clean(reader.pages[page - 1].extract_text() or "").split())


@app.get("/page", response_model=PageResponse)
def page(source: str, page: int, chunk_id: str | None = None) -> PageResponse:
    """Texto de una página citada, con el pasaje resaltable (solo texto, no el PDF)."""
    from otorag.ingestion.sources import SOURCES
    filename = next((f for f, m in SOURCES.items() if m["source"] == source), None)
    if filename is None:
        raise HTTPException(404, "fuente desconocida")
    try:
        text = _page_text(filename, page)
    except Exception:
        raise HTTPException(404, "página no disponible")
    start = end = None
    if chunk_id:
        chunk = next((c for c in get_agent().retriever.store.chunks if c.id == chunk_id), None)
        if chunk:
            needle = " ".join(chunk.text.split())
            i = text.find(needle)
            if i >= 0:
                start, end = i, i + len(needle)
    return PageResponse(source=source, page=page, text=text, start=start, end=end)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


if STATIC.exists():
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
