"""apiforcar client -- used-car listings as JSON, the same row in every market.

Docs: https://www.apiforcar.com/docs
"""

from .client import (
    DEFAULT_BASE_URL,
    MAX_PAGE,
    ApiForCar,
    ApiForCarError,
    MarketPage,
    Row,
    __version__,
)

__all__ = [
    "ApiForCar",
    "ApiForCarError",
    "Row",
    "MarketPage",
    "DEFAULT_BASE_URL",
    "MAX_PAGE",
]
