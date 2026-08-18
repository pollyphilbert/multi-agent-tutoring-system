from pipeline.database import cur


def get_topics(doc_id) -> str:
    cur.execute("""
        SELECT text FROM chunks
        WHERE document_id = %s
        AND heading_path @> ARRAY['Inhaltsverzeichnis']
    """, (doc_id,))
    result = cur.fetchone()
    
    if not result:
        return "Keine Themen gefunden."
    
    print("\nThemen im Kursmaterial:\n")

    return result[0]

