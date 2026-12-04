/**
 * Tests run against a stub fetch rather than the live API, so they need no
 * key and no network. What is worth testing here is the thin layer the client
 * adds: the URL and query string it builds, the header it sends, the error
 * mapping and the pagination stop conditions.
 */
import assert from "node:assert/strict";
import test from "node:test";

import { ApiForCar, ApiForCarError, DEFAULT_BASE_URL } from "../dist/index.js";

/** Not a key: a made-up value to see where the client puts one. */
const PLACEHOLDER = ["not", "a", "real", "value"].join("-");

/** A row with the thirteen fields the OpenAPI document declares. */
const ROW = {
  id: "1001",
  src: "as24",
  cc: "ch",
  t: "2020 Example Car",
  p: 19900,
  cur: "CHF",
  y: 2020,
  km: 42000,
  f: "diesel",
  g: "automatic",
  city: "Bern",
  img: "https://example.test/1001.jpg",
  u: "https://example.test/listing/1001",
};

const rows = (n, from = 0) =>
  Array.from({ length: n }, (_, i) => ({ ...ROW, id: String(from + i) }));

/** Builds a fetch stub that records calls and replays canned responses. */
function stub(responses) {
  const calls = [];
  const queue = Array.isArray(responses) ? [...responses] : [responses];
  const fetchImpl = async (url, init) => {
    calls.push({ url: new URL(url), headers: init.headers });
    const next = queue.length > 1 ? queue.shift() : queue[0];
    const text = typeof next.text === "string" ? next.text : JSON.stringify(next.body ?? {});
    return new Response(text, {
      status: next.status ?? 200,
      headers: { "content-type": "application/json" },
    });
  };
  return { fetchImpl, calls };
}

/* ---- URL and query string ---------------------------------------- */

test("cars() builds /{cc}/cars with the API's own parameter names", async () => {
  const { fetchImpl, calls } = stub({ body: { total: 0, pages: 0, page: 1, rows: [] } });
  const client = new ApiForCar({ fetch: fetchImpl });

  await client.cars("de", {
    make: "bmw",
    model: "3-series",
    fuel: "diesel",
    transmission: "automatic",
    bodyType: "estate",
    color: "black",
    yearFrom: 2019,
    yearTo: 2023,
    priceFrom: 5000,
    priceTo: 20000,
    mileageFrom: 0,
    mileageTo: 90000,
    sort: "priceAsc",
    page: 2,
  });

  const { url } = calls[0];
  assert.equal(url.origin + url.pathname, "https://www.apiforcar.com/v1/de/cars");
  assert.deepEqual(Object.fromEntries(url.searchParams), {
    make: "bmw",
    model: "3-series",
    fuel: "diesel",
    transmission: "automatic",
    bodyType: "estate",
    color: "black",
    yearFrom: "2019",
    yearTo: "2023",
    priceFrom: "5000",
    priceTo: "20000",
    mileageFrom: "0",
    mileageTo: "90000",
    sort: "priceAsc",
    page: "2",
  });
});

test("undefined, null and empty params are dropped; zero is kept", async () => {
  const { fetchImpl, calls } = stub({ body: { rows: [] } });
  const client = new ApiForCar({ fetch: fetchImpl });

  await client.cars("fr", { make: "bmw", model: undefined, fuel: null, color: "", mileageFrom: 0 });

  assert.equal(calls[0].url.search, "?make=bmw&mileageFrom=0");
});

test("values are percent-encoded", async () => {
  const { fetchImpl, calls } = stub({ body: {} });
  const client = new ApiForCar({ fetch: fetchImpl });

  await client.listing("fr", "a b&c=d/é");

  assert.equal(calls[0].url.pathname, "/v1/fr/listing");
  assert.equal(calls[0].url.searchParams.get("id"), "a b&c=d/é");
  assert.ok(calls[0].url.search.startsWith("?id=a+b%26c%3Dd%2F"));
});

test("each endpoint maps to its path", async () => {
  const { fetchImpl, calls } = stub({ body: {} });
  const client = new ApiForCar({ fetch: fetchImpl });

  await client.allMarkets({ yearFrom: 2020, priceTo: 15000, page: 1 });
  await client.listing("ch", "20892153");
  await client.makes("pl");
  await client.models("pl", "skoda");
  await client.fx();
  await client.health();

  assert.deepEqual(
    calls.map((c) => c.url.pathname + c.url.search),
    [
      "/v1/cars?yearFrom=2020&priceTo=15000&page=1",
      "/v1/ch/listing?id=20892153",
      "/v1/pl/makes",
      "/v1/pl/models?make=skoda",
      "/v1/fx",
      "/v1/health",
    ],
  );
});

test("a market code cannot change the path", async () => {
  const { fetchImpl, calls } = stub({ body: {} });
  const client = new ApiForCar({ fetch: fetchImpl });

  await client.makes("de/../x");

  assert.equal(calls[0].url.pathname, "/v1/de%2F..%2Fx/makes");
});

test("a missing market, id or make fails before any request", async () => {
  const { fetchImpl, calls } = stub({ body: {} });
  const client = new ApiForCar({ fetch: fetchImpl });

  await assert.rejects(() => client.cars(""), /market code/);
  await assert.rejects(() => client.listing("ch", ""), /id is required/);
  await assert.rejects(() => client.models("ch", ""), /make is required/);
  assert.equal(calls.length, 0);
});

test("baseUrl can be overridden and a trailing slash is trimmed", async () => {
  const { fetchImpl, calls } = stub({ body: {} });
  const client = new ApiForCar({ baseUrl: "https://example.test/api/", fetch: fetchImpl });

  await client.fx();

  assert.equal(client.baseUrl, "https://example.test/api");
  assert.equal(calls[0].url.href, "https://example.test/api/fx");
  assert.equal(DEFAULT_BASE_URL, "https://www.apiforcar.com/v1");
});

/* ---- the key ------------------------------------------------------ */

test("the key goes out as x-api-key, and never in the URL", async () => {
  const { fetchImpl, calls } = stub({ body: {} });
  const client = new ApiForCar({ apiKey: PLACEHOLDER, fetch: fetchImpl });

  await client.health();

  assert.equal(calls[0].headers["x-api-key"], PLACEHOLDER);
  assert.ok(!calls[0].url.href.includes(PLACEHOLDER));
});

test("accepts a bare key string", async () => {
  const original = globalThis.fetch;
  const { fetchImpl, calls } = stub({ body: {} });
  globalThis.fetch = fetchImpl;
  try {
    await new ApiForCar(PLACEHOLDER).fx();
  } finally {
    globalThis.fetch = original;
  }
  assert.equal(calls[0].headers["x-api-key"], PLACEHOLDER);
});

test("without a key no x-api-key header is sent", async () => {
  const { fetchImpl, calls } = stub({ body: {} });
  const client = new ApiForCar({ fetch: fetchImpl });

  await client.health();

  assert.ok(!("x-api-key" in calls[0].headers));
});

/* ---- responses ---------------------------------------------------- */

test("cars() returns the declared envelope and keeps undeclared fields", async () => {
  const { fetchImpl } = stub({
    body: {
      total: 41,
      pages: 3,
      page: 2,
      fetchedAt: "2026-01-01T00:00:00.000Z",
      rows: [ROW],
      somethingElse: "kept",
    },
  });
  const page = await new ApiForCar({ fetch: fetchImpl }).cars("ch", { page: 2 });

  assert.equal(page.total, 41);
  assert.equal(page.pages, 3);
  assert.equal(page.page, 2);
  assert.equal(page.fetchedAt, "2026-01-01T00:00:00.000Z");
  assert.deepEqual(page.rows, [ROW]);
  assert.equal(page.somethingElse, "kept");
});

test("total and pages stay null when the market does not publish them", async () => {
  const { fetchImpl } = stub({ body: { total: null, pages: null, page: 1, rows: [ROW] } });
  const page = await new ApiForCar({ fetch: fetchImpl }).cars("bg");

  assert.equal(page.total, null);
  assert.equal(page.pages, null);
});

test("a missing envelope still yields an iterable page", async () => {
  const { fetchImpl } = stub({ text: "null" });
  const page = await new ApiForCar({ fetch: fetchImpl }).cars("ch", { page: 4 });

  assert.deepEqual(page, { total: null, pages: null, page: 4, rows: [] });
});

test("endpoints without a declared schema return the body untouched", async () => {
  const body = { base: "EUR", perUnit: { EUR: 1, CHF: 1.05 }, anything: [1, 2, 3] };
  const { fetchImpl } = stub({ body });

  assert.deepEqual(await new ApiForCar({ fetch: fetchImpl }).fx(), body);
});

/* ---- errors ------------------------------------------------------- */

test("401 surfaces as a typed error carrying the API's own message", async () => {
  const { fetchImpl, calls } = stub({ status: 401, body: { error: "Unknown key" } });
  const client = new ApiForCar({ apiKey: PLACEHOLDER, fetch: fetchImpl });

  await assert.rejects(
    () => client.cars("ch"),
    (err) => {
      assert.ok(err instanceof ApiForCarError);
      assert.ok(err instanceof Error);
      assert.equal(err.name, "ApiForCarError");
      assert.equal(err.status, 401);
      assert.equal(err.message, "Unknown key");
      assert.equal(err.code, null);
      assert.deepEqual(err.body, { error: "Unknown key" });
      return true;
    },
  );
  assert.equal(calls.length, 1, "an error is never retried");
});

test("401 with no error field gets a message naming the header", async () => {
  const { fetchImpl } = stub({ status: 401, body: {} });

  await assert.rejects(
    () => new ApiForCar({ fetch: fetchImpl }).health(),
    (err) => err.status === 401 && /x-api-key/.test(err.message),
  );
});

test("429 is the daily allowance and is not retried", async () => {
  const { fetchImpl, calls } = stub({ status: 429, text: "" });
  const client = new ApiForCar({ fetch: fetchImpl });

  await assert.rejects(
    () => client.cars("de"),
    (err) => {
      assert.ok(err instanceof ApiForCarError);
      assert.equal(err.status, 429);
      assert.match(err.message, /midnight UTC/);
      assert.equal(err.body, null);
      return true;
    },
  );
  assert.equal(calls.length, 1);
});

test("5xx surfaces with its status, JSON body or not", async () => {
  for (const [status, response, message, body] of [
    [500, { body: { error: "Market unreachable" } }, "Market unreachable", { error: "Market unreachable" }],
    [502, { text: "<html>Bad gateway</html>" }, "apiforcar returned HTTP 502", "<html>Bad gateway</html>"],
    [503, { text: "" }, "apiforcar returned HTTP 503", null],
  ]) {
    const { fetchImpl, calls } = stub({ status, ...response });
    await assert.rejects(
      () => new ApiForCar({ fetch: fetchImpl }).allMarkets(),
      (err) => {
        assert.ok(err instanceof ApiForCarError);
        assert.equal(err.status, status);
        assert.equal(err.message, message);
        assert.deepEqual(err.body, body);
        return true;
      },
    );
    assert.equal(calls.length, 1, "a 5xx is not retried");
  }
});

test("404 keeps the whole body so the caller can read it", async () => {
  const body = { error: "Not found", routes: ["/cars"] };
  const { fetchImpl } = stub({ status: 404, body });

  await assert.rejects(
    () => new ApiForCar({ fetch: fetchImpl }).makes("xx"),
    (err) => err.status === 404 && err.message === "Not found" && err.body.routes.length === 1,
  );
});

test("a timeout surfaces as status 0 with code TIMEOUT", async () => {
  const fetchImpl = (_url, init) =>
    new Promise((_resolve, reject) => {
      init.signal.addEventListener("abort", () => {
        const err = new Error("aborted");
        err.name = "AbortError";
        reject(err);
      });
    });
  const client = new ApiForCar({ fetch: fetchImpl, timeoutMs: 5 });

  await assert.rejects(
    () => client.health(),
    (err) => err instanceof ApiForCarError && err.status === 0 && err.code === "TIMEOUT",
  );
});

test("a network failure is passed through, not dressed up", async () => {
  const boom = new TypeError("fetch failed");
  const client = new ApiForCar({ fetch: async () => { throw boom; } });

  await assert.rejects(() => client.health(), (err) => err === boom);
});

/* ---- pagination --------------------------------------------------- */

async function collect(iterator) {
  const out = [];
  for await (const row of iterator) out.push(row);
  return out;
}

test("iterCars walks pages from 1 and stops at the last page named", async () => {
  const { fetchImpl, calls } = stub([
    { body: { total: 50, pages: 3, page: 1, rows: rows(20, 0) } },
    { body: { total: 50, pages: 3, page: 2, rows: rows(20, 20) } },
    { body: { total: 50, pages: 3, page: 3, rows: rows(10, 40) } },
    { body: { total: 50, pages: 3, page: 4, rows: rows(20, 99) } },
  ]);
  const client = new ApiForCar({ fetch: fetchImpl });

  const all = await collect(client.iterCars("ch", { make: "bmw" }));

  assert.equal(all.length, 50);
  assert.deepEqual(all.map((r) => r.id), rows(50).map((r) => r.id));
  assert.deepEqual(calls.map((c) => c.url.search), [
    "?make=bmw&page=1",
    "?make=bmw&page=2",
    "?make=bmw&page=3",
  ]);
});

test("iterCars does not stop at a short page that is not the last", async () => {
  const { fetchImpl, calls } = stub([
    { body: { pages: 2, page: 1, rows: rows(17, 0) } },
    { body: { pages: 2, page: 2, rows: rows(20, 17) } },
  ]);

  const all = await collect(new ApiForCar({ fetch: fetchImpl }).iterCars("ch"));

  assert.equal(all.length, 37);
  assert.equal(calls.length, 2);
});

test("iterCars stops at an empty page when the page count is unknown", async () => {
  const { fetchImpl, calls } = stub([
    { body: { total: null, pages: null, page: 1, rows: rows(20, 0) } },
    { body: { total: null, pages: null, page: 2, rows: rows(5, 20) } },
    { body: { total: null, pages: null, page: 3, rows: [] } },
  ]);

  const all = await collect(new ApiForCar({ fetch: fetchImpl }).iterCars("bg"));

  assert.equal(all.length, 25);
  assert.equal(calls.length, 3);
});

test("iterCars stops at limit without fetching another page", async () => {
  const { fetchImpl, calls } = stub({ body: { pages: 100, rows: rows(20) } });

  const some = await collect(
    new ApiForCar({ fetch: fetchImpl }).iterCars("de", {}, { limit: 20 }),
  );

  assert.equal(some.length, 20);
  assert.equal(calls.length, 1);
});

test("iterCars honours maxPages", async () => {
  const { fetchImpl, calls } = stub({ body: { pages: 100, rows: rows(20) } });

  const some = await collect(
    new ApiForCar({ fetch: fetchImpl }).iterCars("de", {}, { maxPages: 2 }),
  );

  assert.equal(some.length, 40);
  assert.equal(calls.length, 2);
});

test("iterCars starts at params.page and never asks past page 200", async () => {
  const { fetchImpl, calls } = stub({ body: { pages: null, rows: rows(20) } });

  await collect(new ApiForCar({ fetch: fetchImpl }).iterCars("de", { page: 199 }));

  assert.deepEqual(calls.map((c) => c.url.searchParams.get("page")), ["199", "200"]);
});

test("iterCars lets an error from a later page reach the caller", async () => {
  const { fetchImpl } = stub([
    { body: { pages: 5, rows: rows(20) } },
    { status: 429, body: { error: "Daily allowance used" } },
  ]);
  const seen = [];

  await assert.rejects(
    async () => {
      for await (const row of new ApiForCar({ fetch: fetchImpl }).iterCars("de")) seen.push(row);
    },
    (err) => err instanceof ApiForCarError && err.status === 429,
  );
  assert.equal(seen.length, 20, "rows read before the error were still delivered");
});
