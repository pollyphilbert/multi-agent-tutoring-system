from pathlib import Path

def get_chunks_from_markdown(filepath: str) -> list[dict]:
    text = Path(filepath).read_text(encoding="utf-8")
    
    # split by markdown headings (##)
    sections = text.split("\n## ")
    
    chunks = []
    for section in sections:
        lines = section.strip().split("\n")
        if not lines:
            continue
        
        heading = lines[0].replace("## ", "").strip()
        content = "\n".join(lines[1:]).strip()
        
        # skip empty sections or image-only sections
        if not content or content == "<!-- image -->":
            continue
        
        chunks.append({
            "source": Path(filepath).name,
            "headings": [heading],
            "content": content
        })
    
    return chunks