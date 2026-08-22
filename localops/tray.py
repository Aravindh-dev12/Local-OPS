from __future__ import annotations

import threading
import webbrowser


def start_tray(open_url: str, on_quit):
    """
    Lightweight tray UI. If pystray is unavailable, the main app still works.
    """
    try:
        import pystray
        from PIL import Image, ImageDraw
    except Exception:
        return None

    image = Image.new("RGB", (64, 64), "black")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((8, 8, 56, 56), radius=12, outline="white", width=4)
    draw.line((20, 33, 30, 43, 46, 22), fill="white", width=5)

    def _open(icon, item):
        webbrowser.open(open_url)

    def _quit(icon, item):
        try:
            on_quit()
        finally:
            icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem("Open Local-OPS", _open, default=True),
        pystray.MenuItem("Quit", _quit),
    )
    icon = pystray.Icon("Local-OPS Pulse", image, "Local-OPS Pulse", menu)
    t = threading.Thread(target=icon.run, daemon=True)
    t.start()
    return icon
