"""Official Hindsight SDK integration for persistent AI memory (Retain, Recall, Reflect)."""

import logging
from typing import Any, Optional

from hindsight_client import Hindsight

from backend.config.settings import settings

logger = logging.getLogger(__name__)


class HindsightMemoryManager:
    """Manages Retain, Recall, and Reflect operations via the official Hindsight SDK."""

    def __init__(self) -> None:
        self.base_url = settings.HINDSIGHT_API_URL
        self.api_key = settings.HINDSIGHT_API_KEY
        self.default_bank_id = settings.HINDSIGHT_BANK_ID

    def _bank_for(self, user_id: Optional[int] = None) -> str:
        if user_id is not None:
            return f"{self.default_bank_id}-user-{user_id}"
        return self.default_bank_id

    def _client(self, timeout: float = 8.0) -> Hindsight:
        return Hindsight(
            base_url=self.base_url,
            api_key=self.api_key or None,
            timeout=timeout,
            max_attempts=1,
        )

    def get_status(self) -> dict[str, Any]:
        """Check live connectivity to the configured Hindsight server."""
        if not self.base_url:
            return {
                "connected": False,
                "base_url": "",
                "bank_id": self.default_bank_id,
                "message": "HINDSIGHT_API_URL not configured",
            }
        client = self._client(timeout=3.0)
        try:
            client.get_version()
            return {
                "connected": True,
                "base_url": self.base_url,
                "bank_id": self.default_bank_id,
                "message": "Connected",
            }
        except Exception as exc:
            logger.warning(
                "Hindsight health check failed for %s (bank=%s): %s: %s",
                self.base_url,
                self.default_bank_id,
                type(exc).__name__,
                exc,
            )
            return {
                "connected": False,
                "base_url": self.base_url,
                "bank_id": self.default_bank_id,
                "message": f"Unreachable ({type(exc).__name__})",
            }
        finally:
            try:
                client.close()
            except Exception:
                pass

    def retain(
        self,
        content: str,
        metadata: Optional[dict[str, Any]] = None,
        context: Optional[str] = None,
        user_id: Optional[int] = None,
        tags: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        """Store insight, summary, or business context in Hindsight memory."""
        bank_id = self._bank_for(user_id)
        str_meta = {str(k): str(v) for k, v in (metadata or {}).items()}
        client = self._client(timeout=8.0)
        try:
            resp = client.retain(
                bank_id=bank_id,
                content=content,
                context=context,
                metadata=str_meta or None,
                tags=tags,
            )
            stored = bool(getattr(resp, "success", False))
            return {
                "stored_in_hindsight": stored,
                "bank_id": bank_id,
                "operation_id": getattr(resp, "operation_id", None),
                "status": "stored_in_hindsight" if stored else "hindsight_rejected",
            }
        except Exception as exc:
            return {
                "stored_in_hindsight": False,
                "bank_id": bank_id,
                "status": f"hindsight_unavailable: {type(exc).__name__}",
                "error": str(exc),
            }
        finally:
            try:
                client.close()
            except Exception:
                pass

    def recall(
        self,
        query: str,
        limit: int = 8,
        user_id: Optional[int] = None,
    ) -> dict[str, Any]:
        """Retrieve relevant historical memories from Hindsight."""
        bank_id = self._bank_for(user_id)
        client = self._client(timeout=8.0)
        try:
            resp = client.recall(bank_id=bank_id, query=query)
            results = getattr(resp, "results", None) or []
            memories = [
                {
                    "id": getattr(r, "id", ""),
                    "content": getattr(r, "text", ""),
                    "type": getattr(r, "type", "memory"),
                    "created_at": str(getattr(r, "mentioned_at", "") or ""),
                    "source": "hindsight",
                }
                for r in results[:limit]
                if getattr(r, "text", "")
            ]
            return {
                "memories": memories,
                "hindsight_used": True,
                "status": "ok",
            }
        except Exception as exc:
            return {
                "memories": [],
                "hindsight_used": False,
                "status": f"hindsight_unavailable: {type(exc).__name__}",
                "error": str(exc),
            }
        finally:
            try:
                client.close()
            except Exception:
                pass

    def reflect(
        self,
        query: str,
        context: Optional[str] = None,
        user_id: Optional[int] = None,
    ) -> dict[str, Any]:
        """Generate contextual reflection over recalled Hindsight memories."""
        bank_id = self._bank_for(user_id)
        client = self._client(timeout=12.0)
        try:
            resp = client.reflect(bank_id=bank_id, query=query, context=context)
            text = (getattr(resp, "text", "") or "").strip()
            return {
                "reflection": text,
                "hindsight_used": bool(text),
                "status": "ok" if text else "empty_reflection",
            }
        except Exception as exc:
            return {
                "reflection": "",
                "hindsight_used": False,
                "status": f"hindsight_unavailable: {type(exc).__name__}",
                "error": str(exc),
            }
        finally:
            try:
                client.close()
            except Exception:
                pass


hindsight_memory = HindsightMemoryManager()
