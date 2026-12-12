import {
  Button,
  IconButton,
  InputAdornment,
  MenuItem,
  Paper,
  Stack,
  SvgIcon,
  TextField,
  Tooltip,
} from "@mui/material";
import { useState, type FormEvent } from "react";

import type { TripInput } from "../api";
import type { End, Waypoint } from "../waypoint";

export type TripOptions = Omit<TripInput, "start" | "finish">;

interface Props {
  points: Record<End, Waypoint>;
  armed: End | null;
  loading: boolean;
  needsKey: boolean;
  apiKey: string;
  onApiKey: (key: string) => void;
  onType: (end: End, label: string) => void;
  onPickOnMap: (end: End) => void;
  onLocate: () => void;
  onSubmit: (options: TripOptions) => void;
}

const PIN =
  "M12 2a7 7 0 0 0-7 7c0 5 7 13 7 13s7-8 7-13a7 7 0 0 0-7-7zm0 9.5a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5z";
const CROSSHAIR =
  "M11 2v2.1A8 8 0 0 0 4.1 11H2v2h2.1a8 8 0 0 0 6.9 6.9V22h2v-2.1a8 8 0 0 0 6.9-6.9H22v-2h-2.1A8 8 0 0 0 13 4.1V2zm1 16a6 6 0 1 1 0-12 6 6 0 0 1 0 12zm0-8.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z";

function Action(props: { label: string; path: string; active?: boolean; onClick: () => void }) {
  return (
    <Tooltip title={props.label}>
      <IconButton
        size="small"
        aria-label={props.label}
        aria-pressed={props.active}
        color={props.active ? "secondary" : "default"}
        onClick={props.onClick}
      >
        <SvgIcon fontSize="small">
          <path d={props.path} />
        </SvgIcon>
      </IconButton>
    </Tooltip>
  );
}

const FUEL_LEVELS = [
  { value: 0, label: "Empty (price the whole trip)" },
  { value: 50, label: "Half tank" },
  { value: 100, label: "Full tank" },
];
const STOP_STYLES = [
  { value: 0, label: "Lowest fuel bill" },
  { value: 5, label: "Balanced" },
  { value: 25, label: "Fewest stops" },
];
const RESERVES = [
  { value: 0, label: "None" },
  { value: 50, label: "50 miles" },
  { value: 100, label: "100 miles" },
];

export default function PlanForm(props: Props) {
  const { points, armed, loading, needsKey, apiKey } = props;
  const [trip, setTrip] = useState<TripOptions>({
    start_fuel_percent: 0,
    stop_penalty_usd: 5,
    reserve_miles: 0,
  });
  const ready = Boolean(points.start.label.trim() && points.finish.label.trim()) && !loading;

  const update = (patch: Partial<TripOptions>) => setTrip((current) => ({ ...current, ...patch }));

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (ready) props.onSubmit(trip);
  }

  const place = (end: End, label: string, hint: string) => (
    <TextField
      id={end}
      label={label}
      size="small"
      placeholder={hint}
      value={points[end].label}
      onChange={(e) => props.onType(end, e.target.value)}
      slotProps={{
        input: {
          endAdornment: (
            <InputAdornment position="end">
              {end === "start" && (
                <Action label="Use my location" path={CROSSHAIR} onClick={props.onLocate} />
              )}
              <Action
                label={`Pick ${end} on map`}
                path={PIN}
                active={armed === end}
                onClick={() => props.onPickOnMap(end)}
              />
            </InputAdornment>
          ),
        },
      }}
    />
  );

  const select = (
    label: string,
    key: "start_fuel_percent" | "stop_penalty_usd" | "reserve_miles",
    options: { value: number; label: string }[],
  ) => (
    <TextField
      select
      fullWidth
      size="small"
      label={label}
      value={trip[key]}
      onChange={(e) => update({ [key]: Number(e.target.value) })}
    >
      {options.map((option) => (
        <MenuItem key={option.value} value={option.value}>
          {option.label}
        </MenuItem>
      ))}
    </TextField>
  );

  return (
    <Paper component="form" variant="outlined" sx={{ p: 2 }} onSubmit={handleSubmit}>
      <Stack spacing={2}>
        {place("start", "Start", "New York, NY")}
        {place("finish", "Finish", "Los Angeles, CA")}
        {select("Fuel at departure", "start_fuel_percent", FUEL_LEVELS)}
        <Stack direction="row" spacing={2}>
          {select("Optimise for", "stop_penalty_usd", STOP_STYLES)}
          {select("Safety reserve", "reserve_miles", RESERVES)}
        </Stack>
        {needsKey && (
          <TextField
            id="api-key"
            label="API key"
            type="password"
            size="small"
            value={apiKey}
            onChange={(e) => props.onApiKey(e.target.value)}
          />
        )}
        <Button type="submit" variant="contained" size="large" disabled={!ready}>
          Plan route
        </Button>
      </Stack>
    </Paper>
  );
}
