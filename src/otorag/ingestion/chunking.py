"""Chunking recursivo por párrafo y oración, sin cruzar páginas (para poder citar)."""
import hashlib
import re

from otorag.types import Chunk

_SENT = re.compile(r"(?<=[.!?])\s+")


def _units(text: str, max_words: int) -> list[str]:
    """Párrafos; los que exceden max_words se parten por oración, y luego por palabras."""
    out: list[str] = []
    for para in re.split(r"\n\s*\n", text):
        para = " ".join(para.split())
        if not para:
            continue
        if len(para.split()) <= max_words:
            out.append(para)
            continue
        for sent in _SENT.split(para):
            w = sent.split()
            for i in range(0, len(w), max_words):
                out.append(" ".join(w[i:i + max_words]))
    return out


def chunk_page(text: str, *, source: str, page: int, version: str, language: str,
               size_words: int = 250, overlap_pct: int = 12, section: str = "") -> list[Chunk]:
    overlap = int(size_words * overlap_pct / 100)
    groups: list[list[str]] = []
    cur: list[str] = []
    n = 0
    for u in _units(text, size_words):
        w = len(u.split())
        if cur and n + w > size_words:
            groups.append(cur)
            tail = " ".join(" ".join(cur).split()[-overlap:]) if overlap else ""
            cur, n = ([tail] if tail else []), len(tail.split())
        cur.append(u)
        n += w
    if cur:
        groups.append(cur)
    chunks = []
    for i, g in enumerate(groups):
        body = " ".join(g)
        if len(body.split()) < 15:  # fragmentos sin contenido (encabezados sueltos)
            continue
        cid = hashlib.sha1(f"{source}|{page}|{i}|{body}".encode()).hexdigest()[:16]
        chunks.append(Chunk(id=cid, text=body, source=source, page=page, version=version,
                            language=language,
                            metadata={"section": section} if section else {}))
    return chunks
