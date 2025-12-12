import React, { useState, useEffect } from 'react';
import { 
  Grid, Card, CardContent, Typography, Box, LinearProgress, Chip,
  List, ListItem, ListItemText, Divider, Avatar, 
  CircularProgress, Button
} from '@mui/material';
import { 
  Memory as MemoryIcon, Storage as StorageIcon, 
  Speed as SpeedIcon,
  CheckCircle as CheckCircleIcon,
  Error as ErrorIcon, Info as InfoIcon,
  Refresh as RefreshIcon
} from '@mui/icons-material';
import PageLayout from '../../components/layout/PageLayout';
import BarChart from '../../components/charts/BarChart';
import { systemService } from '../../services/system';

const SystemOverview = () => {
  const [loading, setLoading] = useState(true);
  const [metrics, setMetrics] = useState(null);
  const [health, setHealth] = useState(null);
  const [logs, setLogs] = useState([]);

  useEffect(() => {
    fetchSystemData();
    const interval = setInterval(fetchSystemData, 30000); // Refresh every 30 seconds
    return () => clearInterval(interval);
  }, []);

  const fetchSystemData = async () => {
    try {
      setLoading(true);
      
      // Fetch all system data in parallel
      const [metricsData, healthData, logsData] = await Promise.all([
        systemService.getSystemMetrics(),
        systemService.getSystemHealth(),
        systemService.getSystemLogs(20) // Last 20 logs
      ]);
      
      setMetrics(metricsData);
      setHealth(healthData);
      setLogs(logsData.logs || []);
    } catch (error) {
      console.error('Erreur lors de la récupération des données système:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleRefresh = () => {
    fetchSystemData();
  };

  const getStatusIcon = (healthy) => {
    if (healthy === true) return <CheckCircleIcon sx={{ color: 'success.main' }} />;
    if (healthy === false) return <ErrorIcon sx={{ color: 'error.main' }} />;
    return <InfoIcon sx={{ color: 'warning.main' }} />;
  };

  const getStatusColor = (healthy) => {
    if (healthy === true) return 'success';
    if (healthy === false) return 'error';
    return 'warning';
  };

  if (loading) {
    return (
      <PageLayout title="Vue d'ensemble du système" subtitle="Surveillance de la santé et performance du système">
        <Box display="flex" justifyContent="center" alignItems="center" height="200px">
          <CircularProgress />
          <Typography sx={{ ml: 2 }}>Chargement des données système...</Typography>
        </Box>
      </PageLayout>
    );
  }

  // Prepare CPU data for bar chart
  const cpuData = {
    labels: ['CPU Utilisation'],
    datasets: [
      {
        label: 'Utilisation (%)',
        data: [metrics?.cpu?.percent || 0],
        backgroundColor: 'rgba(54, 162, 235, 0.5)',
        borderColor: 'rgba(54, 162, 235, 1)',
        borderWidth: 1,
      },
    ],
  };

  return (
    <PageLayout 
      title="Vue d'ensemble du système" 
      subtitle="Surveillance de la santé et performance du système"
      actions={
        <Button 
          variant="contained" 
          startIcon={<RefreshIcon />}
          onClick={handleRefresh}
        >
          Actualiser
        </Button>
      }
    >
      <Grid container spacing={3}>
        {/* Health Status Summary */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Statut Général du Système
              </Typography>
              <Box display="flex" alignItems="center">
                {getStatusIcon(health?.overall_healthy)}
                <Typography 
                  variant="h5" 
                  sx={{ ml: 1 }}
                  color={getStatusColor(health?.overall_healthy) + '.main'}
                >
                  {health?.overall_healthy ? 'Système Opérationnel' : 'Problèmes Détectés'}
                </Typography>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Component Health Status */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Santé des Composants
              </Typography>
              <Grid container spacing={2}>
                {health?.components && Object.entries(health.components).map(([component, data]) => (
                  <Grid item xs={12} sm={6} md={4} key={component}>
                    <Card variant="outlined">
                      <CardContent>
                        <Box display="flex" alignItems="center" mb={1}>
                          {getStatusIcon(data.healthy)}
                          <Typography variant="subtitle1" sx={{ ml: 1, fontWeight: 'medium' }}>
                            {component.charAt(0).toUpperCase() + component.slice(1)}
                          </Typography>
                        </Box>
                        <Typography variant="body2" color="textSecondary">
                          {data.message}
                        </Typography>
                        <LinearProgress 
                          variant="determinate" 
                          value={data.percent || 0} 
                          color={getStatusColor(data.healthy)}
                          sx={{ mt: 1 }}
                        />
                        <Typography variant="caption">
                          {data.percent?.toFixed(1) || '0'}%
                        </Typography>
                      </CardContent>
                    </Card>
                  </Grid>
                ))}
              </Grid>
            </CardContent>
          </Card>
        </Grid>

        {/* Resource Usage */}
        <Grid item xs={12} md={4}>
          <Card>
            <CardContent>
              <Box display="flex" alignItems="center" mb={2}>
                <Avatar sx={{ bgcolor: 'primary.main', mr: 1 }}>
                  <SpeedIcon />
                </Avatar>
                <Typography variant="h6">Utilisation CPU</Typography>
              </Box>
              <Box display="flex" alignItems="center">
                <Typography variant="h4" color="primary">
                  {metrics?.cpu?.percent?.toFixed(1) || 0}%
                </Typography>
                <Box ml={2} flex={1}>
                  <LinearProgress 
                    variant="determinate" 
                    value={metrics?.cpu?.percent || 0} 
                    color={metrics?.cpu?.percent > 80 ? 'error' : metrics?.cpu?.percent > 60 ? 'warning' : 'primary'} 
                  />
                </Box>
              </Box>
              <Typography variant="body2" color="textSecondary" sx={{ mt: 1 }}>
                {metrics?.cpu?.cores || 0} cœurs, {metrics?.cpu?.count || 0} threads
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={4}>
          <Card>
            <CardContent>
              <Box display="flex" alignItems="center" mb={2}>
                <Avatar sx={{ bgcolor: 'secondary.main', mr: 1 }}>
                  <MemoryIcon />
                </Avatar>
                <Typography variant="h6">Utilisation Mémoire</Typography>
              </Box>
              <Box display="flex" alignItems="center">
                <Typography variant="h4" color="secondary">
                  {metrics?.memory?.percent?.toFixed(1) || 0}%
                </Typography>
                <Box ml={2} flex={1}>
                  <LinearProgress 
                    variant="determinate" 
                    value={metrics?.memory?.percent || 0} 
                    color={metrics?.memory?.percent > 85 ? 'error' : metrics?.memory?.percent > 70 ? 'warning' : 'secondary'} 
                  />
                </Box>
              </Box>
              <Typography variant="body2" color="textSecondary" sx={{ mt: 1 }}>
                {(metrics?.memory?.used / (1024**3)).toFixed(1) || 0} GB / {(metrics?.memory?.total / (1024**3)).toFixed(1) || 0} GB
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={4}>
          <Card>
            <CardContent>
              <Box display="flex" alignItems="center" mb={2}>
                <Avatar sx={{ bgcolor: 'success.main', mr: 1 }}>
                  <StorageIcon />
                </Avatar>
                <Typography variant="h6">Utilisation Disque</Typography>
              </Box>
              <Box display="flex" alignItems="center">
                <Typography variant="h4" color="success.main">
                  {metrics?.disk?.percent?.toFixed(1) || 0}%
                </Typography>
                <Box ml={2} flex={1}>
                  <LinearProgress 
                    variant="determinate" 
                    value={metrics?.disk?.percent || 0} 
                    color={metrics?.disk?.percent > 90 ? 'error' : metrics?.disk?.percent > 75 ? 'warning' : 'success'} 
                  />
                </Box>
              </Box>
              <Typography variant="body2" color="textSecondary" sx={{ mt: 1 }}>
                {(metrics?.disk?.used / (1024**3)).toFixed(1) || 0} GB / {(metrics?.disk?.total / (1024**3)).toFixed(1) || 0} GB
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        {/* CPU Cores Chart */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Utilisation des cœurs CPU
              </Typography>
              <BarChart data={cpuData} />
            </CardContent>
          </Card>
        </Grid>

        {/* Recent Logs */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Journaux Système Récents
              </Typography>
              <List>
                {logs.length > 0 ? (
                  logs.map((log, index) => (
                    <React.Fragment key={index}>
                      <ListItem>
                        <ListItemText
                          primary={log.message || 'Message de journal'}
                          secondary={new Date(log.timestamp || Date.now()).toLocaleString('fr-FR')}
                        />
                        <Chip 
                          label={log.level || 'INFO'} 
                          color={
                            log.level === 'ERROR' ? 'error' : 
                            log.level === 'WARNING' ? 'warning' : 
                            log.level === 'INFO' ? 'info' : 'default'
                          }
                          size="small"
                        />
                      </ListItem>
                      {index < logs.length - 1 && <Divider />}
                    </React.Fragment>
                  ))
                ) : (
                  <ListItem>
                    <ListItemText primary="Aucun journal disponible" />
                  </ListItem>
                )}
              </List>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </PageLayout>
  );
};

export default SystemOverview;