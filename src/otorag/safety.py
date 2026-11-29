"""Aviso fijo de urgencia: se evalúa sobre la pregunta, no sobre la recuperación.

Reglas simples y auditables. Si la pregunta describe síntomas de alarma, se muestra
un aviso de que debe consultarse a un profesional/urgencias, haya o no evidencia.
"""
import re
import unicodedata

ALERT = ("Si describe un caso real con estos síntomas, no espere a una herramienta educativa: "
         "busque atención médica urgente.")

_RED_FLAGS = [
    r"perdida (subita )?de (la )?audicion", r"sordera subita", r"hipoacusia subita",
    r"debilidad", r"paralisis", r"hormigueo", r"adormecimiento",
    r"dificultad (para|al) (hablar|tragar)", r"disartria", r"diplopia|vision doble",
    r"dolor de cabeza (intenso|subito)|cefalea (intensa|subita)|peor dolor de cabeza",
    r"dolor (de|en el) pecho", r"desmayo|sincope|perdida de (la )?conciencia",
    r"no puede (caminar|mantenerse de pie)", r"convulsion",
    r"sudden hearing loss", r"weakness", r"numbness", r"double vision", r"slurred speech",
    r"worst headache", r"chest pain", r"faint(ed|ing)", r"unable to walk",
]
_RX = re.compile("|".join(_RED_FLAGS))


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def red_flag_alert(question: str) -> str | None:
    return ALERT if _RX.search(_norm(question)) else None
