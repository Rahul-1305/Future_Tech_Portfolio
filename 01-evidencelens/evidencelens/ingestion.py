"""Bounded document extraction with page / heading provenance."""
import re,io,zipfile
from pathlib import PurePath
from pypdf import PdfReader
from docx import Document
from .storage import StoreError

MAX_UPLOAD=8*1024*1024
MAX_TEXT=350_000
MAX_PAGES=120
SUPPORTED={".pdf",".docx",".txt",".md"}

def clean(text):
    return re.sub(r"\s+"," ",text.replace("\x00"," ")).strip()

def safe_name(filename):
    return filename.replace("\\","/").split("/")[-1].strip()[:200] or "document"

def parse_markdown(text):
    sections=[];heading="Overview";buf=[]
    for line in text.splitlines():
        match=re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$",line)
        if match:
            if clean("\n".join(buf)):sections.append({"heading":heading,"page":None,"text":clean("\n".join(buf))})
            heading=clean(match.group(1))[:180];buf=[]
        else:buf.append(line)
    if clean("\n".join(buf)):sections.append({"heading":heading,"page":None,"text":clean("\n".join(buf))})
    return sections

def validate_sections(sections):
    sections=[{**s,"text":clean(s["text"])} for s in sections if clean(s["text"])]
    if sum(len(s["text"]) for s in sections)<20:raise StoreError("No extractable text found (scanned PDFs may need OCR).",422)
    if sum(len(s["text"]) for s in sections)>MAX_TEXT:raise StoreError("Document exceeds 350,000 extractable characters.",413)
    return sections

def extract_file(filename,raw):
    name=safe_name(filename)
    suffix=PurePath(name).suffix.lower()
    if suffix not in SUPPORTED:raise StoreError("Supported formats: PDF, DOCX, TXT and Markdown.",415)
    if not raw or len(raw)>MAX_UPLOAD:raise StoreError("File must be nonempty and at most 8 MiB.",413)
    warnings=[]
    try:
        if suffix==".pdf":
            if not raw.startswith(b"%PDF-"):raise StoreError("Invalid PDF signature.",422)
            reader=PdfReader(io.BytesIO(raw),strict=False)
            if reader.is_encrypted:raise StoreError("Password-protected PDFs are not supported.",422)
            if len(reader.pages)>MAX_PAGES:raise StoreError("PDF exceeds 120 pages.",413)
            sections=[]
            for i,page in enumerate(reader.pages,1):
                # Bound decompressed page content before text parsing.
                contents=page.get_contents()
                if contents is not None and len(contents.get_data())>12*1024*1024:raise StoreError("PDF page content exceeds safety limit.",413)
                text=clean(page.extract_text() or "")
                if text:sections.append({"heading":f"Page {i}","page":i,"text":text})
                else:warnings.append(f"Page {i}: no selectable text.")
        elif suffix==".docx":
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                entries=z.infolist()
                if len(entries)>1000 or sum(x.file_size for x in entries)>30*1024*1024:raise StoreError("DOCX expanded content exceeds safety limit.",413)
                if any(x.flag_bits&1 for x in entries):raise StoreError("Encrypted DOCX files are unsupported.",422)
            doc=Document(io.BytesIO(raw));sections=[];heading="Overview";buf=[]
            for p in doc.paragraphs:
                text=clean(p.text)
                if p.style and p.style.name.lower().startswith("heading"):
                    if buf:sections.append({"heading":heading,"page":None,"text":clean(" ".join(buf))});buf=[]
                    heading=text[:180] or "Section"
                elif text:buf.append(text)
            if buf:sections.append({"heading":heading,"page":None,"text":clean(" ".join(buf))})
            for i,table in enumerate(doc.tables,1):
                text="\n".join(" | ".join(clean(c.text) for c in row.cells) for row in table.rows)
                if clean(text):sections.append({"heading":f"Table {i}","page":None,"text":clean(text)})
        else:
            text=raw.decode("utf-8-sig")
            sections=parse_markdown(text) if suffix==".md" else [{"heading":"Overview","page":None,"text":clean(text)}]
    except StoreError:raise
    except Exception as exc:raise StoreError("Unable to extract this file. Check that it is valid and not encrypted.",422) from exc
    return {"filename":name,"kind":suffix[1:],"title":PurePath(name).stem[:160],"sections":validate_sections(sections),"warnings":warnings}

def text_document(title,text):
    return {"filename":title+".md","kind":"text","title":title,"sections":validate_sections(parse_markdown(text)),"warnings":[]}

def chunk_sections(sections,size=140,overlap=25):
    parts=[]
    for sec in sections:
        words=sec["text"].split()
        for start in range(0,len(words),size-overlap):
            part=" ".join(words[start:start+size])
            if part:parts.append({"heading":sec["heading"],"page":sec["page"],"body":part})
            if start+size>=len(words):break
    return parts
def index_extracted(store,cid,document,replace_id=None):
    chunks=chunk_sections(document["sections"])
    result=store.index(cid,document["title"],document["filename"],document["kind"],document["sections"],chunks,replace_id)
    return {**result,"warnings":document["warnings"]}
