import React from 'react';
import { Card, CardContent, Typography, Grid, LinearProgress, Box } from '@mui/material';

/**
 * ParkingStats Component
 * 
 * Props:
 * - zones: Array of objects representing parking zones
 *   - id: unique identifier
 *   - name: zone name
 *   - capacity: total parking spaces
 *   - occupied: number of occupied spaces
 */
const ParkingStats = ({ zones }) => {
  const totalCapacity = zones.reduce((sum, zone) => sum + (zone.capacity || 0), 0);
  const totalOccupied = zones.reduce((sum, zone) => sum + (zone.occupied || 0), 0);
  const overallOccupancy = totalCapacity > 0 ? (totalOccupied / totalCapacity) * 100 : 0;

  return (
    <Card sx={{ borderRadius: 3, boxShadow: 3 }}>
      <CardContent>
        <Typography variant="h6" gutterBottom>
          Parking Statistics
        </Typography>
        
        {/* Overall Occupancy */}
        <Box mb={3}>
          <Typography variant="body1" gutterBottom>
            Overall Occupancy: {overallOccupancy.toFixed(1)}%
          </Typography>
          <LinearProgress 
            variant="determinate" 
            value={overallOccupancy} 
            color={overallOccupancy > 80 ? "error" : overallOccupancy > 50 ? "warning" : "success"} 
            sx={{ height: 10, borderRadius: 5 }}
          />
        </Box>

        {/* Individual Zones */}
        <Grid container spacing={3}>
          {zones.map((zone) => {
            const occupancy = zone.capacity > 0 ? (zone.occupied / zone.capacity) * 100 : 0;
            return (
              <Grid item xs={12} sm={6} md={4} key={zone.id}>
                <Typography variant="body2" gutterBottom>
                  {zone.name}: {zone.occupied}/{zone.capacity}
                </Typography>
                <LinearProgress 
                  variant="determinate" 
                  value={occupancy} 
                  color={occupancy > 80 ? "error" : occupancy > 50 ? "warning" : "success"} 
                  sx={{ height: 8, borderRadius: 4 }}
                />
                <Box display="flex" justifyContent="space-between" mt={0.5}>
                  <Typography variant="caption" color="textSecondary">
                    {occupancy.toFixed(1)}%
                  </Typography>
                  <Typography variant="caption" color="textSecondary">
                    {zone.capacity - zone.occupied} spaces free
                  </Typography>
                </Box>
              </Grid>
            );
          })}
        </Grid>
      </CardContent>
    </Card>
  );
};

export default ParkingStats;
