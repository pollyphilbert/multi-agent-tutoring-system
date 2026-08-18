from pipeline.chunking import get_chunks
from pipeline.embedding import embed_chunks
from pipeline.database import store_chunks

# parse and chunk the document
def store_document(file_path):
    chunks = get_chunks(file_path)
    print(f"Got {len(chunks)} chunks")

    # embed each chunk
    embedded_chunks = embed_chunks(chunks)

    first = embedded_chunks[0]
    print(f"\nFirst chunk:")
    print(f"  Headings: {first['headings']}")
    print(f"  Content:  {first['content'][:100]}")
    print(f"  Vector:   {len(first['embedding'])}")

    store_chunks(embedded_chunks)

