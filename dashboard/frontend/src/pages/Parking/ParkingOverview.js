import React, { useState, useEffect } from 'react';
import { Grid, Typography, Box } from '@mui/material';
import PageLayout from '../../components/layout/PageLayout';
import ParkingMap from '../../components/parking/ParkingMap';
import ParkingStats from '../../components/parking/ParkingStats';
import LoadingSpinner from '../../components/common/LoadingSpinner';
import { parkingService } from '../../services/parking';

const ParkingOverview = () => {
  const [zones, setZones] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchParkingData();
    const interval = setInterval(fetchParkingData, 30000); // Actualisation toutes les 30s
    return () => clearInterval(interval);
  }, []);

  const fetchParkingData = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await parkingService.getParkingZones();
      setZones(data);
    } catch (err) {
      console.error('Erreur lors de la récupération des données de parking :', err);
      setError('Impossible de charger les données de parking');
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return <LoadingSpinner message="Chargement des données de parking..." />;
  }

  return (
    <PageLayout
      title="Gestion du Parking"
      subtitle="Surveillez et gérez les zones de stationnement"
    >
      {error && (
        <Box mb={2}>
          <Typography color="error">{error}</Typography>
        </Box>
      )}

      <Grid container spacing={3}>
        {/* Carte des parkings */}
        <Grid item xs={12}>
          <Typography variant="h6" gutterBottom>
            Carte des zones de stationnement
          </Typography>
          <ParkingMap zones={zones} />
        </Grid>

        {/* Statistiques */}
        <Grid item xs={12}>
          <Typography variant="h6" gutterBottom>
            Statistiques des parkings
          </Typography>
          <ParkingStats zones={zones} />
        </Grid>
      </Grid>
    </PageLayout>
  );
};

export default ParkingOverview;
