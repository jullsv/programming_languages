import os
import re
import sqlite3
import sys
from contextlib import closing
from html import escape
from io import BytesIO
from pathlib import Path
from string.templatelib import Template
from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from xhtml2pdf import pisa
from xhtml2pdf.config.resources import ResourceAccessPolicy
if sys.version_info[:2] != (3, 15):
    raise RuntimeError("Python 3.15 required")
app = FastAPI()
BASE = Path(__file__).resolve().parent
DB = BASE / "templates.db"
app.mount("/static", StaticFiles(directory=BASE / "static", check_dir=False), name="static")
FONT_DIR = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts"
FONT_FILES = ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf")
if sys.platform != "win32":
    FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
    FONT_FILES = ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans-Oblique.ttf", "DejaVuSans-BoldOblique.ttf")

def query(sql, params=()):
    with closing(sqlite3.connect(DB)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(sql, params).fetchall()
        conn.commit()
        return [dict(row) for row in rows]
query("CREATE TABLE IF NOT EXISTS templates (id INTEGER PRIMARY KEY, name TEXT NOT NULL, html TEXT NOT NULL)")

def one(rows):
    if not rows:
        raise HTTPException(404, "Template not found")
    return rows[0]
def fields(data):
    if not data.get("name", "").strip() or "html" not in data:
        raise HTTPException(422, "Name and HTML required")
    return data["name"], data["html"]

def substitute(source, values):
    template = t""
    for i, part in enumerate(re.split(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}", source)):
        if i % 2:
            template += t"{values.get(part, '{' + part + '}')}"
        else:
            template += Template(part)
    return "".join(p if isinstance(p, str) else escape(str(p.value)) for p in template)

def font_link(uri, rel):
    if uri in FONT_FILES and (FONT_DIR / uri).is_file():
        return str(FONT_DIR / uri)
    raise ValueError("Unsupported resource")
def pdf_html(body):
    css = "body, h1, h2, h3, p, li {font-family: DocFont;} .ql-align-center{text-align:center} .ql-align-right{text-align:right} .ql-align-justify{text-align:justify}"
    for file, weight, style in zip(FONT_FILES, ("normal", "bold", "normal", "bold"), ("normal", "normal", "italic", "italic")):
        css += f"@font-face {{font-family: DocFont; src:url('{file}'); font-weight:{weight}; font-style:{style};}}"
    return "<html><head><meta charset='utf-8'><style>" + css + "</style></head><body>" + body + "</body></html>"

@app.get("/")
def index():
    return FileResponse(BASE / "index.html")

@app.get("/templates")
def templates():
    return query("SELECT id, name FROM templates ORDER BY id")

@app.post("/templates", status_code=201)
def create(data: dict[str, str]):
    return one(query("INSERT INTO templates(name, html) VALUES (?, ?) RETURNING *", fields(data)))

@app.get("/templates/{id}")
def get_template(id: int):
    return one(query("SELECT * FROM templates WHERE id = ?", (id,)))

@app.put("/templates/{id}")
def update(id: int, data: dict[str, str]):
    return one(query("UPDATE templates SET name = ?, html = ? WHERE id = ? RETURNING *", (*fields(data), id)))

@app.delete("/templates/{id}")
def delete(id: int):
    return one(query("DELETE FROM templates WHERE id = ? RETURNING id", (id,)))

@app.get("/preview/{id}", response_class=HTMLResponse)
def preview(id: int, request: Request, values: dict | None = Body(default=None)):
    html = substitute(get_template(id)["html"], values if values is not None else dict(request.query_params))
    return HTMLResponse(html, headers={"Content-Security-Policy": "sandbox; default-src 'none'; style-src 'unsafe-inline'"})

@app.post("/render/{id}")
def render(id: int, values: dict):
    html = substitute(get_template(id)["html"], values)
    pdf = BytesIO()
    result = pisa.CreatePDF(pdf_html(html), dest=pdf, encoding="utf-8", link_callback=font_link, resource_policy=ResourceAccessPolicy(base_dir=BASE, extra_roots=(FONT_DIR,), allow_remote=False))
    if result.err:
        raise HTTPException(500, "PDF generation failed")
    return Response(pdf.getvalue(), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="document-{id}.pdf"'})
