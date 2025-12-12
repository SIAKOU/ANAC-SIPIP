import React, { useState, useEffect } from 'react';
import { 
  Grid, Card, CardContent, Typography, Box, Tabs, Tab,
  FormControl, InputLabel, Select, MenuItem
} from '@mui/material';
import PageLayout from '../../components/layout/PageLayout';
import BarChart from '../../components/charts/BarChart';
import PieChart from '../../components/charts/PieChart';
import LoadingSpinner from '../../components/common/LoadingSpinner';
import DetectionVisualization from '../../components/detection/DetectionVisualization';
import DetectionList from '../../components/detection/DetectionList';
import { detectionService } from '../../services/detection';
import { cameraService } from '../../services/cameras';

const DetectionOverview = () => {
  const [loading, setLoading] = useState(true);
  const [detectionStats, setDetectionStats] = useState(null);
  const [detections, setDetections] = useState([]);
  const [cameras, setCameras] = useState([]);
  const [selectedCamera, setSelectedCamera] = useState('all');
  const [activeTab, setActiveTab] = useState(0);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 30000); // Actualisation toutes les 30s
    return () => clearInterval(interval);
  }, []);

  const fetchData = async () => {
    try {
      setLoading(true);
      setError(null);
      
      // Fetch all required data in parallel
      const [statsData, detectionsData, camerasData] = await Promise.all([
        detectionService.getDetectionStatistics(),
        detectionService.getRealTimeDetections(),
        cameraService.getCameras()
      ]);
      
      setDetectionStats(statsData);
      setDetections(detectionsData);
      setCameras(camerasData);
    } catch (err) {
      console.error('Erreur lors de la récupération des données de détection :', err);
      setError('Impossible de charger les données de détection');
    } finally {
      setLoading(false);
    }
  };

  const handleTabChange = (event, newValue) => {
    setActiveTab(newValue);
  };

  const handleCameraChange = (event) => {
    setSelectedCamera(event.target.value);
  };

  const handleRefreshDetections = async () => {
    try {
      const detectionsData = await detectionService.getRealTimeDetections();
      setDetections(detectionsData);
    } catch (err) {
      console.error('Erreur lors de l\'actualisation des détections :', err);
    }
  };

  const handleDeleteDetection = async (detectionId) => {
    try {
      await detectionService.deleteDetection(detectionId);
      // Refresh detections after deletion
      const detectionsData = await detectionService.getRealTimeDetections();
      setDetections(detectionsData);
    } catch (err) {
      console.error('Erreur lors de la suppression de la détection :', err);
    }
  };

  const getFilteredDetections = () => {
    if (selectedCamera === 'all') {
      return detections;
    }
    return detections.filter(detection => detection.camera_id === selectedCamera);
  };

  if (loading) return <LoadingSpinner message="Chargement des données de détection..." />;
  if (error) return <Typography color="error">{error}</Typography>;

  const filteredDetections = getFilteredDetections();

  return (
    <PageLayout
      title="Surveillance des Objets"
      subtitle="Analyse des détections en temps réel par intelligence artificielle"
    >
      <Tabs value={activeTab} onChange={handleTabChange} sx={{ mb: 3 }}>
        <Tab label="Vue d'ensemble" />
        <Tab label="Visualisation" />
        <Tab label="Liste des détections" />
      </Tabs>

      {activeTab === 0 && (
        <Grid container spacing={3}>
          {/* Résumé du jour */}
          <Grid item xs={12} md={6}>
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>
                  Résumé des détections
                </Typography>
                <Box display="flex" justifyContent="space-around" mt={2}>
                  <Box textAlign="center">
                    <Typography variant="h4" color="primary">
                      {detectionStats?.total_detections || 0}
                    </Typography>
                    <Typography variant="body2" color="textSecondary">
                      Total des détections
                    </Typography>
                  </Box>
                  <Box textAlign="center">
                    <Typography variant="h4" color="success.main">
                      {detectionStats?.average_confidence ? (detectionStats.average_confidence * 100).toFixed(1) + '%' : 'N/A'}
                    </Typography>
                    <Typography variant="body2" color="textSecondary">
                      Confiance moyenne
                    </Typography>
                  </Box>
                  <Box textAlign="center">
                    <Typography variant="h4" color="secondary">
                      {Object.keys(detectionStats?.camera_stats || {}).length || 0}
                    </Typography>
                    <Typography variant="body2" color="textSecondary">
                      Caméras actives
                    </Typography>
                  </Box>
                </Box>
              </CardContent>
            </Card>
          </Grid>

          {/* Filtres */}
          <Grid item xs={12} md={6}>
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>
                  Filtres
                </Typography>
                <FormControl fullWidth>
                  <InputLabel>Caméra</InputLabel>
                  <Select
                    value={selectedCamera}
                    label="Caméra"
                    onChange={handleCameraChange}
                  >
                    <MenuItem value="all">Toutes les caméras</MenuItem>
                    {cameras.map(camera => (
                      <MenuItem key={camera.camera_id} value={camera.camera_id}>
                        {camera.name}
                      </MenuItem>
                    ))}
                  </Select>
                </FormControl>
              </CardContent>
            </Card>
          </Grid>

          {/* Types de détection */}
          <Grid item xs={12} md={6}>
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>
                  Types de détection
                </Typography>
                {detectionStats?.detections_by_type && (
                  <PieChart 
                    data={{
                      labels: Object.keys(detectionStats.detections_by_type),
                      datasets: [{
                        data: Object.values(detectionStats.detections_by_type),
                        backgroundColor: [
                          'rgba(255, 99, 132, 0.6)',
                          'rgba(54, 162, 235, 0.6)',
                          'rgba(255, 206, 86, 0.6)',
                          'rgba(75, 192, 192, 0.6)',
                          'rgba(153, 102, 255, 0.6)',
                          'rgba(255, 159, 64, 0.6)'
                        ]
                      }]
                    }} 
                    title="Répartition par type" 
                  />
                )}
              </CardContent>
            </Card>
          </Grid>

          {/* Évolution dans le temps */}
          <Grid item xs={12} md={6}>
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>
                  Détections récentes
                </Typography>
                <BarChart 
                  data={{
                    labels: Object.keys(detectionStats?.detections_by_type || {}),
                    datasets: [{
                      label: 'Nombre de détections',
                      data: Object.values(detectionStats?.detections_by_type || {}),
                      backgroundColor: 'rgba(54, 162, 235, 0.6)',
                      borderColor: 'rgba(54, 162, 235, 1)',
                      borderWidth: 1
                    }]
                  }} 
                  title="Détections par type" 
                />
              </CardContent>
            </Card>
          </Grid>
        </Grid>
      )}

      {activeTab === 1 && (
        <Grid container spacing={3}>
          <Grid item xs={12}>
            <DetectionVisualization 
              cameraId={selectedCamera !== 'all' ? selectedCamera : cameras[0]?.camera_id}
              detections={filteredDetections}
              onRefresh={handleRefreshDetections}
            />
          </Grid>
        </Grid>
      )}

      {activeTab === 2 && (
        <Grid container spacing={3}>
          <Grid item xs={12}>
            <DetectionList 
              detections={filteredDetections}
              onDelete={handleDeleteDetection}
            />
          </Grid>
        </Grid>
      )}
    </PageLayout>
  );
};

export default DetectionOverview;