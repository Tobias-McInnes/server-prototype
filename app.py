from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
import json

app = FastAPI()

STATE = {"count": 0}
clients: set[WebSocket] = set()

async def broadcast(msg: dict):
    dead = []
    data = json.dumps(msg)
    for ws in clients:
        try:
            await ws.send_text(data)
        except Exception:
            dead.append(ws)
    for ws in dead:
        clients.discard(ws)

@app.get("/", response_class=HTMLResponse)
def home():
    return """
<!doctype html>
<html>
  <head>
    <meta charset="utf-8" />
    <title>Shared Counter</title>
    <style>
      body { font-family: sans-serif; padding: 20px; }
      #count { font-size: 48px; margin: 20px 0; }
      button { font-size: 18px; padding: 10px 16px; }
    </style>
  </head>
  <body>
    <h1>Shared Counter</h1>
    <div id="count">...</div>
    <button id="inc">+1</button>
    <p id="status">Connecting…</p>

    <script>
      const countEl = document.getElementById("count");
      const statusEl = document.getElementById("status");

      // This auto-picks ws:// locally and wss:// on Render
      const scheme = (location.protocol === "https:") ? "wss" : "ws";
      const ws = new WebSocket(`${scheme}://${location.host}/ws`);

      ws.onopen = () => statusEl.textContent = "Connected ✅";
      ws.onclose = () => statusEl.textContent = "Disconnected ❌";
      ws.onerror = () => statusEl.textContent = "WebSocket error ❌";

      ws.onmessage = (event) => {
        const msg = JSON.parse(event.data);
        if (msg.type === "state") countEl.textContent = msg.state.count;
      };

      document.getElementById("inc").onclick = () => {
        ws.send(JSON.stringify({ type: "inc" }));
      };
    </script>
  </body>
</html>
"""

@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    clients.add(ws)
    try:
        await ws.send_text(json.dumps({"type": "state", "state": STATE}))
        while True:
            raw = await ws.receive_text()
            msg = json.loads(raw)

            if msg.get("type") == "inc":
                STATE["count"] += 1
                await broadcast({"type": "state", "state": STATE})

            elif msg.get("type") == "set":
                STATE["count"] = int(msg.get("value", 0))
                await broadcast({"type": "state", "state": STATE})
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)