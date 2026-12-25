# apiforcar clients

Small TypeScript and Python clients for the **[apiforcar](https://www.apiforcar.com)** used-car listings API.

A thin wrapper: one method per endpoint, typed from the published OpenAPI document. It does not cache, retry or hide anything.

```bash
git clone https://github.com/ShendLlapashtica/apiforcar-client
(cd apiforcar-client/js && npm install && npm run build)
npm install ./apiforcar-client/js

# Python
pip install "git+https://github.com/ShendLlapashtica/apiforcar-client#subdirectory=python"
```

- **Docs** — https://www.apiforcar.com/docs
- **Quick-starts** — https://www.apiforcar.com/quickstart
- **Coverage** — https://www.apiforcar.com/coverage
- **OpenAPI spec** — https://www.apiforcar.com/openapi.json

The list of countries changes; see [/coverage](https://www.apiforcar.com/coverage) for the markets that are live today.

---

## Install

**TypeScript / JavaScript** — Node 18 or newer (it uses the built-in `fetch`). ESM, zero runtime dependencies.

```bash
git clone https://github.com/ShendLlapashtica/apiforcar-client
(cd apiforcar-client/js && npm install && npm run build)
npm install ./apiforcar-client/js
```

**Python** — Python 3.8 or newer. Standard library only; installing it pulls in nothing else.

```bash
pip install "git+https://github.com/ShendLlapashtica/apiforcar-client#subdirectory=python"
```

## Keys and the free tier

**The free tier is 100 requests a day.** Past the daily allowance the API answers `429` until midnight UTC.

The API reads your key from the `x-api-key` header. Get a free key at [apiforcar.com/get-key](https://www.apiforcar.com/get-key): enter your email, no card needed, and it is mailed to you. Pass the key to the client and it sends the header for you; keep it in an environment variable, not in your code.

Searches are briefly cached, so asking the same thing twice in a row may not give you newer cars. `fetchedAt` is the time the answer was read.

## Quick start

```ts
import { ApiForCar } from "apiforcar-client";

const client = new ApiForCar({ apiKey: process.env.APIFORCAR_KEY });

const { total, rows } = await client.cars("ch", { make: "bmw", sort: "priceAsc" });

console.log(`${total} matches`);
for (const car of rows) console.log(car.t, car.p, car.cur, car.u);
```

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

### 1. TypeScript — one market with filters

```ts
import { ApiForCar } from "apiforcar-client";

const client = new ApiForCar({ apiKey: process.env.APIFORCAR_KEY });

const page = await client.cars("de", {
  make: "bmw",
  fuel: "diesel",
  priceTo: 20000, // in the market's own currency
  page: 1,
});

console.log(page.total, page.pages, page.fetchedAt);
for (const car of page.rows) {
  console.log(car.y, car.t, car.km, `${car.p} ${car.cur}`, car.city, car.u);
}
```

### 2. TypeScript — all markets at once

```ts
import { ApiForCar } from "apiforcar-client";

const client = new ApiForCar({ apiKey: process.env.APIFORCAR_KEY });

const body = await client.allMarkets({ yearFrom: 2020, priceTo: 15000, page: 1 });

console.log(body); // each row adds its market, a flag and a EUR price
```

### 3. TypeScript — one listing by id

```ts
import { ApiForCar } from "apiforcar-client";

const client = new ApiForCar({ apiKey: process.env.APIFORCAR_KEY });
const id = "paste-an-id-from-a-search-result";

const body = await client.listing("fr", id);

console.log(body);
```

### 4. Python — one market with filters

```python
import os
from apiforcar_client import ApiForCar

client = ApiForCar(os.environ["APIFORCAR_KEY"])

page = client.cars("de", make="bmw", fuel="diesel", price_to=20000, page=1)

print(page["total"], page["pages"], page.get("fetchedAt"))
for car in page["rows"]:
    print(car["y"], car["t"], car["km"], car["p"], car["cur"], car["city"], car["u"])
```

### 5. Python — all markets at once

```python
import os
from apiforcar_client import ApiForCar

client = ApiForCar(os.environ["APIFORCAR_KEY"])

body = client.all_markets(year_from=2020, price_to=15000, page=1)

print(body)  # each row adds its market, a flag and a EUR price
```

### 6. Python — one listing by id

```python
import os
from apiforcar_client import ApiForCar

client = ApiForCar(os.environ["APIFORCAR_KEY"])
car_id = "paste-an-id-from-a-search-result"

body = client.listing("fr", car_id)

print(body)
```

Examples 2, 3, 5 and 6 print the whole body on purpose. The OpenAPI document declares the fields of a one-market search and of a row, and nothing more, so that is all these clients put types on. Everything else comes back exactly as the API sent it.

## Endpoints

| Method | Path | TypeScript | Python | What it does |
|---|---|---|---|---|
| `GET` | `/{cc}/cars` | `cars(cc, params)` | `cars(cc, **filters)` | Search one market. 20 rows a page. |
| `GET` | `/cars` | `allMarkets(params)` | `all_markets(**filters)` | Search every live market at once. Each row adds market, flag and a EUR price. |
| `GET` | `/{cc}/listing?id=` | `listing(cc, id)` | `listing(cc, listing_id)` | One car in full. |
| `GET` | `/{cc}/makes` | `makes(cc)` | `makes(cc)` | Every make the market publishes, with its key. |
| `GET` | `/{cc}/models?make=` | `models(cc, make)` | `models(cc, make)` | Model groups for one make, with counts. |
| `GET` | `/fx` | `fx()` | `fx()` | The day's exchange rates, EUR base. |
| `GET` | `/health` | `health()` | `health()` | Which markets are live. |

`cc` is a lower-case market code such as `de`, `fr` or `ch`. The base URL is `https://www.apiforcar.com/v1`.

## Search parameters

Both search endpoints take the same filters. All are optional.

| Parameter | Notes |
|---|---|
| `make` | Make key, e.g. `bmw`, `mercedes-benz`, `volkswagen`. Get the keys from `makes(cc)`. |
| `model` | Model-group key, e.g. `x5`, `3-series`, `golf`. Get the keys from `models(cc, make)`. |
| `fuel` | `petrol` · `diesel` · `hybrid` · `electric` · `lpg` |
| `transmission` | `automatic` · `manual` · `semiauto` · `cvt` |
| `bodyType` | `saloon` · `estate` · `suv` · `coupe` · `cabriolet` · `minivan` · `pickup` · `small-car` |
| `color` | `black` · `white` · `gray` · `silver` · `blue` · `red` · `green` · … |
| `yearFrom` / `yearTo` | First-registration year range |
| `priceFrom` / `priceTo` | In the market's **own currency**, not EUR |
| `mileageFrom` / `mileageTo` | Kilometres |
| `sort` | `relevance` · `priceAsc` · `priceDesc` · `kmAsc` · `yearDesc` · `newest` · `powerDesc` |
| `page` | `1` to `200`. The first page is `1`. |

Python uses snake_case for these (`body_type`, `year_from`, `price_to`); TypeScript uses the API's own camelCase.

## Response shape

A one-market search returns:

```jsonc
{
  "total": 1234,        // matches across all pages, or null
  "pages": 62,          // or null
  "page": 1,
  "fetchedAt": "2026-01-01T00:00:00.000Z",
  "rows": [ /* up to 20 rows */ ]
}
```

`total` and `pages` are `null` when a market does not publish them. `rows` is always an array.

A row is the same thirteen fields in every market:

| Field | Type | |
|---|---|---|
| `id` | string | The listing id. Pass it to `listing()`. |
| `src` | string | Source key |
| `cc` | string | Market, ISO 3166 alpha-2 |
| `t` | string | Title as the seller wrote it |
| `p` | number | Price in the market currency |
| `cur` | string | Currency code of `p` |
| `y` | number \| null | First-registration year |
| `km` | number \| null | Mileage in kilometres |
| `f` | string \| null | `petrol` · `diesel` · `hybrid` · `electric` · `lpg` |
| `g` | string \| null | `automatic` · `manual` · `semiauto` · `cvt` |
| `city` | string \| null | Where the car stands |
| `img` | string | Lead photo URL |
| `u` | string | The original listing |

`p` is **not** converted: 19,900 with `cur` `CHF` is Swiss francs. Read `cur` before you compare prices across markets, or use the all-markets search, which adds a EUR price to each row.

## Pagination

```ts
for await (const car of client.iterCars("de", { make: "bmw" }, { maxPages: 3 })) {
  // one row at a time, pages fetched behind you
}
```

```python
for car in client.iter_cars("de", make="bmw", max_pages=3):
    ...
```

The walk stops at the last page the response names, at an empty page, at page 200, or at your `limit` (rows) or `maxPages` / `max_pages` — whichever comes first.

**Every page is one request against the daily allowance.** Three pages are three of your hundred. Pages are fetched one at a time on purpose, and you should always set a `limit` or a page cap.

## Errors

Both clients raise a typed error carrying the HTTP status and the API's own message:

```ts
import { ApiForCar, ApiForCarError } from "apiforcar-client";

try {
  await client.cars("de", { make: "bmw" });
} catch (err) {
  if (err instanceof ApiForCarError && err.status === 429) {
    // daily allowance used; it resets at midnight UTC
  } else {
    throw err;
  }
}
```

```python
from apiforcar_client import ApiForCar, ApiForCarError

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
| `0` | No response arrived: the client timed out (`code` is `TIMEOUT`) |

The error carries `status`, `message` and `body` (the parsed response). Nothing is retried for you: a `429` will not clear before midnight UTC, and retrying it only makes more requests.

A market that is briefly unreachable answers with an error rather than an empty list, so an outage is never mistaken for zero cars.

## Development

```bash
# TypeScript — 28 tests
cd js && npm install && npm test

# Python — 28 tests
cd python && python -m unittest discover -s tests
```

Tests run against a stubbed transport — no key and no network needed.

## Links

- API, docs and free key: [apiforcar.com](https://www.apiforcar.com)
- Made by [Shega](https://shega.dev/) · [Shend Llapashtica](https://github.com/ShendLlapashtica)

If this saves you time, a star helps other developers find it. Bugs and missing markets: [open an issue](https://github.com/ShendLlapashtica/apiforcar-client/issues).

## License

MIT © Shend Llapashtica
