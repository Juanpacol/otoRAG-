from otorag.agent.agent import Agent
from otorag.generation.extractive import ExtractiveGenerator
from otorag.ingestion.chunking import chunk_page
from otorag.retrieval.hybrid import HybridRetriever, rrf
from otorag.retrieval.rerank import NoReranker
from otorag.retrieval.store import LocalStore, tokenize
from otorag.types import Chunk, Hit


def mk(i, text="texto " * 20, page=1):
    return Chunk(id=i, text=text, source="Doc", page=page, version="v0", language="es")


def filler(n=6):
    # BM25 da IDF<=0 en corpus diminutos; el relleno evita ese artefacto en los tests.
    return [mk(f"f{i}", f"tema distinto numero{i} " * 8) for i in range(n)]


class FakeEmbedder:
    """Embedding determinista por conteo de letras, suficiente para probar el flujo."""
    def embed(self, texts):
        import numpy as np
        v = np.array([[t.lower().count(c) for c in "aeiouvpb"] for t in texts], dtype=np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True).clip(min=1e-9)


def test_chunk_keeps_page_and_overlap():
    text = "\n\n".join(f"Párrafo {i} " + "palabra " * 80 for i in range(6))
    cs = chunk_page(text, source="S", page=7, version="v0", language="es", size_words=200)
    assert len(cs) > 1 and all(c.page == 7 for c in cs)
    assert all(len(c.text.split()) <= 260 for c in cs)


def test_chunk_ids_stable():
    a = chunk_page("hola " * 50, source="S", page=1, version="v0", language="es")
    b = chunk_page("hola " * 50, source="S", page=1, version="v0", language="es")
    assert [c.id for c in a] == [c.id for c in b]


def test_tokenize_strips_accents():
    assert tokenize("Ménière VPPB") == ["meniere", "vppb"]


def test_rrf_prefers_items_in_both_lists():
    a, b, c = (Hit(mk(x), 1) for x in "abc")
    out = rrf([[a, b], [c, b]])
    assert out[0].chunk.id == "b"


def test_store_upsert_idempotent_and_search():
    s = LocalStore(FakeEmbedder())
    cs = [mk("1", "maniobra de Epley posterior " * 5), mk("2", "dieta baja en sal " * 5)] + filler()
    s.upsert(cs)
    s.upsert(cs)
    assert len(s.chunks) == 8
    assert s.search_keyword("Epley", 1)[0].chunk.id == "1"


def test_store_save_load(tmp_path):
    s = LocalStore(FakeEmbedder())
    s.upsert([mk("1", "Epley " * 20)] + filler())
    s.save(tmp_path)
    t = LocalStore.load(tmp_path, FakeEmbedder())
    assert t.chunks == s.chunks and t.search_keyword("epley", 1)


def test_generator_cites_and_abstains():
    g = ExtractiveGenerator(max_passages=1)
    a = g.generate("q", [Hit(mk("1", page=9), 1.0)])
    assert a.grounded and "p. 9" in a.text and "profesional" in a.text
    n = g.generate("q", [])
    assert not n.grounded and "No hay evidencia" in n.text


def test_agent_abstains_below_threshold_and_answers_above():
    s = LocalStore(FakeEmbedder())
    s.upsert([mk("1", "Epley maniobra " * 10)] + filler())
    r = HybridRetriever(s, mode="bm25")
    g = ExtractiveGenerator()
    ans, tr = Agent(r, NoReranker(), g, min_score=0.0).ask("Epley")
    assert ans.grounded and tr.steps[0]["sufficient"]
    ans, tr = Agent(r, NoReranker(), g, min_score=99.0).ask("Epley")
    assert not ans.grounded


def test_sentences_trim_partial_edges_and_header():
    from otorag.generation.extractive import sentences
    t = ("de la prueba anterior. La maniobra de Epley trata el canal posterior. "
         "Guía de práctica clínica de diagnóstico y tratamiento del VPPB para la Comisión de Otoneurología 21 "
         "Se repite a las 24 horas. Y luego el paciente se incorpora sin")
    s = sentences(t)
    assert s[0].startswith("La maniobra") and s[-1].endswith("24 horas.")
    assert all("Comisión" not in x for x in s)


def test_key_sentence_picks_best_overlap():
    from otorag.generation.extractive import key_sentence
    s = ["La dieta baja en sal ayuda.", "La maniobra de Epley trata el canal posterior."]
    assert key_sentence("¿Qué es la maniobra de Epley?", s) == s[1]
    assert key_sentence("zzz qqq", s) == ""


def test_meta_generator_abstains_degrades_and_synthesizes(monkeypatch):
    from otorag.generation import llm
    from otorag.generation.extractive import ExtractiveGenerator
    from otorag.types import Chunk, Hit

    hit = Hit(Chunk("c1", "El tratamiento es la maniobra de Epley.", "Guía", 1, "v0", "es"), 1.0)
    gen = llm.MetaGenerator(ExtractiveGenerator(), model="m", base_url="u", max_tokens=1, timeout_s=1)

    monkeypatch.setattr(llm, "chat", lambda *a, **k: "SIN_EVIDENCIA")
    assert gen.generate("q", [hit]).grounded is False

    def boom(*a, **k):
        raise OSError("sin red")
    monkeypatch.setattr(llm, "chat", boom)
    a = gen.generate("q", [hit])
    assert a.grounded and a.summary == "" and a.citations

    monkeypatch.setattr(llm, "chat", lambda *a, **k: "Se usa Epley [1].")
    a = gen.generate("q", [hit])
    assert a.summary == "Se usa Epley [1]." and "Pasajes citados" in a.text
