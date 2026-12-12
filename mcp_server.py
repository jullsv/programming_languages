from fastapi import FastAPI, Request, Response
from pathlib import Path
import sys

if sys.version_info[:2] != (3, 15):
    raise RuntimeError("Python 3.15 required")

app = FastAPI()
DOCS = Path(__file__).resolve().parent / "documents"
DOCS.mkdir(exist_ok=True)
def get_path(filename: str) -> Path:
    path = (DOCS / filename).resolve()

    if path.parent != DOCS.resolve() or path.suffix != ".md":
        raise ValueError("Invalid filename")

    return path
def list_files():
    return sorted(
        p.name for p in DOCS.glob("*.md")
        if p.is_file() and not p.is_symlink()
    )

def read_file(filename: str):
    return get_path(filename).read_text(encoding="utf-8")

def create_file(filename: str, content: str):
    with get_path(filename).open("x", encoding="utf-8") as file:
        file.write(content)

    return f"File {filename} created"

TOOLS = [
    {"name": "list_files",
        "description": "Get a list of Markdown files",
        "inputSchema": {"type": "object", "properties": {}}},
    {"name": "read_file",
        "description": "Read a Markdown file",
        "inputSchema": {
            "type": "object",
            "properties": {"filename": {"type": "string"}},
            "required": ["filename"]}},
    {"name": "create_file",
        "description": "Create a new Markdown file",
        "inputSchema": {
            "type": "object",
            "properties": {
                "filename": {"type": "string"},
                "content": {"type": "string"}},
            "required": ["filename", "content"]}}]

FUNCTIONS = {"list_files": list_files, "read_file": read_file,"create_file": create_file}

@app.post("/mcp")
async def mcp(request: Request):
    if request.headers.get("origin"):
        return Response(status_code=403)

    data = await request.json()
    method = data.get("method")
    params = data.get("params", {})
    reply = {"jsonrpc": "2.0", "id": data.get("id")}

    if "id" not in data:
        return Response(status_code=202)

    match method:
        case "initialize":
            result = {
                "protocolVersion": "2025-11-25",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "markdown-mcp", "version": "1.0"}
            }
        case "ping":
            result = {}
        case "tools/list":
            result = {"tools": TOOLS}
        case "tools/call":
            try:
                value = FUNCTIONS[params["name"]](**params.get("arguments", {}))
                text = "\n".join(value) if isinstance(value, list) else str(value)
                result = {"content": [{"type": "text", "text": text}]}
            except (OSError, ValueError, TypeError, KeyError) as error:
                result = {"content": [{"type": "text", "text": str(error)}], "isError": True}
        case _:
            return reply | {"error": {"code": -32601, "message": "Method not found"}}

    return reply | {"result": result}