"""Generador con LLM (Muse Spark, API compatible con OpenAI). Solo sintetiza los pasajes recuperados.

Envuelve al extractivo: éste decide los pasajes y citas (la abstención ocurre antes, con el reranker);
el LLM redacta una síntesis con citas [n] o, si los pasajes no responden la pregunta, hace que el
sistema se abstenga. Si la API falla (red, clave), se devuelve la respuesta extractiva.
"""
import json
import os
import re
import urllib.request
from dataclasses import replace

from otorag.generation.extractive import DISCLAIMER, NO_EVIDENCE
from otorag.types import Answer, Hit

SYSTEM = (
    "Eres un asistente educativo sobre vértigo para estudiantes de salud. Responde en español, "
    "en máximo 120 palabras, usando ÚNICAMENTE los pasajes numerados que se te dan. "
    "Cita cada afirmación con su número entre corchetes, por ejemplo [1]. "
    "No agregues información que no esté en los pasajes. Si los pasajes no responden la pregunta, "
    "responde exactamente: SIN_EVIDENCIA. No diagnostiques ni recetes."
)


def chat(prompt: str, system: str, *, model: str, base_url: str, max_tokens: int, timeout_s: int,
         reasoning_effort: str = "low") -> str:
    key = os.environ.get("META_API_KEY")
    if not key:
        raise RuntimeError("falta META_API_KEY")
    body = json.dumps({"model": model, "max_tokens": max_tokens, "temperature": 0, "reasoning_effort": reasoning_effort,
                       "messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(f"{base_url}/chat/completions", data=body, headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout_s) as r:
        msg = json.load(r)["choices"][0]["message"]
    return (msg.get("content") or "").strip()


class MetaGenerator:
    def __init__(self, base, **llm):
        self.base, self.llm = base, llm

    def generate(self, query: str, context: list[Hit]) -> Answer:
        ans = self.base.generate(query, context)
        if not ans.grounded:
            return ans
        ctx = "\n\n".join(f"[{i}] {p['text']}" for i, p in enumerate(ans.passages, 1))
        try:
            summary = chat(f"Pasajes:\n{ctx}\n\nPregunta: {query}", SYSTEM, **self.llm)
        except Exception:   # sin red, sin clave o error de API: se degrada al extractivo
            return ans
        if "SIN_EVIDENCIA" in summary:   # el LLM juzga que los pasajes no responden: abstenerse
            return Answer(text=f"{NO_EVIDENCE}\n\n{DISCLAIMER}", citations=[], grounded=False)
        if not summary:
            return ans
        return replace(ans, summary=summary, text=f"{summary}\n\nPasajes citados:\n\n{ans.text}")
