import ollama
import os
import psycopg2
from dotenv import load_dotenv
import json
from datetime import datetime

try:
    from reranker import rerank
except ModuleNotFoundError:
    from pipeline.reranker import rerank

load_dotenv()

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")

conn = psycopg2.connect(
    host=os.getenv("DB_HOST"),
    port=os.getenv("DB_PORT"),
    dbname=os.getenv("DB_NAME"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD")
)

cur = conn.cursor()


def query_chunks(question: str, doc_id, top_k: int = 3):


    # embed the question
    response = ollama.embed(model=EMBEDDING_MODEL, input=question)
    question_vector = response['embeddings'][0]

    cur.execute("""
        SELECT c.text, c.heading_path, e.embedding <=> %s::vector AS distance
        FROM embeddings e
        JOIN chunks c ON e.chunk_id = c.id
        WHERE c.document_id = %s
        ORDER BY distance ASC
        LIMIT 40
    """, (str(question_vector), doc_id))

    candidates = cur.fetchall()
    reranked = rerank(question, candidates)

    return reranked[:top_k]

# save
def save_results(question, results, filename="test1_results.json"):
    output = {
        "timestamp": datetime.now().isoformat(),
        "question": question,
        "results": [
            {
                "rank": i + 1,
                "headings": list(headings) if headings else [],
                "similarity_score": round(float(score), 3),
                "text": text
            }
            for i, (text, headings, score) in enumerate(results)
        ]
    }
    
    # load existing results if file exists
    try:
        with open(filename, "r") as f:
            all_results = json.load(f)
    except:
        all_results = []
    
    all_results.append(output)
    
    with open(filename, "w") as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)
    
    print(f"Results saved to {filename}")





