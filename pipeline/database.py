import os
from dotenv import load_dotenv
import psycopg2
from psycopg2.extras import execute_values
from pathlib import Path



load_dotenv()

conn = psycopg2.connect(
    host=os.getenv("DB_HOST"),
    port=os.getenv("DB_PORT"),
    dbname=os.getenv("DB_NAME"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD")
)
cur = conn.cursor()

#get the document id or create new document if needed 
def get_document(filename, doc_type = None):
    cur.execute("SELECT id FROM documents WHERE filename = %s", (filename,))
    result = cur.fetchone()

    if result:
        return result[0]

    if doc_type is None:
        ext = Path(filename).suffix.lower()
        doc_type = {".pdf": "pdf", ".md": "markdown", ".txt": "txt"}.get(ext, "unknown")
    
    cur.execute("INSERT INTO documents (filename, doc_type) VALUES (%s, %s) RETURNING id", (filename, doc_type))

    conn.commit()
    return cur.fetchone()[0]


def get_all_documents():
    cur.execute("SELECT id, filename FROM documents ORDER BY filename;")
    return cur.fetchall()

def delete_document(doc_id):
    cur.execute("DELETE FROM documents WHERE id = %s", (doc_id,))
    conn.commit()

def store_chunks(chunks):
    for i, chunk in enumerate(chunks):
        #get or create document
        doc_id = get_document(chunk["source"])

        #skip if chunk already exists in this document
        cur.execute(
            "SELECT id FROM chunks WHERE document_id = %s AND heading_path = %s AND text = %s", (doc_id, chunk["headings"], chunk["content"])
        )
        if cur.fetchone():
            continue

        #insert chunk
        cur.execute(
            """
            INSERT INTO chunks(document_id, heading_path, text, chunk_index)
            VALUES (%s, %s, %s, %s)
            RETURNING id        
            """,
            (
                doc_id,
                chunk["headings"],
                chunk["content"],
                i
            )
        )
        chunk_id = cur.fetchone()[0]

        #insert embedding 
        cur.execute(
            "INSERT INTO embeddings (chunk_id, embedding) VALUES (%s, %s)", (chunk_id, chunk["embedding"])
        )

    conn.commit()
    print(f"Stored {len(chunks)} chunks with embeddings")
