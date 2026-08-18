from sentence_transformers import CrossEncoder
import os

os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_DATASETS_OFFLINE"] = "1"
os.environ["HF_HUB_OFFLINE"] = "1"

model = CrossEncoder("cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")

def rerank(question: str, candidates: list) -> list:
    pairs = []
    for text, headings, distance in candidates:
        heading_str = " > ".join(headings) if headings else ""
        enriched = f"{heading_str}\n{text}" if heading_str else text
        pairs.append((question, enriched))
    
    scores = model.predict(pairs)
    ranked = sorted(
        zip(candidates, scores),
        key=lambda x: x[1],
        reverse=True
    )
    return [(text, headings, score) for (text, headings, _), score in ranked]