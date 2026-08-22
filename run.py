from __future__ import annotations

import asyncio
from pathlib import Path
import platform
import threading
import time
import webbrowser

from flask import Flask, jsonify, render_template, request

from localops.engine import LocalEngine
from localops.state import IncomingEvent, WorkState
from localops.tray import start_tray

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "models" / "qwen2.5-1.5b-instruct-q4_k_m.gguf"

app = Flask(__name__, template_folder=str(ROOT / "templates"))
state = WorkState()
engine = LocalEngine(MODEL)

DEFAULT_ALLOWLIST = {
    "outlook", "microsoft teams", "teams", "slack", "whatsapp",
    "chrome", "edge", "firefox"
}

watcher = None


def process_event(event: IncomingEvent):
    if not state.add_event(event):
        return
    payload = {
        "event_id": event.event_id,
        "source_app": event.source_app,
        "title": event.title,
        "body": event.body,
        "timestamp": event.timestamp,
    }
    result = engine.analyze(payload)
    state.upsert_work_item(result)


def start_windows_watcher():
    global watcher
    if platform.system().lower() != "windows":
        return

    from localops.windows_listener import WindowsNotificationWatcher

    watcher = WindowsNotificationWatcher(process_event, DEFAULT_ALLOWLIST)

    async def runner():
        allowed = await watcher.request_access()
        if not allowed:
            print("Windows notification access was not granted.")
            return
        print("Windows notification listener active.")
        await watcher.run()

    def thread_main():
        asyncio.run(runner())

    threading.Thread(target=thread_main, daemon=True).start()


@app.get("/")
def index():
    return render_template(
        "index.html",
        model_ready=engine.model_ready(),
        platform_name=platform.system(),
    )


@app.get("/api/state")
def api_state():
    items = state.work_items()
    return jsonify({
        "ok": True,
        "model_ready": engine.model_ready(),
        "platform": platform.system(),
        "work_items": items,
        "events": state.recent_events(25),
        "stats": {
            "events": len(state.recent_events(300)),
            "work_items": len(items),
            "urgent_high": sum(1 for x in items if x.get("priority") in {"P0", "P1"}),
        },
    })


@app.post("/api/demo-event")
def demo_event():
    data = request.get_json(silent=True) or {}
    event = IncomingEvent(
        source_app=str(data.get("source_app", "Demo")),
        title=str(data.get("title", "")),
        body=str(data.get("body", "")),
        timestamp=time.time(),
        event_id=f"demo:{time.time_ns()}",
    )
    process_event(event)
    return jsonify({"ok": True})


@app.post("/api/clear")
def clear():
    global state
    state = WorkState()
    return jsonify({"ok": True})


def shutdown():
    if watcher is not None:
        watcher.stop()


if __name__ == "__main__":
    start_windows_watcher()
    url = "http://127.0.0.1:7860"
    start_tray(url, shutdown)

    def opener():
        time.sleep(1.0)
        webbrowser.open(url)

    threading.Thread(target=opener, daemon=True).start()

    app.run(host="127.0.0.1", port=7860, debug=False, threaded=True)
