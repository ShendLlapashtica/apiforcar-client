"""Tests run against a stub opener rather than the live API, so they need no
key and no network. What is worth testing here is the thin layer the client
adds: the URL and query string it builds, the header it sends, the error
mapping and the pagination stop conditions.
"""

import io
import json
import socket
import sys
import unittest
import urllib.error
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apiforcar_client import (  # noqa: E402
    DEFAULT_BASE_URL,
    ApiForCar,
    ApiForCarError,
)

#: Not a key: a made-up value to see where the client puts one.
PLACEHOLDER = "-".join(["not", "a", "real", "value"])

#: A row with the thirteen fields the OpenAPI document declares.
ROW = {
    "id": "1001",
    "src": "as24",
    "cc": "ch",
    "t": "2020 Example Car",
    "p": 19900,
    "cur": "CHF",
    "y": 2020,
    "km": 42000,
    "f": "diesel",
    "g": "automatic",
    "city": "Bern",
    "img": "https://example.test/1001.jpg",
    "u": "https://example.test/listing/1001",
}


def _rows(n, start=0):
    return [dict(ROW, id=str(start + i)) for i in range(n)]


class _Response(io.BytesIO):
    """Minimal stand-in for what urlopen returns."""

    def __init__(self, raw):
        super().__init__(raw)
        self.headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


class _Opener:
    """Records the requests made and replays canned responses.

    A response is a JSON-able body, raw ``bytes``, an exception to raise, or
    a callable returning one of those.
    """

    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    @property
    def urls(self):
        return [r.full_url for r in self.requests]

    def open(self, request, timeout=None):
        self.requests.append(request)
        self.timeout = timeout
        nxt = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        # An HTTPError's body can only be read once, so a repeated failure has
        # to be built fresh each time rather than replayed.
        if callable(nxt):
            nxt = nxt()
        if isinstance(nxt, Exception):
            raise nxt
        return _Response(nxt if isinstance(nxt, bytes) else json.dumps(nxt).encode())


def _http_error(status, body=None, raw=None):
    payload = raw if raw is not None else json.dumps(body if body is not None else {}).encode()
    return urllib.error.HTTPError(
        url="https://example.test",
        code=status,
        msg="err",
        hdrs={},
        fp=io.BytesIO(payload),
    )


def _query(url):
    return dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query, keep_blank_values=True))


def _path(url):
    parts = urllib.parse.urlsplit(url)
    return parts.path + ("?" + parts.query if parts.query else "")


class TestQueryString(unittest.TestCase):
    def test_cars_uses_the_apis_own_parameter_names(self):
        opener = _Opener([{"total": 0, "pages": 0, "page": 1, "rows": []}])
        ApiForCar(opener=opener).cars(
            "de",
            make="bmw",
            model="3-series",
            fuel="diesel",
            transmission="automatic",
            body_type="estate",
            color="black",
            year_from=2019,
            year_to=2023,
            price_from=5000,
            price_to=20000,
            mileage_from=0,
            mileage_to=90000,
            sort="priceAsc",
            page=2,
        )

        url = opener.urls[0]
        self.assertTrue(url.startswith("https://www.apiforcar.com/v1/de/cars?"))
        self.assertEqual(
            _query(url),
            {
                "make": "bmw",
                "model": "3-series",
                "fuel": "diesel",
                "transmission": "automatic",
                "bodyType": "estate",
                "color": "black",
                "yearFrom": "2019",
                "yearTo": "2023",
                "priceFrom": "5000",
                "priceTo": "20000",
                "mileageFrom": "0",
                "mileageTo": "90000",
                "sort": "priceAsc",
                "page": "2",
            },
        )

    def test_none_and_empty_are_dropped_zero_is_kept(self):
        opener = _Opener([{"rows": []}])
        ApiForCar(opener=opener).cars("fr", make="bmw", model=None, color="", mileage_from=0)

        self.assertEqual(_path(opener.urls[0]), "/v1/fr/cars?make=bmw&mileageFrom=0")

    def test_values_are_percent_encoded(self):
        opener = _Opener([{}])
        ApiForCar(opener=opener).listing("fr", "a b&c=d/é")

        self.assertEqual(_query(opener.urls[0]), {"id": "a b&c=d/é"})
        self.assertIn("?id=a+b%26c%3Dd%2F", opener.urls[0])

    def test_each_endpoint_maps_to_its_path(self):
        opener = _Opener([{}])
        client = ApiForCar(opener=opener)

        client.all_markets(year_from=2020, price_to=15000, page=1)
        client.listing("ch", "20892153")
        client.makes("pl")
        client.models("pl", "skoda")
        client.fx()
        client.health()

        self.assertEqual(
            [_path(u) for u in opener.urls],
            [
                "/v1/cars?yearFrom=2020&priceTo=15000&page=1",
                "/v1/ch/listing?id=20892153",
                "/v1/pl/makes",
                "/v1/pl/models?make=skoda",
                "/v1/fx",
                "/v1/health",
            ],
        )
        self.assertTrue(all(r.get_method() == "GET" for r in opener.requests))

    def test_a_market_code_cannot_change_the_path(self):
        opener = _Opener([{}])
        ApiForCar(opener=opener).makes("de/../x")

        self.assertEqual(_path(opener.urls[0]), "/v1/de%2F..%2Fx/makes")

    def test_missing_market_id_or_make_fails_before_any_request(self):
        opener = _Opener([{}])
        client = ApiForCar(opener=opener)

        with self.assertRaises(ValueError):
            client.cars("")
        with self.assertRaises(ValueError):
            client.listing("ch", "")
        with self.assertRaises(ValueError):
            client.models("ch", "")
        self.assertEqual(opener.requests, [])

    def test_base_url_override_and_trailing_slash(self):
        opener = _Opener([{}])
        client = ApiForCar(base_url="https://example.test/api/", opener=opener, timeout=3)
        client.fx()

        self.assertEqual(opener.urls[0], "https://example.test/api/fx")
        self.assertEqual(opener.timeout, 3)
        self.assertEqual(DEFAULT_BASE_URL, "https://www.apiforcar.com/v1")


class TestKey(unittest.TestCase):
    def test_key_goes_out_as_x_api_key_and_never_in_the_url(self):
        opener = _Opener([{}])
        ApiForCar(PLACEHOLDER, opener=opener).health()

        self.assertEqual(opener.requests[0].get_header("X-api-key"), PLACEHOLDER)
        self.assertNotIn(PLACEHOLDER, opener.urls[0])

    def test_without_a_key_no_key_header_is_sent(self):
        opener = _Opener([{}])
        ApiForCar(opener=opener).health()

        self.assertIsNone(opener.requests[0].get_header("X-api-key"))
        self.assertFalse(opener.requests[0].has_header("X-api-key"))

    def test_asks_for_json(self):
        opener = _Opener([{}])
        ApiForCar(opener=opener).health()

        self.assertEqual(opener.requests[0].get_header("Accept"), "application/json")


class TestResponses(unittest.TestCase):
    def test_cars_returns_declared_envelope_and_keeps_undeclared_fields(self):
        opener = _Opener([{
            "total": 41,
            "pages": 3,
            "page": 2,
            "fetchedAt": "2026-01-01T00:00:00.000Z",
            "rows": [ROW],
            "somethingElse": "kept",
        }])
        page = ApiForCar(opener=opener).cars("ch", page=2)

        self.assertEqual(page["total"], 41)
        self.assertEqual(page["pages"], 3)
        self.assertEqual(page["page"], 2)
        self.assertEqual(page["fetchedAt"], "2026-01-01T00:00:00.000Z")
        self.assertEqual(page["rows"], [ROW])
        self.assertEqual(page["somethingElse"], "kept")

    def test_total_and_pages_stay_none_when_not_published(self):
        opener = _Opener([{"total": None, "pages": None, "page": 1, "rows": [ROW]}])
        page = ApiForCar(opener=opener).cars("bg")

        self.assertIsNone(page["total"])
        self.assertIsNone(page["pages"])

    def test_missing_envelope_still_iterable(self):
        page = ApiForCar(opener=_Opener([None])).cars("ch", page=4)

        self.assertEqual(page, {"total": None, "pages": None, "page": 4, "rows": []})

    def test_undeclared_endpoints_return_the_body_untouched(self):
        body = {"base": "EUR", "perUnit": {"EUR": 1, "CHF": 1.05}, "anything": [1, 2, 3]}

        self.assertEqual(ApiForCar(opener=_Opener([body])).fx(), body)


class TestErrors(unittest.TestCase):
    def test_401_is_typed_and_carries_the_apis_own_message(self):
        opener = _Opener([lambda: _http_error(401, {"error": "Unknown key"})])
        client = ApiForCar(PLACEHOLDER, opener=opener)

        with self.assertRaises(ApiForCarError) as ctx:
            client.cars("ch")

        err = ctx.exception
        self.assertEqual(err.status, 401)
        self.assertEqual(err.message, "Unknown key")
        self.assertEqual(str(err), "[401] Unknown key")
        self.assertIsNone(err.code)
        self.assertEqual(err.body, {"error": "Unknown key"})
        self.assertEqual(len(opener.requests), 1, "an error is never retried")

    def test_401_without_error_field_names_the_header(self):
        opener = _Opener([lambda: _http_error(401, {})])

        with self.assertRaises(ApiForCarError) as ctx:
            ApiForCar(opener=opener).health()

        self.assertEqual(ctx.exception.status, 401)
        self.assertIn("x-api-key", ctx.exception.message)

    def test_429_is_the_daily_allowance_and_is_not_retried(self):
        opener = _Opener([lambda: _http_error(429, raw=b"")])

        with self.assertRaises(ApiForCarError) as ctx:
            ApiForCar(opener=opener).cars("de")

        self.assertEqual(ctx.exception.status, 429)
        self.assertIn("midnight UTC", ctx.exception.message)
        self.assertIsNone(ctx.exception.body)
        self.assertEqual(len(opener.requests), 1)

    def test_5xx_surfaces_with_its_status_json_body_or_not(self):
        cases = [
            (500, json.dumps({"error": "Market unreachable"}).encode(),
             "Market unreachable", {"error": "Market unreachable"}),
            (502, b"<html>Bad gateway</html>",
             "apiforcar returned HTTP 502", "<html>Bad gateway</html>"),
            (503, b"", "apiforcar returned HTTP 503", None),
        ]
        for status, raw, message, body in cases:
            with self.subTest(status=status):
                opener = _Opener([lambda: _http_error(status, raw=raw)])

                with self.assertRaises(ApiForCarError) as ctx:
                    ApiForCar(opener=opener).all_markets()

                self.assertEqual(ctx.exception.status, status)
                self.assertEqual(ctx.exception.message, message)
                self.assertEqual(ctx.exception.body, body)
                self.assertEqual(len(opener.requests), 1, "a 5xx is not retried")

    def test_404_keeps_the_whole_body(self):
        body = {"error": "Not found", "routes": ["/cars"]}
        opener = _Opener([lambda: _http_error(404, body)])

        with self.assertRaises(ApiForCarError) as ctx:
            ApiForCar(opener=opener).makes("xx")

        self.assertEqual(ctx.exception.status, 404)
        self.assertEqual(ctx.exception.message, "Not found")
        self.assertEqual(ctx.exception.body["routes"], ["/cars"])

    def test_timeout_is_status_0_with_code_timeout(self):
        for failure in (urllib.error.URLError(socket.timeout("timed out")), TimeoutError("timed out")):
            with self.subTest(failure=type(failure).__name__):
                with self.assertRaises(ApiForCarError) as ctx:
                    ApiForCar(opener=_Opener([failure])).health()

                self.assertEqual(ctx.exception.status, 0)
                self.assertEqual(ctx.exception.code, "TIMEOUT")

    def test_unreachable_host_is_status_0_with_code_network(self):
        opener = _Opener([urllib.error.URLError("Name or service not known")])

        with self.assertRaises(ApiForCarError) as ctx:
            ApiForCar(opener=opener).health()

        self.assertEqual(ctx.exception.status, 0)
        self.assertEqual(ctx.exception.code, "NETWORK")


class TestPagination(unittest.TestCase):
    def test_walks_from_page_1_and_stops_at_the_last_page_named(self):
        opener = _Opener([
            {"total": 50, "pages": 3, "page": 1, "rows": _rows(20, 0)},
            {"total": 50, "pages": 3, "page": 2, "rows": _rows(20, 20)},
            {"total": 50, "pages": 3, "page": 3, "rows": _rows(10, 40)},
            {"total": 50, "pages": 3, "page": 4, "rows": _rows(20, 99)},
        ])

        got = list(ApiForCar(opener=opener).iter_cars("ch", make="bmw"))

        self.assertEqual([r["id"] for r in got], [str(i) for i in range(50)])
        self.assertEqual(
            [_path(u) for u in opener.urls],
            ["/v1/ch/cars?make=bmw&page=1", "/v1/ch/cars?make=bmw&page=2", "/v1/ch/cars?make=bmw&page=3"],
        )

    def test_does_not_stop_at_a_short_page_that_is_not_the_last(self):
        opener = _Opener([
            {"pages": 2, "page": 1, "rows": _rows(17, 0)},
            {"pages": 2, "page": 2, "rows": _rows(20, 17)},
        ])

        self.assertEqual(len(list(ApiForCar(opener=opener).iter_cars("ch"))), 37)
        self.assertEqual(len(opener.requests), 2)

    def test_stops_at_an_empty_page_when_the_page_count_is_unknown(self):
        opener = _Opener([
            {"total": None, "pages": None, "page": 1, "rows": _rows(20, 0)},
            {"total": None, "pages": None, "page": 2, "rows": _rows(5, 20)},
            {"total": None, "pages": None, "page": 3, "rows": []},
        ])

        self.assertEqual(len(list(ApiForCar(opener=opener).iter_cars("bg"))), 25)
        self.assertEqual(len(opener.requests), 3)

    def test_stops_at_limit_without_fetching_another_page(self):
        opener = _Opener([{"pages": 100, "rows": _rows(20)}])

        self.assertEqual(len(list(ApiForCar(opener=opener).iter_cars("de", limit=20))), 20)
        self.assertEqual(len(opener.requests), 1)

    def test_honours_max_pages(self):
        opener = _Opener([{"pages": 100, "rows": _rows(20)}])

        self.assertEqual(len(list(ApiForCar(opener=opener).iter_cars("de", max_pages=2))), 40)
        self.assertEqual(len(opener.requests), 2)

    def test_starts_at_page_and_never_asks_past_page_200(self):
        opener = _Opener([{"pages": None, "rows": _rows(20)}])

        list(ApiForCar(opener=opener).iter_cars("de", page=199))

        self.assertEqual([_query(u)["page"] for u in opener.urls], ["199", "200"])

    def test_an_error_from_a_later_page_reaches_the_caller(self):
        opener = _Opener([
            {"pages": 5, "rows": _rows(20)},
            lambda: _http_error(429, {"error": "Daily allowance used"}),
        ])
        seen = []

        with self.assertRaises(ApiForCarError) as ctx:
            for row in ApiForCar(opener=opener).iter_cars("de"):
                seen.append(row)

        self.assertEqual(ctx.exception.status, 429)
        self.assertEqual(len(seen), 20, "rows read before the error were still delivered")


if __name__ == "__main__":
    unittest.main()
