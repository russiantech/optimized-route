import { divIcon, latLngBounds, type LatLngTuple } from "leaflet";
import { useEffect, useMemo } from "react";
import {
  MapContainer,
  Marker,
  Polyline,
  Popup,
  TileLayer,
  useMap,
  useMapEvents,
} from "react-leaflet";

import type { FuelPlan, FuelStop } from "../api";
import { money } from "../format";
import type { End, LatLon, Waypoint } from "../waypoint";

const USA: LatLngTuple = [39.5, -98.35];

const badge = (text: string | number, background: string, anchor: LatLon = [15, 15]) =>
  divIcon({
    className: "",
    iconSize: [30, 30],
    iconAnchor: anchor,
    html: `<div style="width:30px;height:30px;line-height:26px;border-radius:50%;text-align:center;
      font-weight:700;color:#fff;border:2px solid #fff;box-shadow:0 1px 6px #0006;
      background:${background}">${text}</div>`,
  });

const END_ICONS: Record<End, ReturnType<typeof badge>> = {
  start: badge("A", "#111"),
  finish: badge("B", "#111"),
};

/** Turns map clicks into trip ends while one is still wanted. */
function Picker({ active, onPick }: { active: boolean; onPick: (position: LatLon) => void }) {
  const map = useMapEvents({
    click: (event) => {
      const { lat, lng } = event.latlng.wrap();
      if (active) onPick([lat, lng]);
    },
  });
  useEffect(() => {
    map.getContainer().style.cursor = active ? "crosshair" : "";
  }, [map, active]);
  return null;
}

/** Keeps the viewport on the route, or on the stop picked from the list. */
function Viewport({ line, focus }: { line: LatLngTuple[]; focus?: FuelStop }) {
  const map = useMap();
  useEffect(() => {
    if (line.length) map.fitBounds(latLngBounds(line), { padding: [40, 40] });
  }, [map, line]);
  useEffect(() => {
    if (focus) map.flyTo([focus.station.latitude, focus.station.longitude], 10);
  }, [map, focus]);
  return null;
}

interface Props {
  plan: FuelPlan | null;
  selected: number | null;
  points: Record<End, Waypoint>;
  target: End | null;
  onPick: (position: LatLon) => void;
  onMove: (end: End, position: LatLon) => void;
}

export default function RouteMap({ plan, selected, points, target, onPick, onMove }: Props) {
  const line = useMemo<LatLngTuple[]>(
    () => plan?.route.geometry.coordinates.map(([lon, lat]) => [lat, lon]) ?? [],
    [plan],
  );

  return (
    <MapContainer center={USA} zoom={4} style={{ height: "100%", width: "100%" }}>
      <TileLayer
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        attribution="&copy; OpenStreetMap contributors, routing by OSRM"
      />
      <Viewport line={line} focus={plan?.fuel_stops.find((s) => s.sequence === selected)} />
      {line.length > 0 && <Polyline positions={line} pathOptions={{ color: "#0b5d4b", weight: 5 }} />}
      <Picker active={target !== null} onPick={onPick} />
      {(["start", "finish"] as const).map((end) => {
        // A picked pin, or where the server placed typed text.
        const found = end === "start" ? plan?.origin : plan?.destination;
        const position =
          points[end].position ?? (found ? ([found.latitude, found.longitude] as LatLon) : null);
        return (
          position && (
            <Marker
              key={end}
              position={position}
              icon={END_ICONS[end]}
              title={`Drag to move the ${end}`}
              draggable
              eventHandlers={{
                dragend: (event) => {
                  const { lat, lng } = event.target.getLatLng().wrap();
                  onMove(end, [lat, lng]);
                },
              }}
            />
          )
        );
      })}
      {plan?.fuel_stops.map((stop) => (
        <Marker
          key={stop.sequence}
          position={[stop.station.latitude, stop.station.longitude]}
          icon={badge(
            stop.sequence,
            stop.sequence === selected ? "#0b5d4b" : "#d9480f",
            // The departure fill sits beside the start pin instead of covering it.
            stop.is_departure_fill ? [-6, 32] : undefined,
          )}
        >
          <Popup>
            <strong>{stop.station.name}</strong>
            <br />
            {stop.station.address}, {stop.station.city}, {stop.station.state}
            <br />
            {money(stop.cost)} ({stop.gallons.toFixed(1)} gal)
          </Popup>
        </Marker>
      ))}
    </MapContainer>
  );
}
