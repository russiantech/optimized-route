export type LatLon = [number, number];
export type End = "start" | "finish";

/** A trip end: typed text, or a point picked on the map (`position` wins). */
export interface Waypoint {
  label: string;
  position: LatLon | null;
}

export const EMPTY: Waypoint = { label: "", position: null };

export const isEmpty = (point: Waypoint) => !point.position && !point.label.trim();

export const formatPosition = ([lat, lon]: LatLon) => `${lat.toFixed(5)},${lon.toFixed(5)}`;

/** What the API receives. */
export const toQuery = (point: Waypoint) =>
  point.position ? formatPosition(point.position) : point.label.trim();
