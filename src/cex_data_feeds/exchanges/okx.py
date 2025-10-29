from __future__ import annotations

from typing import Any, Dict, Optional

from .base import BaseExchange


class OKXExchange(BaseExchange):
    exchange_id = "okx"

    def _extra_params(self, feed: str, client: Any) -> Optional[Dict[str, Any]]:
        params: Dict[str, Any] = {}
        if feed == "orderbook":
            params["limit"] = self.order_book_depth
        return params or None
