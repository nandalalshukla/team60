"""Demo mode (NFR-05): record the rehearsed conversations once, replay them offline.

record: chat normally; every reply is also saved to demo_cache.json, keyed by
        the conversation so far ("no water in block c" -> "c" -> ...).
replay: if the same conversation is typed again, the saved reply comes back
        instantly with no LLM, no database and no internet.
"""

import json
import logging
from pathlib import Path

from app.api.schemas import ChatResponse
from app.pipeline.text import normalize

log = logging.getLogger(__name__)


class DemoCache:
    def __init__(self, path: str, mode: str):
        self.path = Path(path)
        self.mode = mode
        self._transcripts: dict[str, list[str]] = {}
        self._cache: dict[str, dict] = {}
        if self.path.exists():
            self._cache = json.loads(self.path.read_text(encoding="utf-8"))
            log.info("demo cache: %d replies loaded", len(self._cache))

    @property
    def enabled(self) -> bool:
        return self.mode in ("record", "replay")

    def next_key(self, session_id: str, message: str, selected_domain: str | None) -> str:
        turn = normalize(message) + (f"#{selected_domain}" if selected_domain else "")
        transcript = self._transcripts.setdefault(session_id, [])
        transcript.append(turn)
        return " | ".join(transcript)

    def get(self, key: str) -> ChatResponse | None:
        hit = self._cache.get(key)
        return ChatResponse.model_validate(hit) if hit else None

    def put(self, key: str, resp: ChatResponse) -> None:
        self._cache[key] = resp.model_dump(mode="json")
        self.path.write_text(json.dumps(self._cache, indent=2, ensure_ascii=False), encoding="utf-8")

    def reset(self, session_id: str) -> None:
        self._transcripts.pop(session_id, None)
