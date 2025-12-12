import React from "react";
import {
  Card,
  CardContent,
  Typography,
  Grid,
  Chip,
  Box,
} from "@mui/material";
import { WarningAmber, Error, Info, Check } from "@mui/icons-material";

const AlertSummary = ({ stats }) => {
  const alertStats = stats || {
    critical: 0,
    high: 0,
    medium: 0,
    low: 0,
    resolved: 0,
    total: 0,
  };

  return (
    <Card sx={{ borderRadius: 3, boxShadow: 3 }}>
      <CardContent>
        <Typography variant="h6" fontWeight="600" gutterBottom>
          Résumé des alertes
        </Typography>

        <Grid container spacing={2} mt={1}>
          <Grid item xs={6} sm={4}>
            <Chip
              icon={<Error />}
              label={`${alertStats.critical} Critiques`}
              color="error"
              variant="outlined"
              sx={{ width: "100%", fontWeight: 600 }}
            />
          </Grid>

          <Grid item xs={6} sm={4}>
            <Chip
              icon={<WarningAmber />}
              label={`${alertStats.high} Élevées`}
              color="warning"
              variant="outlined"
              sx={{ width: "100%", fontWeight: 600 }}
            />
          </Grid>

          <Grid item xs={6} sm={4}>
            <Chip
              icon={<Info />}
              label={`${alertStats.medium} Moyennes`}
              color="info"
              variant="outlined"
              sx={{ width: "100%", fontWeight: 600 }}
            />
          </Grid>

          <Grid item xs={6} sm={4}>
            <Chip
              icon={<Check />}
              label={`${alertStats.resolved} Résolues`}
              color="success"
              variant="outlined"
              sx={{ width: "100%", fontWeight: 600 }}
            />
          </Grid>

          <Grid item xs={12} sm={8}>
            <Box textAlign="center" mt={1}>
              <Typography variant="h4" fontWeight="700" color="text.secondary">
                {alertStats.total} Alertes au total
              </Typography>
            </Box>
          </Grid>
        </Grid>
      </CardContent>
    </Card>
  );
};

export default AlertSummary;
