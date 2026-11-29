"""Expansión de términos médicos es<->en para reformular consultas sin LLM."""
GLOSSARY: dict[str, str] = {
    "vppb": "BPPV benign paroxysmal positional vertigo vertigo posicional paroxistico benigno",
    "bppv": "VPPB vertigo posicional paroxistico benigno",
    "vertigo": "vertigo mareo dizziness",
    "mareo": "dizziness vertigo vertigo",
    "menière": "Meniere disease endolymphatic hydrops",
    "meniere": "Menière enfermedad de Meniere endolymphatic hydrops",
    "neuritis": "vestibular neuritis neuronitis",
    "epley": "Epley canalith repositioning maneuver maniobra de reposicion canalicular",
    "maniobra": "maneuver maniobra reposicion canalicular",
    "dix-hallpike": "Dix-Hallpike test maniobra diagnostica nistagmo",
    "nistagmo": "nystagmus nistagmo",
    "tratamiento": "treatment management therapy",
    "diagnostico": "diagnosis diagnostic test",
    "diagnóstico": "diagnosis diagnostic test",
    "sintomas": "symptoms signs",
    "síntomas": "symptoms signs",
    "alarma": "red flags warning signs central causes stroke",
    "central": "central causes stroke cerebellar",
    "prevalencia": "prevalence incidence burden health care",
    "carga": "burden health care prevalence",
    "supresores": "vestibular suppressants medications benzodiazepines",
    "farmacos": "medications drugs suppressants",
    "fármacos": "medications drugs suppressants",
    "riesgo": "risk factors",
    "caidas": "falls fall risk",
    "caídas": "falls fall risk",
    "seguimiento": "follow-up reassessment",
    "imagen": "imaging radiographic",
    "audiometria": "audiometric testing hearing",
    "audiometría": "audiometric testing hearing",
    "derivar": "refer referral ENT",
    "rehabilitacion": "vestibular rehabilitation therapy",
    "rehabilitación": "vestibular rehabilitation therapy",
    "migraña": "vestibular migraine",
    "imaging": "imagen pruebas de imagen",
    "follow-up": "seguimiento",
    "prevalence": "prevalencia",
    "medications": "farmacos medicacion",
    "treatment": "tratamiento",
    "diagnosis": "diagnostico",
    "symptoms": "sintomas",
}


def expand(query: str) -> str:
    """Añade equivalentes en el otro idioma. Devuelve la consulta ampliada (o la misma)."""
    extra = []
    for w in query.lower().translate(str.maketrans("¿?¡!,.;:()", "          ")).split():
        if w in GLOSSARY:
            extra.append(GLOSSARY[w])
    return f"{query} {' '.join(extra)}" if extra else query
