import React, { useState, useEffect, useCallback } from 'react';
import { 
  Button, Grid, Box, TextField, InputAdornment, Chip, Typography, CircularProgress 
} from '@mui/material';
import { 
  Add as AddIcon, 
  Search as SearchIcon, 
  Videocam as CameraIcon,
  FiberManualRecord as ActiveIcon,
  RadioButtonUnchecked as InactiveIcon
} from '@mui/icons-material';
import PageLayout from '../../components/layout/PageLayout';
import CameraGrid from '../../components/cameras/CameraGrid';
import CameraForm from '../../components/cameras/CameraForm';
import { cameraService } from '../../services/cameras';

const CamerasList = () => {
  const [cameras, setCameras] = useState([]);
  const [filteredCameras, setFilteredCameras] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [showForm, setShowForm] = useState(false);
  const [selectedCamera, setSelectedCamera] = useState(null);

  const fetchCameras = useCallback(async () => {
    try {
      setLoading(true);
      const data = await cameraService.getCameras();
      setCameras(data);
      setFilteredCameras(data);
    } catch (error) {
      console.error('Erreur lors du chargement des caméras :', error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchCameras();
  }, [fetchCameras]);

  useEffect(() => {
    let result = cameras;

    // Filtre par recherche
    if (searchTerm) {
      result = result.filter(camera =>
        camera.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
        camera.location.toLowerCase().includes(searchTerm.toLowerCase())
      );
    }

    // Filtre par statut
    if (statusFilter !== 'all') {
      result = result.filter(camera =>
        statusFilter === 'active' ? camera.enabled : !camera.enabled
      );
    }

    setFilteredCameras(result);
  }, [searchTerm, statusFilter, cameras]);

  const handlePlay = (cameraId) => console.log('Lecture caméra:', cameraId);
  const handleStop = (cameraId) => console.log('Arrêt caméra:', cameraId);
  const handleConfigure = (cameraId) => {
    const camera = cameras.find(c => c.id === cameraId);
    setSelectedCamera(camera);
    setShowForm(true);
  };
  const handleAddCamera = () => {
    setSelectedCamera(null);
    setShowForm(true);
  };
  const handleSaveCamera = () => fetchCameras();

  if (loading) {
    return (
      <PageLayout title="Caméras" subtitle="Gérer et surveiller toutes les caméras">
        <Box display="flex" justifyContent="center" alignItems="center" minHeight="200px">
          <CircularProgress />
          <Typography variant="h6" sx={{ ml: 2 }}>Chargement des caméras...</Typography>
        </Box>
      </PageLayout>
    );
  }

  return (
    <>
      <PageLayout
        title="Caméras"
        subtitle="Gérer et surveiller toutes les caméras"
        actions={
          <Button
            variant="contained"
            color="primary"
            startIcon={<AddIcon />}
            onClick={handleAddCamera}
            sx={{ borderRadius: 2 }}
          >
            Ajouter une caméra
          </Button>
        }
      >
        <Box mb={3}>
          <Grid container spacing={2} alignItems="center">
            <Grid item xs={12} md={6}>
              <TextField
                fullWidth
                placeholder="Rechercher des caméras..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                InputProps={{
                  startAdornment: (
                    <InputAdornment position="start">
                      <SearchIcon />
                    </InputAdornment>
                  ),
                  sx: { borderRadius: 2 }
                }}
              />
            </Grid>
            <Grid item xs={12} md={6}>
              <Box display="flex" gap={1} flexWrap="wrap">
                <Chip 
                  label="Toutes" 
                  onClick={() => setStatusFilter('all')} 
                  color={statusFilter === 'all' ? 'primary' : 'default'}
                  variant={statusFilter === 'all' ? 'filled' : 'outlined'}
                  sx={{ borderRadius: 2 }}
                />
                <Chip 
                  label="Actives" 
                  onClick={() => setStatusFilter('active')} 
                  color={statusFilter === 'active' ? 'success' : 'default'}
                  variant={statusFilter === 'active' ? 'filled' : 'outlined'}
                  icon={<ActiveIcon />}
                  sx={{ borderRadius: 2 }}
                />
                <Chip 
                  label="Inactives" 
                  onClick={() => setStatusFilter('inactive')} 
                  color={statusFilter === 'inactive' ? 'default' : 'default'}
                  variant={statusFilter === 'inactive' ? 'filled' : 'outlined'}
                  icon={<InactiveIcon />}
                  sx={{ borderRadius: 2 }}
                />
                <Chip 
                  label={`${filteredCameras.length} caméras`} 
                  color="primary" 
                  variant="outlined"
                  sx={{ borderRadius: 2 }}
                />
              </Box>
            </Grid>
          </Grid>
        </Box>

        <Grid container spacing={3}>
          <Grid item xs={12}>
            {filteredCameras.length > 0 ? (
              <CameraGrid
                cameras={filteredCameras}
                onPlay={handlePlay}
                onStop={handleStop}
                onConfigure={handleConfigure}
              />
            ) : (
              <Box 
                display="flex" 
                justifyContent="center" 
                alignItems="center" 
                minHeight="300px"
                textAlign="center"
              >
                <Box>
                  <CameraIcon sx={{ fontSize: 64, color: 'text.secondary', mb: 2 }} />
                  <Typography variant="h6" gutterBottom>
                    Aucune caméra trouvée
                  </Typography>
                  <Typography variant="body1" color="textSecondary">
                    {searchTerm ? 
                      `Aucune caméra ne correspond à la recherche "${searchTerm}"` : 
                      'Aucune caméra n’est disponible dans le système'
                    }
                  </Typography>
                  <Button 
                    variant="contained" 
                    startIcon={<AddIcon />} 
                    onClick={handleAddCamera}
                    sx={{ mt: 2, borderRadius: 2 }}
                  >
                    Ajouter votre première caméra
                  </Button>
                </Box>
              </Box>
            )}
          </Grid>
        </Grid>
      </PageLayout>

      <CameraForm
        open={showForm}
        onClose={() => setShowForm(false)}
        camera={selectedCamera}
        onSave={handleSaveCamera}
      />
    </>
  );
};

export default CamerasList;