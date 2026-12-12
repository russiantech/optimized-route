import { afterEach, describe, expect, it, vi } from "vitest";

import { apiBase, createFuelPlan, nearestPlace } from "../api";

const trip = {
  start: "A", finish: "B", start_fuel_percent: 0, stop_penalty_usd: 5, reserve_miles: 0,
};

const reply = () => new Response(JSON.stringify({ label: "x" }));
const stubFetch = () => {
  const fetchMock = vi.fn(async (_url: string, _init?: RequestInit) => reply());
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
};

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("API address", () => {
  it("is same-origin by default, which the dev proxy serves", () => {
    vi.stubEnv("VITE_API_URL", "");
    expect(apiBase()).toBe("");
  });

  it("comes from VITE_API_URL, without a trailing slash", () => {
    vi.stubEnv("VITE_API_URL", "https://fuelroute-api.vercel.app/");
    expect(apiBase()).toBe("https://fuelroute-api.vercel.app");
  });

  it("is used for every request", async () => {
    vi.stubEnv("VITE_API_URL", "https://api.example.test");
    const fetchMock = stubFetch();
    await createFuelPlan(trip);
    await nearestPlace([35, -101]);
    const urls = fetchMock.mock.calls.map(([url]) => url);
    expect(urls[0]).toBe("https://api.example.test/api/v1/fuel-plans/");
    expect(urls[1]).toMatch(/^https:\/\/api\.example\.test\/api\/v1\/places\/nearest\/\?lat=35/);
  });

  it("sends the API key only when one is given", async () => {
    const fetchMock = stubFetch();
    await nearestPlace([35, -101], "secret");
    await nearestPlace([35, -101]);
    const headers = fetchMock.mock.calls.map(([, init]) => init?.headers);
    expect(headers[0]).toMatchObject({ "X-API-Key": "secret" });
    expect(headers[1]).not.toHaveProperty("X-API-Key");
  });
});
