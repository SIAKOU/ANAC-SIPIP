import React from "react";
import {
  List,
  ListItem,
  ListItemText,
  ListItemIcon,
  Chip,
  Typography,
  Box,
  Divider,
} from "@mui/material";
import { Warning, Error, Info } from "@mui/icons-material";

const AlertList = ({ alerts, onAlertClick }) => {
  const getSeverityIcon = (severity) => {
    switch (severity) {
      case "CRITICAL":
        return <Error color="error" />;
      case "HIGH":
        return <Warning color="warning" />;
      case "MEDIUM":
        return <Info color="info" />;
      default:
        return <Info color="info" />;
    }
  };

  const getSeverityColor = (severity) => {
    switch (severity) {
      case "CRITICAL":
        return "error";
      case "HIGH":
        return "warning";
      case "MEDIUM":
        return "info";
      default:
        return "default";
    }
  };

  // Si la liste est vide
  if (!alerts || alerts.length === 0) {
    return (
      <Typography
        variant="body1"
        sx={{ textAlign: "center", py: 2, color: "text.secondary" }}
      >
        Aucun événement détecté pour le moment.
      </Typography>
    );
  }

  return (
    <List>
      {alerts.map((alert, index) => (
        <React.Fragment key={alert.id}>
          <ListItem
            button
            onClick={() => onAlertClick && onAlertClick(alert)}
            sx={{
              borderRadius: 2,
              mb: 1,
              "&:hover": {
                backgroundColor: "rgba(0,0,0,0.04)",
              },
            }}
          >
            <ListItemIcon>{getSeverityIcon(alert.severity)}</ListItemIcon>

            <ListItemText
              primary={
                <Typography variant="subtitle1" fontWeight="600">
                  {alert.title}
                </Typography>
              }
              secondary={
                <Box display="flex" alignItems="center" flexWrap="wrap">
                  <Typography variant="body2" color="text.secondary" sx={{ mr: 1 }}>
                    {alert.description}
                  </Typography>

                  <Chip
                    label={
                      alert.severity === "CRITICAL"
                        ? "Critique"
                        : alert.severity === "HIGH"
                        ? "Élevée"
                        : alert.severity === "MEDIUM"
                        ? "Moyenne"
                        : "Faible"
                    }
                    size="small"
                    color={getSeverityColor(alert.severity)}
                    sx={{ mr: 1 }}
                  />
                </Box>
              }
            />

            <Chip
              label={alert.is_resolved ? "Résolue" : "Active"}
              size="small"
              color={alert.is_resolved ? "success" : "error"}
              sx={{ fontWeight: "bold" }}
            />
          </ListItem>

          {index < alerts.length - 1 && <Divider />}
        </React.Fragment>
      ))}
    </List>
  );
};

export default AlertList;
