from pipeline.query import query_chunks

def retrieve(question: str, doc_id, top_k: int = 5) -> list[dict]:
    """
    Clean interface for agents to retrieve relevant chunks.
    
    Args:
        question: The question to retrieve chunks for
        top_k: Number of chunks to return (default 3)
    
    Returns:
        List of dicts with keys: headings, text, score
    """
    results = query_chunks(question, doc_id, top_k=top_k)
    return[
        {
            "headings": list(headings) if headings else [],
            "text": text,
            "score": round(float(score), 3)
        }
        for text, headings, score in results
    ]

def format_for_prompt(results: list[dict]) -> str:
    """
    Formats retrieved chunks into a string ready to inject into an LLM prompt.
    (for teaching and hint agents)
    """
    if not results:
        return "Keine relevanten Inhalte gefunden."
    
    parts = []
    for i, chunk in enumerate(results):
        heading = " > ".join(chunk["headings"]) if chunk["headings"] else "Kein Abschnitt"
        parts.append(f"[{i+1}] {heading}\n{chunk['text']}")
    
    return "\n\n".join(parts)