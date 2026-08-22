from __future__ import annotations

import asyncio
import re
import time
from typing import Callable

from .state import IncomingEvent


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


class WindowsNotificationWatcher:
    """
    Windows notification watcher using UserNotificationListener.

    Windows controls which notifications are exposed. The user must explicitly
    grant access. This class does not scrape private application storage.
    """

    def __init__(self, on_event: Callable[[IncomingEvent], None], allowed_apps: set[str] | None = None):
        self.on_event = on_event
        self.allowed_apps = {x.lower() for x in (allowed_apps or set())}
        self.running = False
        self._seen_ids: set[int] = set()

    async def request_access(self):
        from winrt.windows.ui.notifications.management import (
            UserNotificationListener,
            UserNotificationListenerAccessStatus,
        )

        listener = UserNotificationListener.get_current()
        status = await listener.request_access_async()
        return status == UserNotificationListenerAccessStatus.ALLOWED

    async def run(self, poll_seconds: float = 2.0):
        from winrt.windows.ui.notifications.management import UserNotificationListener
        from winrt.windows.ui.notifications import NotificationKinds

        listener = UserNotificationListener.get_current()
        self.running = True

        while self.running:
            try:
                notifications = await listener.get_notifications_async(NotificationKinds.TOAST)
                for item in notifications:
                    nid = int(item.id)
                    if nid in self._seen_ids:
                        continue
                    self._seen_ids.add(nid)

                    app_name = "Unknown app"
                    try:
                        app_name = item.app_info.display_info.display_name
                    except Exception:
                        pass

                    if self.allowed_apps:
                        low = app_name.lower()
                        if not any(name in low for name in self.allowed_apps):
                            continue

                    title, body = self._extract_text(item)
                    if not title and not body:
                        continue

                    self.on_event(
                        IncomingEvent(
                            source_app=app_name,
                            title=title,
                            body=body,
                            timestamp=time.time(),
                            event_id=f"win:{nid}",
                        )
                    )
            except Exception:
                # Permission/state can change while the app is running.
                # Keep the listener alive and try again instead of crashing.
                pass

            if len(self._seen_ids) > 5000:
                self._seen_ids = set(list(self._seen_ids)[-2500:])

            await asyncio.sleep(poll_seconds)

    def stop(self):
        self.running = False

    @staticmethod
    def _extract_text(item):
        title = ""
        body_parts = []
        try:
            binding = item.notification.visual.get_binding("ToastGeneric")
            if binding:
                texts = list(binding.get_text_elements())
                values = [_clean(getattr(x, "text", "")) for x in texts]
                values = [x for x in values if x]
                if values:
                    title = values[0]
                    body_parts = values[1:]
        except Exception:
            pass
        return title, " ".join(body_parts)
