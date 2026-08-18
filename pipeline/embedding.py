import ollama
import os

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "768"))

def get_embedding(text: str) -> list[float]:
    # skip empty chunks
    if not text or not text.strip():
        return [0.0] * EMBEDDING_DIM
    
    text = text[:8000]
    response = ollama.embed(model=EMBEDDING_MODEL, input=text)

    # safety check
    if not response['embeddings'] or len(response['embeddings']) == 0:
        print(f"  Warning: empty embedding returned, using zeros")
        return [0.0] * EMBEDDING_DIM
    
    return response['embeddings'][0]

def embed_chunks(chunks: list[dict]) -> list[dict]:
    print(f"Embedding {len(chunks)} chunks...")
    for i, chunk in enumerate(chunks):
        chunk["embedding"] = get_embedding(chunk["content"])
        print(f"  {i+1}/{len(chunks)} embedded")
    return chunks