import os, zipfile
from docx import Document
from docx.text.paragraph import Paragraph
from docx.table import Table
from docx.oxml.ns import qn

SRC = r"C:/Users/admin/WorkBuddy/AYES/formpilot/图文强FormPilot招标书——达特茅斯.docx"
OUTDIR = r"C:/Users/admin/WorkBuddy/AYES/formpilot"
base = os.path.splitext(os.path.basename(SRC))[0]
MD = os.path.join(OUTDIR, base + ".md")
IMG_DIR = os.path.join(OUTDIR, base + "_images")
os.makedirs(IMG_DIR, exist_ok=True)

doc = Document(SRC)

# style_id -> markdown heading prefix (verified GUIDs from this docx template)
HEADING = {
    "acbfdd8b-e11b-4d36-88ff-6049b138f862": "#",
    "71e7dc79-1ff7-45e8-997d-0ebda3762b91": "##",
}

# rId -> target media path
rel_map = {rid: rel.target_ref for rid, rel in doc.part.rels.items()}

# read all media bytes from the docx package
z = zipfile.ZipFile(SRC)
media = {n: z.read(n) for n in z.namelist() if n.startswith("word/media/")}

_extracted = set()

def para_text(para):
    # merge consecutive runs that share the same bold/italic style
    segs = []
    cur_b = cur_i = None
    buf = ""

    def flush():
        nonlocal buf, cur_b, cur_i
        if not buf:
            return
        t = buf
        if cur_b and cur_i:
            t = f"***{t}***"
        elif cur_b:
            t = f"**{t}**"
        elif cur_i:
            t = f"*{t}*"
        segs.append(t)
        buf = ""

    for r in para.runs:
        t = r.text
        if not t:
            continue
        b, i = bool(r.bold), bool(r.italic)
        if (b, i) != (cur_b, cur_i) and buf:
            flush()
            cur_b, cur_i = b, i
        buf += t
    flush()
    return "".join(segs)

def extract_images(para):
    out = []
    blips = para._p.findall(".//" + qn("a:blip"))
    for blip in blips:
        rid = blip.get(qn("r:embed"))
        if not rid or rid not in rel_map:
            continue
        target = rel_map[rid]                      # e.g. "media/image3.png"
        mname = "word/" + target.lstrip("/") if not target.startswith("word/") else target
        key = "word/media/" + os.path.basename(target)
        if key not in media:
            continue
        fname = os.path.basename(target)
        if fname not in _extracted:
            with open(os.path.join(IMG_DIR, fname), "wb") as f:
                f.write(media[key])
            _extracted.add(fname)
        out.append(f"![{os.path.splitext(fname)[0]}]({base}_images/{fname})")
    return out

lines = []
body = doc.element.body
for child in body.iterchildren():
    if child.tag == qn("w:p"):
        para = Paragraph(child, doc)
        sid = para.style.style_id if para.style else None
        lvl = HEADING.get(sid)
        if lvl:
            htxt = para_text(para).strip()
            if htxt:                       # skip blank paragraphs styled as headings
                lines.append(f"{lvl} {htxt}")
                lines.append("")
        else:
            txt = para_text(para)
            imgs = extract_images(para)
            if txt.strip():
                lines.append(txt)
            for im in imgs:
                lines.append(im)
            if txt.strip() or imgs:
                lines.append("")
    elif child.tag == qn("w:tbl"):
        tbl = Table(child, doc)
        rows = tbl.rows
        if rows:
            hdr = [c.text.strip().replace("\n", " ") for c in rows[0].cells]
            lines.append("| " + " | ".join(hdr) + " |")
            lines.append("| " + " | ".join(["---"] * len(hdr)) + " |")
            for r in rows[1:]:
                cells = [c.text.strip().replace("\n", " ") for c in r.cells]
                lines.append("| " + " | ".join(cells) + " |")
            lines.append("")

with open(MD, "w", encoding="utf-8") as f:
    f.write("\n".join(lines).rstrip() + "\n")

print("MD ->", MD)
print("images ->", IMG_DIR, "count:", len(_extracted), sorted(_extracted))
print("lines:", len(lines))
