"""Detección heurística de títulos de sección (mayúsculas) para dar contexto a cada chunk."""
import re
from collections import Counter


def is_heading(line: str) -> bool:
    s = line.strip()
    if not 3 <= len(s) <= 80 or s[-1] in ".,;:":
        return False
    letters = [c for c in s if c.isalpha()]
    return len(letters) >= 4 and sum(c.isupper() for c in letters) / len(letters) >= 0.8


def repeated_lines(raw_pages: list[str], frac: float = 0.3) -> set[str]:
    """Encabezados/pies que se repiten en muchas páginas (no son secciones)."""
    c = Counter(l.strip() for t in raw_pages for l in set(t.split("\n")))
    return {l for l, n in c.items() if l and n >= max(3, frac * len(raw_pages))}


def split_sections(raw: str, state: tuple[str, str], skip: set[str]):
    """Parte el texto de una página en (sección, texto). `state` = (título, subtítulo) heredado.
    Devuelve (segmentos, nuevo_estado)."""
    top, sub = state
    segs: list[tuple[str, list[str]]] = []
    cur: list[str] = []

    def flush():
        if cur:
            segs.append((" > ".join(x for x in (top, sub) if x), cur[:]))
            cur.clear()

    for line in raw.split("\n"):
        if line.strip() in skip:
            continue
        if is_heading(line):
            flush()
            if re.match(r"^\d+(\.\d+)*\.?\s", line.strip()):
                top, sub = line.strip(), ""
            else:
                sub = line.strip()
        else:
            cur.append(line)
    flush()
    return [(sec, "\n".join(ls)) for sec, ls in segs], (top, sub)
