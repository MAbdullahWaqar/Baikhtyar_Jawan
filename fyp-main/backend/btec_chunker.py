import os
import re
import json
from pypdf import PdfReader

PDF_DIR = "/Users/muhammadabdullahwaqar/Documents/Projects/FYP/Datasets"
PDF_FILES = [
    {
        "filename": "BF033605-BTEC-L1-and-L2-Vehicle-Technology-Issue-3.pdf",
        "default_level": "Intermediate",
        "source_name": "BTEC-L1-L2-Vehicle-Technology"
    },
    {
        "filename": "btec-int-l3-vehicle-technology-motorsports-spec.pdf",
        "default_level": "Advanced",
        "source_name": "BTEC-L3-Vehicle-Technology-Motorsport"
    }
]

OUTPUT_FILE = os.path.join(PDF_DIR, "Cleaned_Dataset_FYP", "10_BTEC_Curriculum_Chunks.json")

BOILERPLATE_PATTERNS = [
    r"Pearson BTEC.*?(?:Specification|Issue \d+)",
    r"Edexcel.*?(?:Limited|Specification)",
    r"BTEC Firsts in Vehicle Technology.*?",
    r"BTEC International in Vehicle Technology.*?",
    r"Publications Code\s+[A-Z0-9]+",
    r"All the material in this publication is copyright",
    r"© Pearson Education Limited \d{4}",
    r"DRAFT\s+v\d+",
    r"^\s*\d+\s*$",
]

def clean_page_text(text: str) -> str:
    lines = text.split("\n")
    cleaned_lines = []
    for line in lines:
        l = line.strip()
        if not l:
            continue
        is_boilerplate = False
        for bp in BOILERPLATE_PATTERNS:
            if re.search(bp, l, re.IGNORECASE):
                is_boilerplate = True
                break
        if not is_boilerplate:
            cleaned_lines.append(l)
    return "\n".join(cleaned_lines)

def split_into_chunks(text: str, max_chars=1800, overlap=200):
    paragraphs = text.split("\n\n")
    chunks = []
    current_chunk = []
    current_len = 0

    for para in paragraphs:
        p_len = len(para)
        if current_len + p_len > max_chars and current_chunk:
            combined = "\n\n".join(current_chunk)
            chunks.append(combined)
            if len(combined) > overlap:
                overlap_text = combined[-overlap:]
                current_chunk = [overlap_text, para]
                current_len = len(overlap_text) + p_len
            else:
                current_chunk = [para]
                current_len = p_len
        else:
            current_chunk.append(para)
            current_len += p_len + 2

    if current_chunk:
        chunks.append("\n\n".join(current_chunk))

    return [c.strip() for c in chunks if len(c.strip()) > 100]

def process_pdf(pdf_info):
    filepath = os.path.join(PDF_DIR, pdf_info["filename"])
    if not os.path.exists(filepath):
        print(f"Error: File not found: {filepath}")
        return []

    reader = PdfReader(filepath)
    total_pages = len(reader.pages)
    print(f"Processing {pdf_info['filename']} ({total_pages} pages)...")

    full_text_by_page = []
    for i, page in enumerate(reader.pages):
        raw = page.extract_text() or ""
        cleaned = clean_page_text(raw)
        if cleaned:
            full_text_by_page.append({"page": i + 1, "text": cleaned})

    unit_regex = re.compile(r"(?:^|\n)(Unit\s+\d+:\s*([^\n]+))", re.IGNORECASE)
    
    units = []
    current_unit = {
        "title": "General Introduction and Guidance",
        "unit_number": "General",
        "level": pdf_info["default_level"],
        "pages": [],
        "text": []
    }

    for p in full_text_by_page:
        m = unit_regex.search(p["text"])
        if m:
            if current_unit["text"]:
                units.append(current_unit)
            full_title = m.group(1).strip()
            unit_name = m.group(2).strip()
            u_num_match = re.search(r"Unit\s+(\d+)", full_title, re.IGNORECASE)
            u_num = f"Unit {u_num_match.group(1)}" if u_num_match else "Unit"
            
            level = pdf_info["default_level"]
            if "Level 1" in p["text"] or "L1" in p["text"]:
                level = "Beginner"
            elif "Level 3" in p["text"] or "L3" in p["text"]:
                level = "Advanced"

            current_unit = {
                "title": f"{u_num}: {unit_name}",
                "unit_number": u_num,
                "level": level,
                "pages": [p["page"]],
                "text": [p["text"]]
            }
        else:
            current_unit["pages"].append(p["page"])
            current_unit["text"].append(p["text"])

    if current_unit["text"]:
        units.append(current_unit)

    chunks = []
    for u in units:
        unit_full_text = "\n\n".join(u["text"])
        unit_chunks = split_into_chunks(unit_full_text)
        total_in_unit = len(unit_chunks)
        
        for idx, ch in enumerate(unit_chunks, 1):
            chunks.append({
                "chunk_data": ch,
                "chunk_language": "en",
                "chunk_topic": u["title"],
                "unit_number": u["unit_number"],
                "level": u["level"],
                "subgroup_id": idx,
                "subgroup_total": total_in_unit,
                "source": pdf_info["filename"]
            })

    print(f"Extracted {len(units)} units, generated {len(chunks)} chunks from {pdf_info['filename']}")
    return chunks

def main():
    all_chunks = []
    for p_info in PDF_FILES:
        chunks = process_pdf(p_info)
        all_chunks.extend(chunks)

    print(f"\nTotal combined BTEC chunks generated: {len(all_chunks)}")
    
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(all_chunks, f, indent=2, ensure_ascii=False)

    print(f"Successfully saved to: {OUTPUT_FILE}")

    local_output = os.path.join(os.path.dirname(__file__), "10_BTEC_Curriculum_Chunks.json")
    with open(local_output, "w", encoding="utf-8") as f:
        json.dump(all_chunks, f, indent=2, ensure_ascii=False)
    print(f"Local copy saved to: {local_output}")

if __name__ == "__main__":
    main()
