"""Compare embedding models on a public French/English test, with OptiStore's own chunking.

The texts come from Belebele (Meta, licence CC BY-SA 4.0): the same passages and questions
exist in both languages. Half of the documents are in French, half in English, like a real
company folder. Every question is asked twice: in the language of its document, then in the
other one.

Usage: python extras/compare_models.py [model] [chunk size]
Without arguments it tests four models with chunks of 500 characters.
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
from huggingface_hub import hf_hub_download

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "reference" / "src"))

from optistore.search.chunking import chunk_text
from optistore.search.embeddings import SentenceTransformerEmbedder

MODELS = [
    "sentence-transformers/all-MiniLM-L6-v2",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    "intfloat/multilingual-e5-small",
    "ibm-granite/granite-embedding-107m-multilingual",
]
OTHER = {"en": "fr", "fr": "en"}
PASSAGES = 360
PASSAGES_PER_DOCUMENT = 4


def load(language: str) -> dict:
    path = hf_hub_download("facebook/belebele", f"data/{language}.jsonl", repo_type="dataset")
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in lines if line]
    return {row["link"]: row for row in rows if row["question_number"] == 1}


def main(model: str, chunk_size: int) -> None:
    source = {"en": load("eng_Latn"), "fr": load("fra_Latn")}
    links = [link for link in source["en"] if link in source["fr"]][:PASSAGES]
    groups = [links[i : i + PASSAGES_PER_DOCUMENT] for i in range(0, len(links), PASSAGES_PER_DOCUMENT)]
    languages = ["en" if number % 2 else "fr" for number in range(len(groups))]

    chunks, owners = [], []
    for number, (language, group) in enumerate(zip(languages, groups, strict=True)):
        text = "\n\n".join(source[language][link]["flores_passage"] for link in group)
        for chunk in chunk_text(text, chunk_size, overlap=chunk_size // 5):
            chunks.append(chunk.text)
            owners.append(number)

    embedder = SentenceTransformerEmbedder(model)
    started = time.perf_counter()
    vectors = embedder.embed_passages(chunks)
    speed = (time.perf_counter() - started) / len(chunks) * 1000

    results = []
    for ask_in in (lambda language: language, OTHER.get):
        ranks = []
        for number, (language, group) in enumerate(zip(languages, groups, strict=True)):
            for link in group:
                question = source[ask_in(language)][link]["question"]
                scores = np.full(len(groups), -1.0)
                np.maximum.at(scores, owners, vectors @ embedder.embed_query(question)[0])
                ranks.append(1 + int((scores > scores[number]).sum()))
        first = np.mean([rank == 1 for rank in ranks])
        top5 = np.mean([rank <= 5 for rank in ranks])
        results.append(f"first {first:4.0%}, in the top 5 {top5:4.0%}")
    print(
        f"{model.split('/')[1]:<38} chunks of {chunk_size:>4}: same language {results[0]}"
        f" | other language {results[1]} | {speed:.0f} ms per chunk",
        flush=True,
    )


if __name__ == "__main__":
    size = int(sys.argv[2]) if len(sys.argv) > 2 else 500
    for name in sys.argv[1:2] or MODELS:
        main(name, size)
