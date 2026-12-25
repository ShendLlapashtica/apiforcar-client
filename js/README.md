# apiforcar-client

TypeScript client for the **[apiforcar](https://www.apiforcar.com)** used-car listings API.

A thin wrapper around `fetch`: one method per endpoint, typed from the published OpenAPI document. It does not cache, retry or hide anything.

```bash
git clone https://github.com/ShendLlapashtica/apiforcar-client
(cd apiforcar-client/js && npm install && npm run build)
npm install ./apiforcar-client/js
```

Fully typed, ESM, **zero runtime dependencies**, Node 18+.

The list of countries changes; see [/coverage](https://www.apiforcar.com/coverage) for the markets that are live today.

## Keys and the free tier

**The free tier is 100 requests a day.** Past the daily allowance the API answers `429` until midnight UTC.

The API reads your key from the `x-api-key` header. Get a free key at [apiforcar.com/get-key](https://www.apiforcar.com/get-key): enter your email, no card needed, and it is mailed to you. Pass the key as `apiKey` and the client sends the header for you.

## Quick start

```ts
import { ApiForCar } from "apiforcar-client";

const client = new ApiForCar({ apiKey: process.env.APIFORCAR_KEY });

const { total, rows } = await client.cars("ch", { make: "bmw", sort: "priceAsc" });

console.log(`${total} matches`);
for (const car of rows) console.log(car.t, car.p, car.cur, car.u);
```

## Examples

### One market with filters

```ts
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

### All markets at once

```ts
const body = await client.allMarkets({ yearFrom: 2020, priceTo: 15000, page: 1 });

console.log(body); // each row adds its market, a flag and a EUR price
```

### One listing by id

```ts
const id = "paste-an-id-from-a-search-result";
const body = await client.listing("fr", id);

console.log(body);
```

The last two print the whole body on purpose. The OpenAPI document declares the fields of a one-market search and of a row, and nothing more, so that is all this client puts types on. Everything else comes back exactly as the API sent it, typed `Record<string, unknown>`.

## Methods

| Method | Request | What it does |
|---|---|---|
| `cars(cc, params?)` | `GET /{cc}/cars` | Search one market. 20 rows a page. |
| `allMarkets(params?)` | `GET /cars` | Search every live market at once. |
| `listing(cc, id)` | `GET /{cc}/listing?id=` | One car in full. |
| `makes(cc)` | `GET /{cc}/makes` | Every make the market publishes, with its key. |
| `models(cc, make)` | `GET /{cc}/models?make=` | Model groups for one make, with counts. |
| `fx()` | `GET /fx` | The day's exchange rates, EUR base. |
| `health()` | `GET /health` | Which markets are live. |
| `iterCars(cc, params?, { limit, maxPages })` | `GET /{cc}/cars`, page by page | Async iterator over rows. |

Constructor options: `apiKey`, `baseUrl`, `timeoutMs` (default 15000) and `fetch` (to inject your own).

## Search parameters

`make` · `model` · `fuel` (`petrol`/`diesel`/`hybrid`/`electric`/`lpg`) · `transmission` (`automatic`/`manual`/`semiauto`/`cvt`) · `bodyType` (`saloon`/`estate`/`suv`/`coupe`/`cabriolet`/`minivan`/`pickup`/`small-car`) · `color` · `yearFrom` / `yearTo` · `priceFrom` / `priceTo` (the market's **own currency**) · `mileageFrom` / `mileageTo` (km) · `sort` (`relevance`/`priceAsc`/`priceDesc`/`kmAsc`/`yearDesc`/`newest`/`powerDesc`) · `page` (1 to 200).

## The row

`id` · `src` · `cc` · `t` (title) · `p` (price) · `cur` (currency of `p`) · `y` (year) · `km` · `f` (fuel) · `g` (gearbox) · `city` · `img` · `u` (the original listing). `y`, `km`, `f`, `g` and `city` can be `null`.

`p` is **not** converted: read `cur` before you compare prices across markets.

## Pagination

```ts
for await (const car of client.iterCars("de", { make: "bmw" }, { maxPages: 3 })) {
  // one row at a time, pages fetched behind you
}
```

**Every page is one request against the daily allowance.** Pages are fetched one at a time on purpose; always set `limit` or `maxPages`.

## Errors

```ts
import { ApiForCarError } from "apiforcar-client";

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

| Status | Meaning |
|---|---|
| `401` | Missing or unknown key — it goes in the `x-api-key` header |
| `404` | Unknown route |
| `429` | Daily allowance used; resets at midnight UTC |
| `5xx` | The API could not answer |
| `0` | The client timed out (`code` is `"TIMEOUT"`) |

Nothing is retried for you.

Full reference: [apiforcar.com/docs](https://www.apiforcar.com/docs) · [Quick-starts](https://www.apiforcar.com/quickstart) · [Coverage](https://www.apiforcar.com/coverage) · [OpenAPI spec](https://www.apiforcar.com/openapi.json)

## Links

- Python client: [`apiforcar-client` on PyPI](https://pypi.org/project/apiforcar-client/)
- Source: [github.com/ShendLlapashtica/apiforcar-client](https://github.com/ShendLlapashtica/apiforcar-client)

MIT © Shend Llapashtica
