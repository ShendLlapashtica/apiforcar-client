"""Client for the apiforcar API.

A thin wrapper: one method per endpoint, named after the published OpenAPI
document. It does not cache, retry or reshape anything. Where the OpenAPI
document declares no response schema, the method returns the JSON body as it
arrived.

Standard library only, so installing it pulls in nothing else.

Docs: https://www.apiforcar.com/docs
OpenAPI: https://www.apiforcar.com/openapi.json
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Iterator, List, Optional, TypedDict

__all__ = [
    "ApiForCar",
    "ApiForCarError",
    "Row",
    "MarketPage",
    "DEFAULT_BASE_URL",
    "MAX_PAGE",
]

__version__ = "0.1.0"

DEFAULT_BASE_URL = "https://www.apiforcar.com/v1"

#: The highest page number the search endpoints accept.
MAX_PAGE = 200

_STATUS_TEXT = {
    401: "Missing or unknown API key - send it as the x-api-key header",
    404: "Not found",
    429: "Daily allowance used - it resets at midnight UTC",
}


class Row(TypedDict, total=False):
    """One list row: the thirteen fields the OpenAPI document declares.

    The names are the API's own short ones. Anything else a response carries
    is still in the dict.
    """

    #: The source's own listing id. Pass it to ``listing()``.
    id: str
    #: Source key, e.g. "as24", "atca", "otomoto".
    src: str
    #: Market, ISO 3166 alpha-2.
    cc: str
    #: Title as the seller wrote it.
    t: str
    #: Price in the market currency -- see ``cur``. Not converted.
    p: float
    #: Currency code of ``p``.
    cur: str
    #: First-registration year.
    y: Optional[float]
    #: Mileage in kilometres.
    km: Optional[float]
    #: petrol, diesel, hybrid, electric or lpg.
    f: Optional[str]
    #: automatic, manual, semiauto or cvt.
    g: Optional[str]
    #: Where the car stands.
    city: Optional[str]
    #: Lead photo URL.
    img: str
    #: The original listing on the source site.
    u: str


class MarketPage(TypedDict, total=False):
    """One page of a one-market search, as ``GET /{cc}/cars`` declares it."""

    #: Matches across all pages, or None when the market does not publish it.
    total: Optional[int]
    #: Number of pages, or None when the market does not publish it.
    pages: Optional[int]
    #: This page. The first page is 1.
    page: int
    #: ISO date-time of the read.
    fetchedAt: str
    #: The rows on this page. Always a list.
    rows: List[Row]


class ApiForCarError(Exception):
    """An error response from the API.

    ``status`` is the HTTP code and is the thing worth branching on: 401 means
    the key is missing or unknown, 429 means the daily allowance is used (it
    resets at midnight UTC), 5xx means the API or a market could not answer.
    """

    def __init__(
        self,
        status: int,
        message: str,
        code: Optional[str] = None,
        body: Any = None,
    ) -> None:
        super().__init__(f"[{status}] {message}")
        #: HTTP status, or 0 when no response arrived.
        self.status = status
        self.message = message
        #: "TIMEOUT" or "NETWORK" when no response arrived; otherwise None.
        self.code = code
        #: The parsed response body, if there was one.
        self.body = body


class ApiForCar:
    """Client for the apiforcar API.

    Not a doctest -- it would need a network::

        client = ApiForCar(os.environ["APIFORCAR_KEY"])
        page = client.cars("de", make="bmw", fuel="diesel", price_to=20000)
        print(page["total"], "matches")
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 15.0,
        opener: Optional[urllib.request.OpenerDirector] = None,
    ) -> None:
        """
        :param api_key: your key, sent as the ``x-api-key`` header. Left out,
            no key header is sent. Keys are issued by a person:
            https://www.apiforcar.com/contact
        :param base_url: default https://www.apiforcar.com/v1.
        :param timeout: seconds to wait for a response.
        :param opener: inject a transport, e.g. for tests.
        """
        self.api_key = api_key or None
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._opener = opener or urllib.request.build_opener()

    # -- endpoints ----------------------------------------------------

    def cars(
        self,
        cc: str,
        *,
        make: Optional[str] = None,
        model: Optional[str] = None,
        fuel: Optional[str] = None,
        transmission: Optional[str] = None,
        body_type: Optional[str] = None,
        color: Optional[str] = None,
        year_from: Optional[int] = None,
        year_to: Optional[int] = None,
        price_from: Optional[int] = None,
        price_to: Optional[int] = None,
        mileage_from: Optional[int] = None,
        mileage_to: Optional[int] = None,
        sort: Optional[str] = None,
        page: Optional[int] = None,
    ) -> MarketPage:
        """Search one market -- ``GET /{cc}/cars``.

        Prices and price filters are in the market's own currency. A page
        holds up to 20 rows; the first page is 1. The snake_case names here
        map onto the API's camelCase ones.

        Returns a dict with ``total``, ``pages``, ``page`` and ``rows``, plus
        whatever else the response carried.
        """
        body = self._request(
            f"/{_segment(cc, 'cars')}/cars",
            _search_params(
                make, model, fuel, transmission, body_type, color, year_from,
                year_to, price_from, price_to, mileage_from, mileage_to, sort, page,
            ),
        )
        result: Dict[str, Any] = dict(body) if isinstance(body, dict) else {}
        rows = result.get("rows")
        # A caller iterating rows should never have to None-check it.
        result["rows"] = rows if isinstance(rows, list) else []
        result["total"] = result["total"] if _is_int(result.get("total")) else None
        result["pages"] = result["pages"] if _is_int(result.get("pages")) else None
        result["page"] = result["page"] if _is_int(result.get("page")) else (page or 1)
        return result  # type: ignore[return-value]

    def all_markets(
        self,
        *,
        make: Optional[str] = None,
        model: Optional[str] = None,
        fuel: Optional[str] = None,
        transmission: Optional[str] = None,
        body_type: Optional[str] = None,
        color: Optional[str] = None,
        year_from: Optional[int] = None,
        year_to: Optional[int] = None,
        price_from: Optional[int] = None,
        price_to: Optional[int] = None,
        mileage_from: Optional[int] = None,
        mileage_to: Optional[int] = None,
        sort: Optional[str] = None,
        page: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Search every live market at once -- ``GET /cars``.

        Takes the same filters as :meth:`cars`. The OpenAPI document does not
        declare this response's fields, so the body comes back as it arrived.
        """
        return self._request(
            "/cars",
            _search_params(
                make, model, fuel, transmission, body_type, color, year_from,
                year_to, price_from, price_to, mileage_from, mileage_to, sort, page,
            ),
        )

    def listing(self, cc: str, listing_id: str) -> Dict[str, Any]:
        """One car in full -- ``GET /{cc}/listing?id=``. Use the ``id`` from a row."""
        if not listing_id:
            raise ValueError("ApiForCar.listing: a listing_id is required")
        return self._request(f"/{_segment(cc, 'listing')}/listing", {"id": listing_id})

    def makes(self, cc: str) -> Dict[str, Any]:
        """Every make the market publishes, with its key -- ``GET /{cc}/makes``."""
        return self._request(f"/{_segment(cc, 'makes')}/makes", {})

    def models(self, cc: str, make: str) -> Dict[str, Any]:
        """Model groups for one make, with counts -- ``GET /{cc}/models?make=``."""
        if not make:
            raise ValueError("ApiForCar.models: a make is required")
        return self._request(f"/{_segment(cc, 'models')}/models", {"make": make})

    def fx(self) -> Dict[str, Any]:
        """The day's exchange rates, EUR base -- ``GET /fx``."""
        return self._request("/fx", {})

    def health(self) -> Dict[str, Any]:
        """Which markets are live -- ``GET /health``."""
        return self._request("/health", {})

    def iter_cars(
        self,
        cc: str,
        *,
        limit: Optional[int] = None,
        max_pages: Optional[int] = None,
        **filters: Any,
    ) -> Iterator[Row]:
        """Walk the pages of a one-market search, yielding one row at a time.

        Starts at ``page`` (default 1) and stops at the last page the response
        names, at an empty page, at page 200, or once ``limit`` rows or
        ``max_pages`` pages have been read -- whichever comes first.

        Every page is one request against your daily allowance, and pages are
        fetched one at a time on purpose. Set ``limit`` or ``max_pages``.
        """
        page = filters.pop("page", None) or 1
        yielded = 0
        read = 0

        while (
            (limit is None or yielded < limit)
            and (max_pages is None or read < max_pages)
            and page <= MAX_PAGE
        ):
            result = self.cars(cc, page=page, **filters)
            read += 1
            rows = result["rows"]
            # An empty page ends the walk; a short one does not, because a
            # page can carry fewer than 20 rows without being the last.
            if not rows:
                return

            for row in rows:
                yield row
                yielded += 1
                if limit is not None and yielded >= limit:
                    return

            pages = result["pages"]
            if pages is not None and page >= pages:
                return
            page += 1

    # -- transport ----------------------------------------------------

    def _request(self, path: str, params: Dict[str, Any]) -> Any:
        query = {k: str(v) for k, v in params.items() if v is not None and v != ""}
        url = f"{self.base_url}{path}"
        if query:
            url = f"{url}?{urllib.parse.urlencode(query)}"

        headers = {
            "Accept": "application/json",
            "User-Agent": f"apiforcar-client-python/{__version__}",
        }
        if self.api_key:
            headers["x-api-key"] = self.api_key

        request = urllib.request.Request(url, headers=headers, method="GET")

        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                return _parse(response.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as err:
            body = _parse(err.read().decode("utf-8", "replace"))
            message = _STATUS_TEXT.get(err.code, f"apiforcar returned HTTP {err.code}")
            # Errors are JSON with an ``error`` field.
            if isinstance(body, dict) and isinstance(body.get("error"), str) and body["error"]:
                message = body["error"]
            raise ApiForCarError(err.code, message, None, body) from None
        except urllib.error.URLError as err:
            reason = getattr(err, "reason", err)
            code = "TIMEOUT" if "timed out" in str(reason) else "NETWORK"
            raise ApiForCarError(0, f"Could not reach {url}: {reason}", code) from None
        except TimeoutError:
            raise ApiForCarError(0, f"Request to {path} timed out", "TIMEOUT") from None


def _search_params(
    make: Optional[str],
    model: Optional[str],
    fuel: Optional[str],
    transmission: Optional[str],
    body_type: Optional[str],
    color: Optional[str],
    year_from: Optional[int],
    year_to: Optional[int],
    price_from: Optional[int],
    price_to: Optional[int],
    mileage_from: Optional[int],
    mileage_to: Optional[int],
    sort: Optional[str],
    page: Optional[int],
) -> Dict[str, Any]:
    """The search filters under the names the API uses."""
    return {
        "make": make,
        "model": model,
        "fuel": fuel,
        "transmission": transmission,
        "bodyType": body_type,
        "color": color,
        "yearFrom": year_from,
        "yearTo": year_to,
        "priceFrom": price_from,
        "priceTo": price_to,
        "mileageFrom": mileage_from,
        "mileageTo": mileage_to,
        "sort": sort,
        "page": page,
    }


def _segment(cc: str, method: str) -> str:
    """A path segment must be there, and must not be able to change the path."""
    if not cc or not isinstance(cc, str):
        raise ValueError(f"ApiForCar.{method}: a cc (market code) is required")
    return urllib.parse.quote(cc, safe="")


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _parse(raw: str) -> Any:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return raw
