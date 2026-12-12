import { Avatar, Box, List, ListItemButton, Paper, Typography } from "@mui/material";

import type { FuelStop } from "../api";
import { miles, money } from "../format";

interface Props {
  stops: FuelStop[];
  selected: number | null;
  onSelect: (sequence: number) => void;
}

export default function StopList({ stops, selected, onSelect }: Props) {
  if (!stops.length) {
    return <Typography color="text.secondary">No refuelling needed for this trip.</Typography>;
  }
  return (
    <Paper variant="outlined">
      <List disablePadding aria-label="Fuel stops">
        {stops.map((stop) => (
          <ListItemButton
            key={stop.sequence}
            divider={stop.sequence !== stops.length}
            selected={selected === stop.sequence}
            onClick={() => onSelect(stop.sequence)}
            sx={{ gap: 1.5, alignItems: "flex-start" }}
          >
            <Avatar sx={{ width: 28, height: 28, fontSize: 14, bgcolor: "secondary.main" }}>
              {stop.sequence}
            </Avatar>
            <Box sx={{ flex: 1, minWidth: 0 }}>
              <Typography sx={{ fontWeight: 600 }}>{stop.station.name}</Typography>
              <Typography variant="body2" color="text.secondary">
                {stop.station.city}, {stop.station.state} ·{" "}
                {stop.is_departure_fill ? "departure fill" : `at ${miles(stop.route_mile)}`}
              </Typography>
              <Typography variant="body2">
                {stop.gallons.toFixed(1)} gal at ${stop.price_per_gallon.toFixed(3)}
                {stop.price_is_estimate && " (estimated price)"}
              </Typography>
            </Box>
            <Typography sx={{ fontWeight: 700 }}>{money(stop.cost)}</Typography>
          </ListItemButton>
        ))}
      </List>
    </Paper>
  );
}
