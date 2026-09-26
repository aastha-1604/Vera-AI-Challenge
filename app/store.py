
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

SCOPES = ("category", "merchant", "customer", "trigger")

@dataclass
class MemoryStore:
    contexts: dict[str, dict[str, dict[str, Any]]] = field(
        default_factory=lambda: {s: {} for s in SCOPES}
    )
    versions: dict[str, dict[str, int]] = field(
        default_factory=lambda: {s: {} for s in SCOPES}
    )
    conversations: dict[str, dict[str, Any]] = field(default_factory=dict)
    suppression: set[str] = field(default_factory=set)

    def put(self, scope: str, context_id: str, version: int, payload: dict) -> tuple[bool, int | None]:
        current = self.versions[scope].get(context_id)
        if current is not None and version <= current:
            return False, current
        self.contexts[scope][context_id] = payload
        self.versions[scope][context_id] = version
        return True, version

    def counts(self):
        return {s: len(self.contexts[s]) for s in SCOPES}

    def find_merchant_for_trigger(self, trigger: dict) -> str | None:
        return trigger.get("merchant_id") or trigger.get("payload", {}).get("merchant_id")

    def find_customer_for_trigger(self, trigger: dict) -> str | None:
        return trigger.get("customer_id") or trigger.get("payload", {}).get("customer_id")

    def category_for(self, merchant: dict) -> dict:
        slug = merchant.get("category_slug") or merchant.get("category")
        return self.contexts["category"].get(slug, {"slug": slug or "business"})

store = MemoryStore()
STARTED_AT = datetime.now(timezone.utc)
