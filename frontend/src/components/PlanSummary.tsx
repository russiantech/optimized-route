import { Box, Link, Paper, Typography } from "@mui/material";

import type { FuelPlan } from "../api";
import { duration, miles, money } from "../format";

export default function PlanSummary({ plan }: { plan: FuelPlan }) {
  const { summary, route } = plan;
  const figures = [
    ["Distance", miles(route.distance_miles)],
    ["Drive time", duration(route.duration_hours)],
    ["Gallons bought", summary.total_gallons_purchased.toFixed(1)],
    ["Stops on the way", String(summary.number_of_stops)],
  ];

  return (
    <Paper variant="outlined" sx={{ p: 2 }}>
      <Typography variant="overline" color="text.secondary">
        Total fuel cost
      </Typography>
      <Typography variant="h3" color="primary" sx={{ fontWeight: 700 }}>
        {money(summary.total_fuel_cost)}
      </Typography>
      {summary.estimated_savings_vs_average > 0 && (
        <Typography variant="body2" color="text.secondary">
          {money(summary.estimated_savings_vs_average)} below the average price along this route
        </Typography>
      )}
      <Box component="dl" sx={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 1.5, mb: 1 }}>
        {figures.map(([label, value]) => (
          <Box key={label}>
            <Typography component="dt" variant="caption" color="text.secondary">
              {label}
            </Typography>
            <Typography component="dd" sx={{ m: 0, fontWeight: 600 }}>
              {value}
            </Typography>
          </Box>
        ))}
      </Box>
      <Link href={plan.map_url} target="_blank" rel="noreferrer" variant="body2">
        Open shareable map
      </Link>
    </Paper>
  );
}
