"""Parse local PDFs -> text -> sections -> corpus/<slug>.json (same schema as fetch_fulltext)."""
import argparse, glob, json, os, re, sys
import fitz  # PyMuPDF
import playbook_common as pc


def slug(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.splitext(os.path.basename(name))[0])[:80]


def ingest_one(path, workdir):
    doc = fitz.open(path)
    text = "\n".join(page.get_text("text") for page in doc)
    doc.close()
    doi = ""
    m = re.search(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", text)
    if m:
        doi = m.group(0).rstrip(".")
    secs = pc.sections_from_text(text)
    if not secs:
        secs = {"other": pc.clean_text(text)[:20000]}
    entry = {"id": "pdf_" + slug(path), "pmid": None, "pmcid": None, "source": "pdf",
             "doi": doi, "reference": os.path.basename(path),
             "fulltext": True, "sections": secs}
    out_path = os.path.join(workdir, "corpus", entry["id"] + ".json")
    pc.write_json(entry, out_path)
    return entry["id"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf-dir", required=True)
    ap.add_argument("--workdir", required=True)
    a = ap.parse_args()
    os.makedirs(os.path.join(a.workdir, "corpus"), exist_ok=True)
    pdfs = sorted(glob.glob(os.path.join(a.pdf_dir, "*.pdf")))
    ids = [ingest_one(p, a.workdir) for p in pdfs]
    print(f"[ingest_pdf] ingested {len(ids)} PDFs", file=sys.stderr)
    print(json.dumps({"ingested": len(ids), "ids": ids}, indent=2))


if __name__ == "__main__":
    main()
