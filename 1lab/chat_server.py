import os
import sys
import json
import asyncio
from pathlib import Path
from urllib.request import Request, urlopen
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

if sys.version_info[:2] != (3, 15):
    raise RuntimeError("Python 3.15 required")

app = FastAPI()

API_KEY = os.getenv("TOKENHARBOR_API_KEY")
API_URL = "https://tokenharbor.ai/v1/chat/completions"
MODEL = "deepseek-v4.1-flash:free"
MCP_URL = "http://127.0.0.1:9001/mcp"
BASE_DIR = Path(__file__).resolve().parent


def post_json(url, data, headers=None):
    request = Request(
        url,
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json", **(headers or {})},
        method="POST"
    )

    with urlopen(request, timeout=120) as response:
        body = response.read()
        return json.loads(body) if body else None


def ask_llm(messages, tools=None):
    if not API_KEY:
        raise RuntimeError("TOKENHARBOR_API_KEY is not set")

    data = {
        "model": MODEL,
        "messages": messages,
        "stream": False
    }

    if tools:
        data["tools"] = tools
        data["tool_choice"] = "auto"

    response = post_json(
        API_URL,
        data,
        {"Authorization": f"Bearer {API_KEY}"}
    )

    return response["choices"][0]["message"]
def mcp_request(method, params=None, notification=False):
    data = {
        "jsonrpc": "2.0",
        "method": method,
        "params": params or {}
    }

    if not notification:
        data["id"] = str(uuid4())

    response = post_json(
        MCP_URL,
        data,
        {
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": "2025-11-25"
        }
    )

    if response and "error" in response:
        raise RuntimeError(response["error"])

    return response["result"] if response else None


def init_mcp():
    mcp_request("initialize", {
        "protocolVersion": "2025-11-25",
        "capabilities": {},
        "clientInfo": {
            "name": "local-chat",
            "version": "1.0"
        }
    })

    mcp_request("notifications/initialized", notification=True)


def get_tools():
    result = mcp_request("tools/list")

    return [
        {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["inputSchema"]
            }
        }
        for tool in result["tools"]
    ]
def call_tool(tool_call):
    function = tool_call["function"]
    arguments = json.loads(function["arguments"])

    return mcp_request("tools/call", {
        "name": function["name"],
        "arguments": arguments
    })
def chat(messages, tools):
    for _ in range(10):
        answer = ask_llm(messages, tools)
        messages.append(answer)
        calls = answer.get("tool_calls") or []
        if not calls:
            return answer["content"]

        for call in calls:
            result = call_tool(call)

            messages.append({
                "role": "tool",
                "tool_call_id": call["id"],
                "content": json.dumps(result, ensure_ascii=False)
            })

    raise RuntimeError("Tool call limit exceeded")
@app.get("/")
def index():
    return FileResponse(BASE_DIR / "index.html")

@app.websocket("/ws")
async def websocket(ws: WebSocket):
    await ws.accept()
    messages = []
    try:
        await asyncio.to_thread(init_mcp)
        tools = await asyncio.to_thread(get_tools)
        while True:
            messages.append({"role": "user", "content": await ws.receive_text()})
            await ws.send_text(await asyncio.to_thread(chat, messages, tools))
    except WebSocketDisconnect:
        pass
