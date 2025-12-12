import React from 'react';
import { Card, CardContent, Typography, Box, Tooltip } from '@mui/material';

/**
 * ParkingMap Component
 * 
 * Props:
 * - zones: Array of objects representing parking zones
 *   - id: unique identifier
 *   - name: zone name
 *   - occupancy: number between 0 and 1 representing occupancy rate
 *   - top: CSS percentage for vertical position
 *   - left: CSS percentage for horizontal position
 */
const ParkingMap = ({ zones }) => {
  return (
    <Card sx={{ borderRadius: 3, boxShadow: 3 }}>
      <CardContent>
        <Typography variant="h6" gutterBottom>
          Parking Map
        </Typography>

        <Box
          position="relative"
          height={400}
          border={1}
          borderColor="grey.300"
          borderRadius={2}
          overflow="hidden"
        >
          {/* Background placeholder */}
          <Box
            display="flex"
            alignItems="center"
            justifyContent="center"
            height="100%"
            bgcolor="grey.100"
          >
            <Typography variant="body1" color="textSecondary">
              Interactive Parking Map Visualization
            </Typography>
          </Box>

          {/* Render parking zones */}
          {zones && zones.map((zone) => {
            const getColor = () => {
              if (zone.occupancy > 0.8) return "error.main";      // red
              if (zone.occupancy > 0.5) return "warning.main";    // yellow
              return "success.main";                               // green
            };

            const getIcon = () => {
              if (zone.occupancy > 0.8) return "🔴";
              if (zone.occupancy > 0.5) return "🟡";
              return "🟢";
            };

            return (
              <Tooltip key={zone.id} title={`${zone.name} - ${(zone.occupancy*100).toFixed(0)}% full`}>
                <Box
                  position="absolute"
                  top={zone.top || "10%"}
                  left={zone.left || "10%"}
                  width={50}
                  height={50}
                  display="flex"
                  alignItems="center"
                  justifyContent="center"
                  borderRadius="50%"
                  bgcolor={getColor()}
                  color="white"
                  fontWeight="bold"
                  boxShadow={3}
                  sx={{ cursor: 'pointer', transition: 'transform 0.2s', '&:hover': { transform: 'scale(1.2)' } }}
                >
                  {getIcon()}
                </Box>
              </Tooltip>
            );
          })}
        </Box>
      </CardContent>
    </Card>
  );
};

export default ParkingMap;
