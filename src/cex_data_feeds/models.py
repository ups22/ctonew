from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import List, Optional, Union


class EventType(str, Enum):
    ORDERBOOK = "orderbook"
    TICKER = "ticker"
    FUNDING_RATE = "funding_rate"
    ERROR = "error"


@dataclass
class OrderBookLevel:
    price: float
    amount: float


@dataclass
class OrderBookData:
    exchange: str
    symbol: str
    timestamp: Optional[datetime]
    bids: List[OrderBookLevel]
    asks: List[OrderBookLevel]


@dataclass
class TickerData:
    exchange: str
    symbol: str
    timestamp: Optional[datetime]
    last_price: Optional[float]
    bid: Optional[float] = None
    ask: Optional[float] = None
    volume_24h: Optional[float] = None


@dataclass
class FundingRateData:
    exchange: str
    symbol: str
    timestamp: Optional[datetime]
    funding_rate: Optional[float]
    next_funding_time: Optional[datetime] = None


@dataclass
class ErrorData:
    exchange: str
    symbol: str
    timestamp: Optional[datetime]
    error: str


@dataclass
class ExchangeEvent:
    event_type: EventType
    data: Union[OrderBookData, TickerData, FundingRateData, ErrorData]
