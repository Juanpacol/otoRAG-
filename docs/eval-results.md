# Resultados de evaluación

Set: `data/eval/questions.jsonl`, 49 preguntas: 39 respondibles (NHS, AAO-HNS y Colegio de Médicos de Madrid; en español e inglés) y 10 que no deben responderse (fuera de tema y una cercana: schwannoma vestibular). **Borrador: pendiente de revisión médica.**
`python -m otorag.evaluation.validate` comprueba que cada pregunta respondible tenga evidencia en el corpus (hoy: todas).
Acierto = algún pasaje del top-5 viene de la fuente esperada (si se indica) y contiene algún término esperado. La abstención solo aplica con reranker (umbral `generation.min_rerank_score`).
Cada pregunta respondible pesa ~0.026: diferencias de 1–2 preguntas no son concluyentes.

## Índice v0 (chunks por página; el de producción)

| variante | recall@5 | MRR | abst. correcta | abst. falsa | s/preg |
|---|---|---|---|---|---|
| bm25 | 0.69 | 0.54 | n/a | n/a | 0.00 |
| dense | 0.69 | 0.55 | n/a | n/a | 0.01 |
| hybrid (RRF) | 0.72 | 0.64 | n/a | n/a | 0.01 |
| hybrid + rerank | 0.85 | 0.74 | 1.00 | 0.03 | 8.08 |

## Experimento v1: sección como contexto del chunk

v1 detecta títulos en mayúsculas con una heurística (`ingestion/sections.py`) y antepone la ruta de sección al texto indexado.
Reproducir: `OTORAG_INDEX_VERSION=v1 OTORAG_SECTIONS=1 python -m otorag.ingestion.pipeline` y `OTORAG_INDEX_VERSION=v1 python -m otorag.evaluation.run`.

| variante | recall@5 | MRR | abst. correcta | abst. falsa |
|---|---|---|---|---|
| bm25 | 0.67 | 0.54 | n/a | n/a |
| dense | 0.69 | 0.55 | n/a | n/a |
| hybrid (RRF) | 0.74 | 0.58 | n/a | n/a |
| hybrid + rerank | 0.87 | 0.78 | 1.00 | 0.05 |

## Mejora: búsqueda multi-consulta + glosario ampliado + evaluación de punta a punta (v0)

Cambios: el agente busca siempre con la pregunta original y con su versión expandida es/en (fusión RRF), reordena con el reranker y, si el score no alcanza, reordena con la consulta expandida. Glosario ampliado (prevalencia, supresores, riesgo, caídas, seguimiento, etc.). La evaluación añade **e2e**: acierto sobre las citas que realmente ve el usuario. Se relajó a06 (ahora admite términos en español, sin exigir fuente): parte de la mejora viene de ese criterio, no solo del sistema.

| variante | recall@5 | MRR | e2e | abst. correcta | abst. falsa | s/preg |
|---|---|---|---|---|---|---|
| bm25 | 0.72 | 0.57 | 0.59 | n/a | n/a | 0.00 |
| dense | 0.72 | 0.59 | 0.64 | n/a | n/a | 0.02 |
| hybrid (RRF) | 0.74 | 0.65 | 0.69 | n/a | n/a | 0.02 |
| hybrid + rerank | 0.92 | 0.81 | 0.82 | 1.00 | 0.05 | 8.00 |

Umbral de abstención: el mejor score de las preguntas respondibles que hoy se rechazan es −2.22 (n01) y −1.43 (n10); el de la no respondible más cercana (schwannoma) es −2.87. Un umbral de −2.5 separaría este set, pero con 0.65 de margen y calibrado sobre el mismo set de prueba: sobreajuste. Se mantiene 0.0, que prioriza no responder sin respaldo (el error más seguro en un contexto clínico). Los falsos rechazos (n01, n10) vienen de preguntas en español sobre guías en inglés.

## Con las fuentes nuevas (maternoinfantil completo + ACORL 2024), 54 preguntas (44 respondibles)

Índice v0 de 303 chunks (antes 226). Se añadieron 5 preguntas sobre neuritis vestibular, HINTS y neuroimagen (ACORL).

| variante | recall@5 | MRR | e2e | abst. correcta | abst. falsa | s/preg |
|---|---|---|---|---|---|---|
| bm25 | 0.73 | 0.62 | 0.64 | n/a | n/a | 0.00 |
| dense | 0.73 | 0.57 | 0.64 | n/a | n/a | 0.02 |
| hybrid (RRF) | 0.82 | 0.67 | 0.77 | n/a | n/a | 0.02 |
| hybrid + rerank | 0.91 | 0.79 | 0.84 | 1.00 | 0.02 | 7.60 |

Con las 49 preguntas anteriores, el mismo índice nuevo dio recall@5 0.90, MRR 0.77, e2e 0.82 y abstención falsa 0.03 (antes 0.92 / 0.81 / 0.82 / 0.05): más documentos añaden algo de ruido en la recuperación, pero e2e se mantiene y los rechazos falsos bajan. Las 5 preguntas nuevas las escribí viendo el contenido de ACORL, así que favorecen la recuperación de esa fuente.

## Lectura
- La fusión híbrida supera a cada método solo en recall y MRR. El reranker añade ~13 puntos de recall@5 y rechaza correctamente las 10 preguntas no respondibles, incluida la cercana, a costa de ~8 s por pregunta en CPU.
- Secciones (v1): diferencia dentro del ruido (+1 pregunta con reranker, peor MRR en híbrido sin reranker). La heurística captura títulos falsos ("BPPV.37", "THANK YOU") y la guía AAO no marca títulos en el texto. v0 sigue por defecto; v1 merece repetirse con un parser de estructura real.
- Limitación: los criterios de acierto son por términos esperados, no juicio clínico; la revisión médica del set sigue pendiente.

## Con la guía de Ménière (ACORL 2024)
Corpus: 6 PDFs, 398 chunks. Set: 59 preguntas (49 respondibles, 10 no respondibles; se añadieron m01–m05 sobre Ménière, escritas por el asistente y validadas contra el corpus).

| variante | recall@5 | MRR | e2e | abst. correcta | abst. falsa | s/preg |
|---|---|---|---|---|---|---|
| bm25 | 0.76 | 0.64 | 0.69 | 0.00 | 0.00 | 0.00 |
| dense | 0.73 | 0.55 | 0.63 | 0.00 | 0.00 | 0.02 |
| hybrid | 0.80 | 0.68 | 0.76 | 0.00 | 0.00 | 0.02 |
| hybrid+rerank | 0.88 | 0.81 | 0.84 | 0.90 | 0.02 | 7.98 |

Notas: el set creció y cambió el corpus, así que estos números no son comparables punto a punto con las tablas anteriores. El orden entre variantes se mantiene (hybrid+rerank mejor). Las 5 preguntas nuevas son pocas para concluir algo por patología.

## Limitaciones conocidas
- **Abstención falsa en `u08`** (schwannoma vestibular, tema cercano fuera del corpus): con las seis fuentes actuales el reranker deja pasar un pasaje irrelevante de ACORL Ménière (p.18, rehabilitación vestibular) y el sistema responde. Es el único negativo que falla (abstención correcta 0.90). No se ajustó `min_rerank_score` para no sobreajustar al set de prueba; una mitigación futura es exigir que los términos clave de la consulta aparezcan en el pasaje citado.

## Generador con LLM (Muse Spark 1.3, vía API de Meta)
Activación: `OTORAG_GENERATOR=meta` (clave en `.env` como `META_API_KEY`; por defecto el generador es el extractivo, local). Reproducir: `OTORAG_GENERATOR=meta python -m otorag.evaluation.llm_eval` (detalle por pregunta en `data/eval/llm_results.json`).
Diseño: la recuperación, el reranker y los pasajes citados son los mismos; el LLM solo redacta una síntesis (≤120 palabras) con citas `[n]` usando únicamente los pasajes, y responde `SIN_EVIDENCIA` si no alcanzan, caso en que el sistema se abstiene. Si la API falla, se vuelve al extractivo.

| métrica (59 preguntas: 49 respondibles, 10 no) | extractivo | LLM |
|---|---|---|
| abstención correcta (no respondibles) | 0.90 | **1.00** (10/10, incluye u08) |
| abstención falsa (respondibles rechazadas) | 0.02 | 0.16 (8/49) |
| citas válidas (todo `[n]` existe y hay al menos uno) | n/a | 1.00 (41/41) |
| fidelidad con juez LLM (APOYADA=1, PARCIAL=0.5) | 1.0 por construcción (texto literal) | 0.98 (39 apoyadas, 2 parciales: q03, n06) |
| respondidas con el término esperado en los pasajes | n/a | 38/41 |
| latencia por pregunta (mediana / p90) | ~8 s | 12 s / 18 s |

Lectura:
- La ganancia es seguridad: el LLM actúa como segunda verificación de evidencia y descarta pasajes irrelevantes que el reranker dejaba pasar (u08). El costo es más rechazos falsos: en 6 de las 8 el pasaje recuperado ni siquiera contiene los términos esperados (fallos de recuperación), en las otras 2 (a08, s05) el LLM fue más conservador que el criterio por términos. Rechazadas: n01, n05, a06, a08, c01, c02, c08, s05.
- Aporta una respuesta redactada y citada en lugar de pasajes sueltos.
- Limitaciones: el juez de fidelidad es el mismo modelo que genera (sesgo posible); el set de 59 preguntas se usó también para desarrollar, sigue sin revisión médica, y una sola corrida (temperatura 0, pero la API no garantiza determinismo). Las preguntas y pasajes salen a una API externa: las guías son públicas, pero confirmar que el curso lo permite. No se verificó a mano cada síntesis.
