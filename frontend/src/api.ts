export interface TripInput {
  start: string;
  finish: string;
  start_fuel_percent: number;
  stop_penalty_usd: number;
  reserve_miles: number;
}

export interface Place {
  label: string;
  latitude: number;
  longitude: number;
}

export interface FuelStop {
  sequence: number;
  is_departure_fill: boolean;
  price_is_estimate: boolean;
  route_mile: number;
  price_per_gallon: number;
  gallons: number;
  cost: number;
  station: {
    id: number;
    name: string;
    address: string;
    city: string;
    state: string;
    latitude: number;
    longitude: number;
  };
}

export interface FuelPlan {
  origin: Place;
  destination: Place;
  route: {
    distance_miles: number;
    duration_hours: number;
    geometry: { type: "LineString"; coordinates: [number, number][] };
  };
  fuel_stops: FuelStop[];
  summary: {
    total_fuel_cost: number;
    total_gallons_purchased: number;
    number_of_stops: number;
    estimated_savings_vs_average: number;
  };
  meta: { external_api_calls: number; assumptions: string[] };
  map_url: string;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

/**
 * Where the Django API lives. Empty means same origin, which is what the dev
 * server proxy and a reverse proxy provide; in production set VITE_API_URL to
 * the API deployment, e.g. https://fuelroute-api.vercel.app
 */
export const apiBase = (): string => (import.meta.env.VITE_API_URL ?? "").replace(/\/+$/, "");

async function request<T>(path: string, apiKey: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${apiBase()}${path}`, {
    ...init,
    headers: { ...init.headers, ...(apiKey && { "X-API-Key": apiKey }) },
  });
  const body = await response.json().catch(() => null);
  if (!response.ok || !body) {
    throw new ApiError(
      body?.error?.message ?? "The server could not be reached. Please try again.",
      response.status,
    );
  }
  return body as T;
}

export const createFuelPlan = (trip: TripInput, apiKey = "") =>
  request<FuelPlan>("/api/v1/fuel-plans/", apiKey, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(trip),
  });

export const nearestPlace = async ([lat, lon]: [number, number], apiKey = "") =>
  (
    await request<{ label: string }>(
      `/api/v1/places/nearest/?lat=${lat.toFixed(5)}&lon=${lon.toFixed(5)}`,
      apiKey,
    )
  ).label;
