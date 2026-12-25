# apiforcar-client

Python client for the **[apiforcar](https://www.apiforcar.com)** used-car listings API.

A thin wrapper: one method per endpoint, named after the published OpenAPI document. It does not cache, retry or hide anything.

```bash
pip install "git+https://github.com/ShendLlapashtica/apiforcar-client#subdirectory=python"
```

**Standard library only** — installing it pulls in nothing else. Python 3.8+.

The list of countries changes; see [/coverage](https://www.apiforcar.com/coverage) for the markets that are live today.

## Keys and the free tier

**The free tier is 100 requests a day.** Past the daily allowance the API answers `429` until midnight UTC.

The API reads your key from the `x-api-key` header. Get a free key at [apiforcar.com/get-key](https://www.apiforcar.com/get-key): enter your email, no card needed, and it is mailed to you. Pass the key to `ApiForCar(...)` and the client sends the header for you.

## Quick start

```python
import os
from apiforcar_client import ApiForCar

client = ApiForCar(os.environ["APIFORCAR_KEY"])

page = client.cars("ch", make="bmw", sort="priceAsc")

print(page["total"], "matches")
for car in page["rows"]:
    print(car["t"], car["p"], car["cur"], car["u"])
```

## Examples

### One market with filters

```python
page = client.cars("de", make="bmw", fuel="diesel", price_to=20000, page=1)

print(page["total"], page["pages"], page.get("fetchedAt"))
for car in page["rows"]:
    print(car["y"], car["t"], car["km"], car["p"], car["cur"], car["city"], car["u"])
```

### All markets at once

```python
body = client.all_markets(year_from=2020, price_to=15000, page=1)

print(body)  # each row adds its market, a flag and a EUR price
```

### One listing by id

```python
car_id = "paste-an-id-from-a-search-result"
body = client.listing("fr", car_id)

print(body)
```

The last two print the whole body on purpose. The OpenAPI document declares the fields of a one-market search and of a row, and nothing more, so that is all this client describes. Everything else comes back as a plain `dict`, exactly as the API sent it.

## Methods

| Method | Request | What it does |
|---|---|---|
| `cars(cc, **filters)` | `GET /{cc}/cars` | Search one market. 20 rows a page. |
| `all_markets(**filters)` | `GET /cars` | Search every live market at once. |
| `listing(cc, listing_id)` | `GET /{cc}/listing?id=` | One car in full. |
| `makes(cc)` | `GET /{cc}/makes` | Every make the market publishes, with its key. |
| `models(cc, make)` | `GET /{cc}/models?make=` | Model groups for one make, with counts. |
| `fx()` | `GET /fx` | The day's exchange rates, EUR base. |
| `health()` | `GET /health` | Which markets are live. |
| `iter_cars(cc, limit=, max_pages=, **filters)` | `GET /{cc}/cars`, page by page | Iterator over rows. |

Constructor: `ApiForCar(api_key=None, base_url=..., timeout=15.0, opener=None)`.

## Search parameters

`make` · `model` · `fuel` (`petrol`/`diesel`/`hybrid`/`electric`/`lpg`) · `transmission` (`automatic`/`manual`/`semiauto`/`cvt`) · `body_type` (`saloon`/`estate`/`suv`/`coupe`/`cabriolet`/`minivan`/`pickup`/`small-car`) · `color` · `year_from` / `year_to` · `price_from` / `price_to` (the market's **own currency**) · `mileage_from` / `mileage_to` (km) · `sort` (`relevance`/`priceAsc`/`priceDesc`/`kmAsc`/`yearDesc`/`newest`/`powerDesc`) · `page` (1 to 200).

The snake_case names map onto the API's camelCase ones (`body_type` is sent as `bodyType`).

## The row

`id` · `src` · `cc` · `t` (title) · `p` (price) · `cur` (currency of `p`) · `y` (year) · `km` · `f` (fuel) · `g` (gearbox) · `city` · `img` · `u` (the original listing). `y`, `km`, `f`, `g` and `city` can be `None`.

`p` is **not** converted: read `cur` before you compare prices across markets.

## Pagination

```python
for car in client.iter_cars("de", make="bmw", max_pages=3):
    ...
```

**Every page is one request against the daily allowance.** Pages are fetched one at a time on purpose; always set `limit` or `max_pages`.

## Errors

```python
from apiforcar_client import ApiForCarError

try:
    client.cars("de", make="bmw")
except ApiForCarError as err:
    if err.status == 429:
        ...  # daily allowance used; it resets at midnight UTC
    else:
        raise
```

| Status | Meaning |
|---|---|
| `401` | Missing or unknown key — it goes in the `x-api-key` header |
| `404` | Unknown route |
| `429` | Daily allowance used; resets at midnight UTC |
| `5xx` | The API could not answer |
| `0` | No response arrived (`code` is `"TIMEOUT"` or `"NETWORK"`) |

Nothing is retried for you.

Full reference: [apiforcar.com/docs](https://www.apiforcar.com/docs) · [Quick-starts](https://www.apiforcar.com/quickstart) · [Coverage](https://www.apiforcar.com/coverage) · [OpenAPI spec](https://www.apiforcar.com/openapi.json)

## Links

- TypeScript client: [`apiforcar-client` on npm](https://www.npmjs.com/package/apiforcar-client)
- Source: [github.com/ShendLlapashtica/apiforcar-client](https://github.com/ShendLlapashtica/apiforcar-client)

MIT © Shend Llapashtica
