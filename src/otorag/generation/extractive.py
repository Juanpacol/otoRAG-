"""Generador extractivo: devuelve pasajes citados, sin LLM ni texto inventado.

Los chunks pueden empezar o terminar a media frase y arrastrar encabezados de página.
Para mostrarlos se recortan a oraciones completas y se señala la oración más relevante.
"""
import re

from otorag.agent.glossary import expand
from otorag.retrieval.store import tokenize
from otorag.types import Answer, Hit

DISCLAIMER = ("Aviso: información educativa extraída de guías clínicas. No diagnostica, "
              "no receta y no reemplaza a un profesional de la salud.")
NO_EVIDENCE = "No hay evidencia en las guías indexadas para responder esta pregunta."

_HEADER = re.compile(r"Guía de práctica clínica de diagnóstico y tratamiento del VPPB para la "
                     r"Comisión de Otoneurología\s*\d*\s*")
_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡0-9•])|\s*[•❑➢]\s*")
_STOP = set(tokenize("el la los las de del en y o a un una que se es por para con como cual cuales "
                     "qué cómo the of and or to in is are for with what how which should be"))


def format_citation(h: Hit) -> str:
    return f"{h.chunk.source}, p. {h.chunk.page}"


def sentences(text: str) -> list[str]:
    """Oraciones completas del chunk: sin encabezado de página ni fragmentos cortados en los bordes."""
    parts = [p.strip() for p in _SPLIT.split(_HEADER.sub("", text)) if p and p.strip()]
    if len(parts) >= 2 and parts[0][0].islower():
        parts = parts[1:]            # empieza a media frase
    if len(parts) >= 2 and parts[-1][-1] not in ".!?:":
        parts = parts[:-1]           # termina a media frase
    return parts


def key_sentence(query: str, sents: list[str]) -> str:
    q = {t for t in tokenize(expand(query)) if t not in _STOP and len(t) > 2}
    best, best_n = "", 0
    for s in sents:
        n = len(q & set(tokenize(s)))
        if n > best_n:
            best, best_n = s, n
    return best


class ExtractiveGenerator:
    def __init__(self, max_passages: int = 3):
        self.max_passages = max_passages

    def generate(self, query: str, context: list[Hit]) -> Answer:
        if not context:
            return Answer(text=f"{NO_EVIDENCE}\n\n{DISCLAIMER}", citations=[], grounded=False)
        top = context[: self.max_passages]
        passages, blocks = [], []
        for i, h in enumerate(top, start=1):
            sents = sentences(h.chunk.text) or [h.chunk.text]
            text = " ".join(sents)
            passages.append({"id": h.chunk.id, "text": text, "key": key_sentence(query, sents)})
            blocks.append(f"[{i}] {text}\n    — {format_citation(h)}")
        return Answer(text="\n\n".join(blocks) + f"\n\n{DISCLAIMER}",
                      citations=[h.chunk for h in top], grounded=True, passages=passages)
