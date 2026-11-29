# OtoRAG

Asistente agéntico con RAG híbrido para consultar guías clínicas de **vértigo**, con respuestas citadas y evaluación automática.

> **Aviso:** proyecto educativo. No diagnostica, no receta y no reemplaza a un profesional de la salud.

## Estado
Implementado de punta a punta, local y sin LLM: ingesta, recuperación híbrida (BM25 + densa, RRF), reranker BGE, generador extractivo con citas, agente por reglas, API y evaluación. Ver [docs/eval-results.md](docs/eval-results.md).

## Uso
```
python3.11 -m venv .venv && . .venv/bin/activate && pip install -r requirements/ingest.txt -e .
python -m otorag.ingestion.pipeline      # construye data/index/v0
uvicorn otorag.api.main:app              # UI en http://localhost:8000/ · POST /ask {"question": "..."}
python -m otorag.evaluation.run          # tabla de variantes
pytest
```
La primera ejecución descarga los modelos (~1 GB).

## Qué hará
- Responder preguntas sobre VPPB, enfermedad de Ménière, neuritis vestibular y causas centrales.
- Citar la guía y la página de cada afirmación.
- Decir "no hay evidencia en las guías" cuando no la haya.
- Aceptar consultas en español sobre documentos en español e inglés.

## Cómo funciona (diseño)
```
PDFs de guías → ingesta y chunking → índice (BM25 + vectores)
consulta → agente → recuperación híbrida (RRF) → reranker → respuesta con citas
                         ↑ reformula / verifica evidencia
evaluación (preguntas con respuesta verificada) + trazas de cada paso
```

## Stack propuesto
Python · numpy + rank_bm25 (índice local) · fastembed (embeddings `paraphrase-multilingual-mpnet-base-v2`, reranker `bge-reranker-v2-m3`) · FastAPI. Sin LLM: la respuesta es extractiva. El generador es una interfaz, así que un LLM puede enchufarse después.

## Fuentes
Guías y revisiones abiertas sobre vértigo (AAO-HNS, NHS, guías en español y otras). La lista, con licencias y fechas verificadas, estará en `docs/sources.md`.

## Hoja de ruta
1. Línea base: RAG simple con citas.
2. Búsqueda híbrida y reranker.
3. Set de preguntas y evaluación; tabla comparando cada variante.
4. Capa de agente.
5. Demo, informe y exposición.

## Créditos
Se reutilizarán ideas o código de repositorios open source; cada uno se citará aquí con su licencia.

## Licencia
Por definir.
