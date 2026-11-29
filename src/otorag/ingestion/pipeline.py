"""Ingesta offline e idempotente: PDFs -> chunks -> embeddings -> índice versionado."""
import json
import logging
import re
from pathlib import Path

from pypdf import PdfReader

from otorag.config import load_settings, path
from otorag.ingestion.chunking import chunk_page
from otorag.ingestion.sections import repeated_lines, split_sections
from otorag.ingestion.sources import SOURCES
from otorag.retrieval.embeddings import Embedder
from otorag.retrieval.store import LocalStore
from otorag.types import Chunk

logging.getLogger("pypdf").setLevel(logging.CRITICAL)


def clean(text: str) -> str:
    text = re.sub(r"-\n(\w)", r"\1", text)               # palabras cortadas por guion
    text = re.sub(r"(?<!\n)\n(?!\n)", " ", text)         # saltos simples => espacio
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def read_pdf(pdf: Path) -> list[tuple[int, str]]:
    reader = PdfReader(str(pdf), strict=False)
    pages = []
    for i, p in enumerate(reader.pages, start=1):
        try:
            t = clean(p.extract_text() or "")
        except Exception:
            t = ""
        if t:
            pages.append((i, t))
    return pages


def read_pdf_raw(pdf: Path) -> list[tuple[int, str]]:
    reader = PdfReader(str(pdf), strict=False)
    out = []
    for i, p in enumerate(reader.pages, start=1):
        try:
            out.append((i, p.extract_text() or ""))
        except Exception:
            out.append((i, ""))
    return out


def build_chunks(raw_dir: Path, version: str, size_words: int, overlap_pct: int,
                 sections: bool = False) -> list[Chunk]:
    chunks: list[Chunk] = []
    for pdf in sorted(raw_dir.glob("*.pdf")):
        meta = SOURCES.get(pdf.name, {"source": pdf.stem, "language": "es"})
        try:
            pages = read_pdf_raw(pdf)
        except Exception as e:
            print(f"[omitido] {pdf.name}: {e}")
            continue
        n0 = len(chunks)
        skip = repeated_lines([t for _, t in pages]) if sections else set()
        state = ("", "")
        for page, raw in pages:
            if sections:
                segs, state = split_sections(raw, state, skip)
            else:
                segs = [("", raw)]
            for sec, text in segs:
                text = clean(text)
                if text:
                    chunks += chunk_page(text, source=meta["source"], page=page, version=version,
                                         language=meta["language"], size_words=size_words,
                                         overlap_pct=overlap_pct, section=sec)
        print(f"{pdf.name}: {len(pages)} páginas, {len(chunks) - n0} chunks")
    return chunks


def main() -> None:
    cfg = load_settings()
    version = cfg["index_version"]
    chunks = build_chunks(path("raw"), version, cfg["chunking"]["size_words"],
                          cfg["chunking"]["overlap_pct"], cfg["chunking"].get("sections", False))
    if not chunks:
        raise SystemExit("Sin chunks: revisa data/raw")
    store = LocalStore(Embedder(cfg["embeddings"]["model"]))
    store.upsert(chunks)
    out = path("index") / version
    store.save(out)
    (out / "manifest.json").write_text(json.dumps(
        {"version": version, "chunks": len(chunks), "embeddings": cfg["embeddings"]["model"]},
        indent=2), encoding="utf-8")
    print(f"Índice {version}: {len(chunks)} chunks en {out}")


if __name__ == "__main__":
    main()
