import React, { useState, useEffect } from 'react';
import { BarChart, PieChart } from '../components/charts/ChartComponents';
import { systemService } from '../services/system';
import { alertService } from '../services/alerts';
import { detectionService } from '../services/detection';
import { parkingService } from '../services/parking';
import { 
  Box, Grid, Card, CardContent, Typography, CircularProgress, Skeleton 
} from '@mui/material';
import { 
  Speed as SpeedIcon, Memory as MemoryIcon, Storage as StorageIcon,
  Warning as WarningIcon, Insights as InsightsIcon,
  LocalParking as ParkingIcon, BarChart as BarChartIcon
} from '@mui/icons-material';

const Dashboard = () => {
  const [systemMetrics, setSystemMetrics] = useState(null);
  const [alertStats, setAlertStats] = useState(null);
  const [detectionStats, setDetectionStats] = useState(null);
  const [parkingStats, setParkingStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 30000); // Rafraîchir toutes les 30s
    return () => clearInterval(interval);
  }, []);

  const fetchData = async () => {
    try {
      setLoading(true);
      const [metrics, alerts, detections, parking] = await Promise.all([
        systemService.getSystemMetrics(),
        alertService.getAlertStatistics(),
        detectionService.getDetectionStatistics(),
        parkingService.getParkingStatistics()
      ]);
      setSystemMetrics(metrics);
      setAlertStats(alerts);
      setDetectionStats(detections);
      setParkingStats(parking);
    } catch (error) {
      console.error('Erreur lors de la récupération des données du dashboard :', error);
    } finally {
      setLoading(false);
    }
  };

  // Préparer les données pour les graphiques avec une validation plus stricte
  const alertChartData = alertStats && alertStats.alerts_by_type && 
                         typeof alertStats.alerts_by_type === 'object' && 
                         Object.keys(alertStats.alerts_by_type).length > 0 ? {
    labels: Object.keys(alertStats.alerts_by_type),
    datasets: [{
      label: 'Alertes par type',
      data: Object.values(alertStats.alerts_by_type).map(value => {
        // Ensure the value is a number
        return typeof value === 'number' ? value : 0;
      }),
      backgroundColor: [
        'rgba(255, 99, 132, 0.6)',
        'rgba(54, 162, 235, 0.6)',
        'rgba(255, 205, 86, 0.6)',
        'rgba(75, 192, 192, 0.6)',
      ],
    }],
  } : null;

  const detectionChartData = detectionStats && detectionStats.detections_by_type && 
                             typeof detectionStats.detections_by_type === 'object' && 
                             Object.keys(detectionStats.detections_by_type).length > 0 ? {
    labels: Object.keys(detectionStats.detections_by_type),
    datasets: [{
      label: 'Détections par type',
      data: Object.values(detectionStats.detections_by_type).map(value => {
        // Ensure the value is a number
        return typeof value === 'number' ? value : 0;
      }),
      backgroundColor: [
        'rgba(153, 102, 255, 0.6)',
        'rgba(255, 159, 64, 0.6)',
        'rgba(199, 199, 199, 0.6)',
      ],
    }],
  } : null;

  // Fix the parking chart data to handle undefined zones
  const parkingChartData = parkingStats && Array.isArray(parkingStats.zones) && parkingStats.zones.length > 0 ? {
    labels: parkingStats.zones.map(z => z.zone_name || 'Zone'),
    datasets: [{
      label: 'Taux d’occupation (%)',
      data: parkingStats.zones.map(z => {
        // Ensure the value is a number
        const rate = z.occupancy_rate || 0;
        return typeof rate === 'number' ? Math.round(rate * 100) : 0;
      }),
      backgroundColor: 'rgba(75, 192, 192, 0.6)',
      borderColor: 'rgba(75, 192, 192, 1)',
      borderWidth: 1,
    }],
  } : null;

  // Carte métrique réutilisable
  const MetricCard = ({ title, value, icon, color, trend }) => (
    <Card 
      sx={{ 
        height: '100%',
        boxShadow: 4,
        position: 'relative',
        overflow: 'hidden',
        borderRadius: 2,
        transition: '0.3s all',
        '&:hover': { transform: 'translateY(-6px)', boxShadow: 8 },
        '&:before': {
          content: '""',
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          height: 4,
          backgroundColor: color || 'primary.main',
        }
      }}
    >
      <CardContent>
        <Box display="flex" alignItems="center" mb={2}>
          <Box 
            sx={{
              p: 1, borderRadius: '50%', backgroundColor: `${color || 'primary.main'}.100`,
              display: 'flex', alignItems: 'center', justifyContent: 'center', mr: 1
            }}
          >
            {icon}
          </Box>
          <Typography variant="h6" color="textSecondary" sx={{ fontWeight: 600 }}>
            {title}
          </Typography>
        </Box>
        <Typography 
          variant="h3" 
          fontWeight="bold" 
          color={color || 'primary.main'} 
          textAlign="right"
        >
          {value}
        </Typography>
        {trend !== undefined && (
          <Box display="flex" justifyContent="flex-end" mt={1}>
            <Typography 
              variant="caption" 
              color={trend > 0 ? 'success.main' : trend < 0 ? 'error.main' : 'text.secondary'}
            >
              {trend > 0 ? '↑' : trend < 0 ? '↓' : '→'} {Math.abs(trend)}%
            </Typography>
          </Box>
        )}
      </CardContent>
    </Card>
  );

  if (loading && !systemMetrics) {
    return (
      <Box sx={{ p: 3 }}>
        <Typography variant="h4" gutterBottom>Tableau de bord</Typography>
        <Grid container spacing={3}>
          {[1,2,3].map(i => (
            <Grid item xs={12} sm={6} md={4} key={i}>
              <Skeleton variant="rectangular" height={120} />
            </Grid>
          ))}
        </Grid>
        <Box display="flex" justifyContent="center" mt={4}>
          <CircularProgress />
        </Box>
      </Box>
    );
  }

  return (
    <Box sx={{ p: 3 }}>
      <Typography variant="h4" gutterBottom>Tableau de bord</Typography>

      {/* Métriques système */}
      {systemMetrics && (
        <Box mb={4}>
          <Typography variant="h5" gutterBottom sx={{ display: 'flex', alignItems: 'center' }}>
            <SpeedIcon sx={{ mr: 1 }} /> Métriques Système
          </Typography>
          <Grid container spacing={3}>
            <Grid item xs={12} sm={6} md={4}>
              <MetricCard 
                title="CPU" 
                value={`${systemMetrics.cpu?.percent?.toFixed(1)}%`} 
                icon={<SpeedIcon />} 
                color={systemMetrics.cpu?.percent > 80 ? 'error.main' : 'primary.main'}
                trend={2.5}
              />
            </Grid>
            <Grid item xs={12} sm={6} md={4}>
              <MetricCard 
                title="Mémoire" 
                value={`${systemMetrics.memory?.percent?.toFixed(1)}%`} 
                icon={<MemoryIcon />} 
                color={systemMetrics.memory?.percent > 80 ? 'error.main' : 'primary.main'}
                trend={-1.2}
              />
            </Grid>
            <Grid item xs={12} sm={6} md={4}>
              <MetricCard 
                title="Disque" 
                value={`${systemMetrics.disk?.percent?.toFixed(1)}%`} 
                icon={<StorageIcon />} 
                color={systemMetrics.disk?.percent > 90 ? 'error.main' : 'primary.main'}
                trend={0}
              />
            </Grid>
          </Grid>
        </Box>
      )}

      {/* Graphiques */}
      <Box mb={4}>
        <Typography variant="h5" gutterBottom sx={{ display: 'flex', alignItems: 'center' }}>
          <InsightsIcon sx={{ mr: 1 }} /> Analytique
        </Typography>
        <Grid container spacing={3}>
          {alertChartData && (
            <Grid item xs={12} md={6}>
              <Card sx={{ boxShadow: 3 }}>
                <CardContent>
                  <PieChart data={alertChartData} title="Alertes par type" />
                </CardContent>
              </Card>
            </Grid>
          )}
          {detectionChartData && (
            <Grid item xs={12} md={6}>
              <Card sx={{ boxShadow: 3 }}>
                <CardContent>
                  <BarChart data={detectionChartData} title="Détections par type" />
                </CardContent>
              </Card>
            </Grid>
          )}
          {parkingChartData && (
            <Grid item xs={12}>
              <Card sx={{ boxShadow: 3 }}>
                <CardContent>
                  <BarChart data={parkingChartData} title="Occupation des parkings par zone" />
                </CardContent>
              </Card>
            </Grid>
          )}
        </Grid>
      </Box>

      {/* Résumé statistique */}
      <Box>
        <Typography variant="h5" gutterBottom sx={{ display: 'flex', alignItems: 'center' }}>
          <BarChartIcon sx={{ mr: 1 }} /> Résumé
        </Typography>
        <Grid container spacing={3}>
          <Grid item xs={12} sm={6} md={3}>
            <MetricCard title="Total alertes" value={alertStats?.total_alerts || 0} icon={<WarningIcon />} trend={5.7} />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <MetricCard 
              title="Alertes actives" 
              value={alertStats?.active_alerts || 0} 
              icon={<WarningIcon color="error" />} 
              color="error.main"
              trend={-3.2} 
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <MetricCard title="Total détections" value={detectionStats?.total_detections || 0} icon={<InsightsIcon />} trend={12.4} />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <MetricCard title="Zones de parking" value={parkingStats?.total_zones || 0} icon={<ParkingIcon />} trend={0} />
          </Grid>
        </Grid>
      </Box>
    </Box>
  );
};

export default Dashboard;