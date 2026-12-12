import {
  Alert,
  Box,
  Chip,
  CssBaseline,
  LinearProgress,
  Link,
  Stack,
  ThemeProvider,
  Typography,
} from "@mui/material";
import { useRef, useState } from "react";

import { ApiError, apiBase, createFuelPlan, type FuelPlan } from "./api";
import PlanForm, { type TripOptions } from "./components/PlanForm";
import PlanSummary from "./components/PlanSummary";
import RouteMap from "./components/RouteMap";
import StopList from "./components/StopList";
import { theme } from "./theme";
import { useWaypoints } from "./useWaypoints";
import { toQuery, type End } from "./waypoint";

export default function App() {
  const [plan, setPlan] = useState<FuelPlan | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [needsKey, setNeedsKey] = useState(false);
  const [selected, setSelected] = useState<number | null>(null);

  const [apiKey, setApiKey] = useState("");
  const mapRef = useRef<HTMLDivElement>(null);

  function showError(caught: unknown) {
    setError(caught instanceof Error ? caught.message : "Something went wrong.");
    if (caught instanceof ApiError && caught.status === 401) setNeedsKey(true);
  }

  const waypoints = useWaypoints({
    apiKey,
    onChange: () => {
      setPlan(null);
      setSelected(null);
      setError("");
    },
    onError: showError,
  });

  function pickOnMap(end: End) {
    waypoints.arm(end);
    // On a phone the map sits below the form, so bring it into view.
    mapRef.current?.scrollIntoView?.({ behavior: "smooth", block: "nearest" });
  }

  function locate() {
    if (!navigator.geolocation) return showError(new Error("This browser cannot share a location."));
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => waypoints.place("start", [coords.latitude, coords.longitude]),
      () => showError(new Error("Your location is unavailable. Allow access or pick it on the map.")),
      { timeout: 10_000 },
    );
  }

  async function handleSubmit(options: TripOptions) {
    const { start, finish } = waypoints.points;
    setLoading(true);
    setError("");
    setSelected(null);
    try {
      const trip = { ...options, start: toQuery(start), finish: toQuery(finish) };
      setPlan(await createFuelPlan(trip, apiKey));
    } catch (caught) {
      setPlan(null);
      showError(caught);
    } finally {
      setLoading(false);
    }
  }

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: { xs: "1fr", md: "420px 1fr" },
          gridTemplateRows: { xs: "auto 60vh", md: "100vh" },
        }}
      >
        <Box component="aside" sx={{ overflowY: "auto", p: 3 }}>
          <Stack spacing={2.5}>
            <Box>
              <Typography variant="h5" component="h1" sx={{ fontWeight: 700 }}>
                Fuel Route Planner
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Cheapest places to refuel on a US road trip. 500-mile range, 10 MPG.
              </Typography>
            </Box>
            <PlanForm
              points={waypoints.points}
              armed={waypoints.armed}
              loading={loading}
              needsKey={needsKey}
              apiKey={apiKey}
              onApiKey={setApiKey}
              onType={waypoints.type}
              onPickOnMap={pickOnMap}
              onLocate={locate}
              onSubmit={handleSubmit}
            />
            {loading && <LinearProgress aria-label="Planning route" />}
            {error && <Alert severity="error">{error}</Alert>}
            {plan && (
              <>
                <PlanSummary plan={plan} />
                <StopList stops={plan.fuel_stops} selected={selected} onSelect={setSelected} />
              </>
            )}
            <Typography variant="caption" color="text.secondary">
              Developers:{" "}
              <Link href={`${apiBase()}/api/docs/`} target="_blank" rel="noreferrer">
                try the API in Swagger
              </Link>
            </Typography>
          </Stack>
        </Box>
        <Box
          component="main"
          ref={mapRef}
          aria-label="Route map"
          sx={{ minHeight: 0, position: "relative" }}
        >
          <RouteMap
            plan={plan}
            selected={selected}
            points={waypoints.points}
            target={waypoints.target}
            onPick={(position) => waypoints.target && waypoints.place(waypoints.target, position)}
            onMove={waypoints.place}
          />
          {waypoints.target && (
            <Chip
              color="primary"
              label={`Click the map to set your ${waypoints.target}`}
              sx={{ position: "absolute", top: 12, left: "50%", transform: "translateX(-50%)", zIndex: 1000 }}
            />
          )}
        </Box>
      </Box>
    </ThemeProvider>
  );
}
