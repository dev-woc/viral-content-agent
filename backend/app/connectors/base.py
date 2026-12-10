from abc import ABC, abstractmethod
from datetime import timedelta
from typing import Callable

from app.models.clip import RawClip

TIMEFRAMES: dict[str, timedelta] = {
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
    "90d": timedelta(days=90),
}


def timeframe_delta(timeframe: str) -> timedelta:
    try:
        return TIMEFRAMES[timeframe]
    except KeyError:
        raise ValueError(f"Unsupported timeframe {timeframe!r}; expected one of {list(TIMEFRAMES)}")


class ConnectorError(Exception):
    """Base class for connector failures."""


class ConnectorUnavailable(ConnectorError):
    """The connector cannot run (missing credentials, unimplemented fallback...)."""


class PlatformConnector(ABC):
    platform: str

    @abstractmethod
    async def search(self, query: str, timeframe: str, limit: int) -> list[RawClip]:
        """Return recent short-form clips matching ``query`` within ``timeframe``."""


ConnectorFactory = Callable[[], PlatformConnector]
_REGISTRY: dict[str, ConnectorFactory] = {}


def register_connector(platform: str, factory: ConnectorFactory) -> None:
    _REGISTRY[platform] = factory


def get_connector(platform: str) -> PlatformConnector:
    try:
        return _REGISTRY[platform]()
    except KeyError:
        raise ConnectorUnavailable(f"No connector registered for platform {platform!r}")


def registered_platforms() -> list[str]:
    return list(_REGISTRY)
