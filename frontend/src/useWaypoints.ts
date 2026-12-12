import { useState } from "react";

import { ApiError, nearestPlace } from "./api";
import { EMPTY, formatPosition, isEmpty, type End, type LatLon, type Waypoint } from "./waypoint";

interface Options {
  apiKey: string;
  /** Called whenever a trip end changes, so stale results can be cleared. */
  onChange: () => void;
  onError: (error: unknown) => void;
}

export function useWaypoints({ apiKey, onChange, onError }: Options) {
  const [points, setPoints] = useState<Record<End, Waypoint>>({ start: EMPTY, finish: EMPTY });
  const [armed, setArmed] = useState<End | null>(null);

  // The next map click fills the chosen end, otherwise the first empty one.
  const target: End | null =
    armed ?? (isEmpty(points.start) ? "start" : isEmpty(points.finish) ? "finish" : null);

  const set = (end: End, point: Waypoint) => {
    setPoints((current) => ({ ...current, [end]: point }));
    onChange();
  };

  /** Place a pin immediately, then swap its coordinates for a town name. */
  async function place(end: End, position: LatLon) {
    const pending = { label: formatPosition(position), position };
    set(end, pending);
    setArmed(null);
    // Only apply the answer if the user has not changed this field meanwhile.
    const replace = (point: Waypoint) =>
      setPoints((current) => (current[end] === pending ? { ...current, [end]: point } : current));
    try {
      replace({ label: await nearestPlace(position, apiKey), position });
    } catch (error) {
      // A point outside the USA is removed; other failures keep the coordinates.
      if (error instanceof ApiError && error.status === 422) replace(EMPTY);
      onError(error);
    }
  }

  return {
    points,
    target,
    armed,
    arm: (end: End) => setArmed((current) => (current === end ? null : end)),
    type: (end: End, label: string) => set(end, { label, position: null }),
    place,
  };
}
