"""Comprueba que cada pregunta respondible tenga evidencia en el corpus indexado.
Una pregunta sin ninguna página que cumpla fuente+término no mide recuperación: está mal escrita."""
import json

from otorag.config import load_settings, path
from otorag.evaluation.run import _hit
from otorag.types import Chunk


def main() -> None:
    chunks = [Chunk(**json.loads(l)) for l in open(path("index") / load_settings()["index_version"] / "chunks.jsonl", encoding="utf-8")]
    qs = [json.loads(l) for l in open(path("eval"), encoding="utf-8") if l.strip()]
    bad = [q["id"] for q in qs if q["answerable"] and not any(_hit(c, q) for c in chunks)]
    print(f"{len(qs)} preguntas ({sum(q['answerable'] for q in qs)} respondibles). Sin evidencia en el corpus: {bad or 'ninguna'}")


if __name__ == "__main__":
    main()
