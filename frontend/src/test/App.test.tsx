import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../App";
import type { FuelPlan } from "../api";

// Leaflet needs a real canvas; the map is verified in a browser instead.
vi.mock("../components/RouteMap", () => ({
  default: ({ onPick }: { onPick: (position: [number, number]) => void }) => (
    <button onClick={() => onPick([35.222, -101.8313])}>map click</button>
  ),
}));

const plan: FuelPlan = {
  origin: { label: "Dallas, TX", latitude: 32.8, longitude: -96.8 },
  destination: { label: "Denver, CO", latitude: 39.7, longitude: -105 },
  route: {
    distance_miles: 780,
    duration_hours: 11.5,
    geometry: { type: "LineString", coordinates: [] },
  },
  fuel_stops: [
    {
      sequence: 1,
      is_departure_fill: true,
      price_is_estimate: false,
      route_mile: 0,
      price_per_gallon: 3.1,
      gallons: 50,
      cost: 155,
      station: {
        id: 7, name: "Lone Star Plaza", address: "I-35", city: "Dallas", state: "TX",
        latitude: 32.8, longitude: -96.8,
      },
    },
  ],
  summary: {
    total_fuel_cost: 241.8,
    total_gallons_purchased: 78,
    number_of_stops: 0,
    estimated_savings_vs_average: 12.5,
  },
  meta: { external_api_calls: 1, assumptions: ["Prices are USD per gallon."] },
  map_url: "http://testserver/map",
};

const respond = (body: unknown, status = 200) =>
  vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status }));

async function submit() {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText(/^start$/i), "Dallas, TX");
  await user.type(screen.getByLabelText(/^finish$/i), "Denver, CO");
  await user.click(screen.getByRole("button", { name: /plan route/i }));
}

describe("App", () => {
  beforeEach(() => render(<App />));
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("will not submit until both places are entered", () => {
    expect(screen.getByRole("button", { name: /plan route/i })).toBeDisabled();
  });

  it("posts the trip and shows the cost and stops", async () => {
    const fetchMock = respond(plan);
    vi.stubGlobal("fetch", fetchMock);
    await submit();

    expect(await screen.findByText("$241.80")).toBeInTheDocument();
    expect(screen.getByText("Lone Star Plaza")).toBeInTheDocument();
    const [url, options] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/v1/fuel-plans/");
    expect(JSON.parse(options.body)).toMatchObject({
      start: "Dallas, TX", finish: "Denver, CO", start_fuel_percent: 0,
    });
  });

  it("shows the API's error message", async () => {
    vi.stubGlobal(
      "fetch",
      respond({ error: { code: "no_route", message: "No drivable route was found." } }, 422),
    );
    await submit();
    expect(await screen.findByRole("alert")).toHaveTextContent("No drivable route was found.");
  });

  it("asks for an API key only when the server requires one", async () => {
    expect(screen.queryByLabelText(/api key/i)).not.toBeInTheDocument();
    vi.stubGlobal(
      "fetch",
      respond({ error: { code: "unauthorized", message: "A key is required." } }, 401),
    );
    await submit();
    expect(await screen.findByLabelText(/api key/i)).toBeInTheDocument();
  });

  it("fills start then finish from map clicks and plans with coordinates", async () => {
    const fetchMock = vi.fn(async (url: string) =>
      new Response(
        JSON.stringify(url.includes("/places/") ? { label: "Near Amarillo, TX" } : plan),
      ),
    );
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "map click" }));
    await user.click(screen.getByRole("button", { name: "map click" }));
    expect(await screen.findAllByDisplayValue("Near Amarillo, TX")).toHaveLength(2);
    expect(screen.getByLabelText(/^start$/i)).toHaveValue("Near Amarillo, TX");
    expect(screen.getByLabelText(/^finish$/i)).toHaveValue("Near Amarillo, TX");

    await user.click(screen.getByRole("button", { name: /plan route/i }));
    const post = fetchMock.mock.calls.find(([url]) => url.endsWith("/fuel-plans/")) as unknown as [
      string,
      RequestInit,
    ];
    expect(JSON.parse(post[1].body as string).start).toBe("35.22200,-101.83130");
  });

  it("rejects a point outside the USA", async () => {
    vi.stubGlobal(
      "fetch",
      respond({ error: { code: "outside_usa", message: "That point is not in the USA." } }, 422),
    );
    await userEvent.setup().click(screen.getByRole("button", { name: "map click" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("not in the USA");
    expect(screen.getByLabelText(/^start$/i)).toHaveValue("");
  });

  it("uses the device location as the start", async () => {
    vi.stubGlobal("fetch", respond({ label: "Near Dallas, TX" }));
    vi.stubGlobal("navigator", {
      ...navigator,
      geolocation: {
        getCurrentPosition: (done: PositionCallback) =>
          done({ coords: { latitude: 32.78, longitude: -96.8 } } as GeolocationPosition),
      },
    });
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /use my location/i }));
    expect(await screen.findByDisplayValue("Near Dallas, TX")).toBeInTheDocument();
  });
});

