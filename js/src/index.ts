/**
 * Client for the apiforcar API — used-car listings as JSON, the same row in
 * every market.
 *
 * A thin wrapper around `fetch`: one method per endpoint, typed from the
 * published OpenAPI document. It does not cache, retry or reshape anything.
 * Where the OpenAPI document declares no response schema, the method returns
 * the JSON body as it arrived.
 *
 * Docs: https://www.apiforcar.com/docs
 * OpenAPI: https://www.apiforcar.com/openapi.json
 */

/**
 * Market codes the OpenAPI document listed when this client was written.
 *
 * The list changes — https://www.apiforcar.com/coverage has the current one —
 * so any other string is accepted too and passed through as it is.
 */
export type Market =
  | "ch"
  | "ca"
  | "fr"
  | "gb"
  | "de"
  | "at"
  | "be"
  | "bg"
  | "cn"
  | "it"
  | "lt"
  | "lu"
  | "ma"
  | "nl"
  | "pl"
  | "pt"
  | "ro"
  | "si"
  | "es"
  | "se"
  | "ua"
  | (string & {});

export type Fuel = "petrol" | "diesel" | "hybrid" | "electric" | "lpg" | (string & {});

export type Transmission = "automatic" | "manual" | "semiauto" | "cvt" | (string & {});

export type BodyType =
  | "saloon"
  | "estate"
  | "suv"
  | "coupe"
  | "cabriolet"
  | "minivan"
  | "pickup"
  | "small-car"
  | (string & {});

export type Sort =
  | "relevance"
  | "priceAsc"
  | "priceDesc"
  | "kmAsc"
  | "yearDesc"
  | "newest"
  | "powerDesc"
  | (string & {});

/**
 * One list row: the thirteen fields the OpenAPI document declares.
 *
 * The names are the API's own short ones. Anything else a response carries is
 * still on the object, untyped.
 */
export interface Row {
  /** The source's own listing id. Pass it to `listing()`. */
  id: string;
  /** Source key, e.g. "as24", "atca", "otomoto". */
  src: string;
  /** Market, ISO 3166 alpha-2. */
  cc: string;
  /** Title as the seller wrote it. */
  t: string;
  /** Price in the market currency — see `cur`. Not converted. */
  p: number;
  /** Currency code of `p`. */
  cur: string;
  /** First-registration year. */
  y: number | null;
  /** Mileage in kilometres. */
  km: number | null;
  /** petrol · diesel · hybrid · electric · lpg */
  f: string | null;
  /** automatic · manual · semiauto · cvt */
  g: string | null;
  /** Where the car stands. */
  city: string | null;
  /** Lead photo URL. */
  img: string;
  /** The original listing on the source site. */
  u: string;
  [key: string]: unknown;
}

/** Every filter the two search endpoints accept. All optional. */
export interface CarSearch {
  /** Make key, e.g. "bmw", "mercedes-benz", "volkswagen". See `makes()`. */
  make?: string;
  /** Model-group key, e.g. "x5", "3-series", "golf". See `models()`. */
  model?: string;
  fuel?: Fuel;
  transmission?: Transmission;
  bodyType?: BodyType;
  /** black · white · gray · silver · blue · red · green · … */
  color?: string;
  /** First-registration year range. */
  yearFrom?: number;
  yearTo?: number;
  /** In the market's own currency. */
  priceFrom?: number;
  priceTo?: number;
  /** Kilometres. */
  mileageFrom?: number;
  mileageTo?: number;
  sort?: Sort;
  /** 1 to 200. The first page is 1. */
  page?: number;
}

/** One page of a one-market search, as `GET /{cc}/cars` declares it. */
export interface MarketPage {
  /** Matches across all pages, or null when the market does not publish it. */
  total: number | null;
  /** Number of pages, or null when the market does not publish it. */
  pages: number | null;
  /** This page. The first page is 1. */
  page: number;
  /** ISO date-time of the read. */
  fetchedAt?: string;
  /** The rows on this page. Always an array. */
  rows: Row[];
  [key: string]: unknown;
}

/**
 * A JSON object the OpenAPI document does not describe field by field.
 *
 * Returned by `allMarkets()`, `listing()`, `makes()`, `models()`, `fx()` and
 * `health()`: the body is handed back exactly as the API sent it.
 */
export type JsonObject = Record<string, unknown>;

/**
 * An error response from the API.
 *
 * `status` is the HTTP code and is the thing worth branching on: 401 means
 * the key is missing or unknown, 429 means the daily allowance is used (it
 * resets at midnight UTC), 5xx means the API or a market could not answer.
 */
export class ApiForCarError extends Error {
  /** HTTP status, or 0 when no response arrived (a timeout). */
  readonly status: number;
  /** "TIMEOUT" when the client gave up waiting; otherwise null. */
  readonly code: string | null;
  /** The parsed response body, if there was one. */
  readonly body: unknown;

  constructor(status: number, message: string, code: string | null, body: unknown) {
    super(message);
    this.name = "ApiForCarError";
    this.status = status;
    this.code = code;
    this.body = body;
  }
}

export interface ApiForCarOptions {
  /**
   * Your key, sent as the `x-api-key` header. Left out, no key header is sent.
   * Keys are issued by a person: https://www.apiforcar.com/contact
   */
  apiKey?: string;
  /** Default https://www.apiforcar.com/v1. */
  baseUrl?: string;
  /** Abort a request after this many milliseconds. Default 15000. */
  timeoutMs?: number;
  /** Inject a fetch implementation, e.g. for tests. */
  fetch?: typeof globalThis.fetch;
}

export const DEFAULT_BASE_URL = "https://www.apiforcar.com/v1";

/** The highest page number the search endpoints accept. */
export const MAX_PAGE = 200;

/** Client for the apiforcar API. */
export class ApiForCar {
  readonly baseUrl: string;
  private readonly apiKey: string | null;
  private readonly timeoutMs: number;
  private readonly fetchImpl: typeof globalThis.fetch;

  constructor(options: ApiForCarOptions | string = {}) {
    const opts: ApiForCarOptions =
      typeof options === "string" ? { apiKey: options } : (options ?? {});

    this.apiKey = opts.apiKey ? opts.apiKey : null;
    this.baseUrl = (opts.baseUrl ?? DEFAULT_BASE_URL).replace(/\/+$/, "");
    this.timeoutMs = opts.timeoutMs ?? 15_000;

    const f = opts.fetch ?? globalThis.fetch;
    if (typeof f !== "function") {
      throw new Error("ApiForCar: no fetch available. Use Node 18+, or pass { fetch }.");
    }
    this.fetchImpl = f;
  }

  /**
   * Search one market — `GET /{cc}/cars`.
   *
   * Prices and price filters are in the market's own currency. A page holds
   * up to 20 rows.
   */
  async cars(cc: Market, params: CarSearch = {}): Promise<MarketPage> {
    const body = await this.request<Partial<MarketPage> | null>(
      `/${segment(cc, "cars", "cc")}/cars`,
      params as Record<string, unknown>,
    );
    const record = body && typeof body === "object" && !Array.isArray(body) ? body : {};
    // A caller iterating rows should never have to null-check it.
    return {
      ...record,
      total: typeof record.total === "number" ? record.total : null,
      pages: typeof record.pages === "number" ? record.pages : null,
      page: typeof record.page === "number" ? record.page : (params.page ?? 1),
      rows: Array.isArray(record.rows) ? record.rows : [],
    };
  }

  /**
   * Search every live market at once — `GET /cars`.
   *
   * Takes the same filters as `cars()`. The OpenAPI document does not declare
   * this response's fields, so the body comes back as it arrived.
   */
  async allMarkets(params: CarSearch = {}): Promise<JsonObject> {
    return this.request<JsonObject>("/cars", params as Record<string, unknown>);
  }

  /** One car in full — `GET /{cc}/listing?id=`. Use the `id` from a row. */
  async listing(cc: Market, id: string): Promise<JsonObject> {
    if (!id) throw new Error("ApiForCar.listing: an id is required");
    return this.request<JsonObject>(`/${segment(cc, "listing", "cc")}/listing`, { id });
  }

  /** Every make the market publishes, with its key — `GET /{cc}/makes`. */
  async makes(cc: Market): Promise<JsonObject> {
    return this.request<JsonObject>(`/${segment(cc, "makes", "cc")}/makes`, {});
  }

  /** Model groups for one make, with counts — `GET /{cc}/models?make=`. */
  async models(cc: Market, make: string): Promise<JsonObject> {
    if (!make) throw new Error("ApiForCar.models: a make is required");
    return this.request<JsonObject>(`/${segment(cc, "models", "cc")}/models`, { make });
  }

  /** The day's exchange rates, EUR base — `GET /fx`. */
  async fx(): Promise<JsonObject> {
    return this.request<JsonObject>("/fx", {});
  }

  /** Which markets are live — `GET /health`. */
  async health(): Promise<JsonObject> {
    return this.request<JsonObject>("/health", {});
  }

  /**
   * Walk the pages of a one-market search, yielding one row at a time.
   *
   * Starts at `params.page` (default 1) and stops at the last page the
   * response names, at an empty page, at page 200, or once `limit` rows or
   * `maxPages` pages have been read — whichever comes first.
   *
   * Every page is one request against your daily allowance, and pages are
   * fetched one at a time on purpose. Set `limit` or `maxPages`.
   */
  async *iterCars(
    cc: Market,
    params: CarSearch = {},
    options: { limit?: number; maxPages?: number } = {},
  ): AsyncGenerator<Row, void, undefined> {
    const limit = options.limit ?? Infinity;
    const maxPages = options.maxPages ?? Infinity;

    let page = params.page ?? 1;
    let yielded = 0;
    let read = 0;

    while (yielded < limit && read < maxPages && page <= MAX_PAGE) {
      const result = await this.cars(cc, { ...params, page });
      read += 1;
      // An empty page ends the walk; a short one does not, because a page
      // can carry fewer than 20 rows without being the last.
      if (result.rows.length === 0) return;

      for (const row of result.rows) {
        yield row;
        if (++yielded >= limit) return;
      }

      if (result.pages !== null && page >= result.pages) return;
      page += 1;
    }
  }

  private async request<T>(path: string, params: Record<string, unknown>): Promise<T> {
    const url = new URL(this.baseUrl + path);
    for (const [key, value] of Object.entries(params)) {
      if (value === undefined || value === null || value === "") continue;
      url.searchParams.set(key, String(value));
    }

    const headers: Record<string, string> = { accept: "application/json" };
    if (this.apiKey) headers["x-api-key"] = this.apiKey;

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.timeoutMs);

    let response: Response;
    try {
      response = await this.fetchImpl(url.toString(), {
        headers,
        signal: controller.signal,
      });
    } catch (cause) {
      if ((cause as Error)?.name === "AbortError") {
        throw new ApiForCarError(
          0,
          `Request to ${path} timed out after ${this.timeoutMs}ms`,
          "TIMEOUT",
          null,
        );
      }
      throw cause;
    } finally {
      clearTimeout(timer);
    }

    const text = await response.text();
    let body: unknown = null;
    try {
      body = text ? JSON.parse(text) : null;
    } catch {
      body = text;
    }

    if (!response.ok) {
      // Errors are JSON with an `error` field.
      const record = (body && typeof body === "object" ? body : {}) as Record<string, unknown>;
      const message =
        typeof record.error === "string" && record.error
          ? record.error
          : describe(response.status);
      throw new ApiForCarError(response.status, message, null, body);
    }

    return body as T;
  }
}

/** A path segment must be there, and must not be able to change the path. */
function segment(value: string, method: string, name: string): string {
  if (!value || typeof value !== "string") {
    throw new Error(`ApiForCar.${method}: a ${name} (market code) is required`);
  }
  return encodeURIComponent(value);
}

function describe(status: number): string {
  switch (status) {
    case 401:
      return "Missing or unknown API key — send it as the x-api-key header";
    case 404:
      return "Not found";
    case 429:
      return "Daily allowance used — it resets at midnight UTC";
    default:
      return `apiforcar returned HTTP ${status}`;
  }
}

export default ApiForCar;
