import json
from pathlib import Path
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.pipeline_options import (
    PdfPipelineOptions,
    PictureDescriptionApiOptions,
    AcceleratorOptions,
    AcceleratorDevice,
)
from docling.datamodel.base_models import InputFormat
from docling_core.transforms.chunker.hybrid_chunker import HybridChunker

SKIP_HEADINGS = {"Inhaltsverzeichnis", "Table of Contents", "Contents"} 

def get_toc_chunk(doc, source: str) -> dict | None:                       
    #Build a TOC chunk from Docling's parsed heading structure
    toc_lines = []
    for item in doc.texts:
        if hasattr(item, 'label') and item.label.value == 'section_header':
            level = getattr(item, 'level', 1)
            indent = "  " * (level - 1)
            toc_lines.append(f"{indent}- {item.text}")

    if not toc_lines:
        return None

    return {
        "source": source,
        "headings": ["Inhaltsverzeichnis"],
        "content": "\n".join(toc_lines)
    }

def get_chunks(filepath: str) -> list[dict]:
    cache_path = Path(filepath).with_suffix(".json")
    pipeline_options = PdfPipelineOptions()
    pipeline_options.accelerator_options = AcceleratorOptions(device=AcceleratorDevice.CPU)
    pipeline_options.do_ocr = False
    pipeline_options.do_table_structure = True
    pipeline_options.ocr_options.force_full_page_ocr = False
    pipeline_options.generate_picture_images = True
    pipeline_options.do_picture_classification = True
    pipeline_options.do_picture_description = True
    pipeline_options.do_formula_enrichment = True
    pipeline_options.enable_remote_services = True
    pipeline_options.picture_description_options = PictureDescriptionApiOptions(
        url="http://localhost:11434/v1/chat/completions",
        headers={"Authorization": "Bearer ollama"},
        params={"model": "llava"},
        prompt="Beschreibe dieses Diagramm vollständig auf Deutsch. Liste alle sichtbaren Boxen und Komponenten mit ihrer Beschriftung auf und beschreibe wie sie miteinander verbunden sind.",
        timeout=300,
        picture_area_threshold=0.0,
    )
    converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
        }
    )

    if cache_path.exists():
        print(f"Loading from cache: {cache_path}")
        from docling.datamodel.document import DoclingDocument
        with open(cache_path) as f:
            doc = DoclingDocument.model_validate_json(f.read())
    else:
        print("Converting (this will take a while)...")
        result = converter.convert(filepath)
        doc = result.document
        with open(cache_path, "w") as f:
            f.write(doc.model_dump_json())
        print(f"Saved to cache: {cache_path}")

    table_lookup = {}
    for table in doc.tables:
        table_lookup[table.self_ref] = table.export_to_markdown()

    def get_chunk_text(chunk):
        for item in (chunk.meta.doc_items or []):
            if item.label.value == "table":
                ref = getattr(item, "cref", None) or getattr(item, "self_ref", None)
                if ref and ref in table_lookup:
                    return table_lookup[ref]
        return chunk.text

    chunker = HybridChunker(max_tokens=512)
    raw_chunks = list(chunker.chunk(doc))

    source_name = Path(filepath).name
    chunks = []

    # add TOC chunk first
    toc_chunk = get_toc_chunk(doc, source_name)
    if toc_chunk:
        chunks.append(toc_chunk)

    for chunk in raw_chunks:
        headings = chunk.meta.headings or []

        # skip the messy parsed TOC table chunks
        if any(h in SKIP_HEADINGS for h in headings):
            continue

        chunks.append({
            "source": source_name,
            "headings": headings,
            "content": get_chunk_text(chunk)
        })

    return chunks
