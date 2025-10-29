from __future__ import annotations

from typing import Any, Dict, Optional

from .base import BaseExchange


class BybitExchange(BaseExchange):
    exchange_id = "bybit"

    def _extra_params(self, feed: str, client: Any) -> Optional[Dict[str, Any]]:
        if feed == "orderbook":
            return {"limit": self.order_book_depth}
        return None
