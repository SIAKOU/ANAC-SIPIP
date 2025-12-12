import React, { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { 
  Box, Button, Grid, Typography, Card, CardContent, Chip, CircularProgress, Alert 
} from '@mui/material';
import { 
  ArrowBack as BackIcon, 
  PlayArrow as PlayIcon,
  Pause as PauseIcon,
  Fullscreen as FullscreenIcon,
  Settings as SettingsIcon,
  FiberManualRecord as ActiveIcon,
  RadioButtonUnchecked as InactiveIcon
} from '@mui/icons-material';
import PageLayout from '../../components/layout/PageLayout';
import CameraPlayer from '../../components/cameras/CameraPlayer';
import { cameraService } from '../../services/cameras';

const CameraDetail = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const [camera, setCamera] = useState(null);
  const [loading, setLoading] = useState(true);
  const [isPlaying, setIsPlaying] = useState(false);
  const [error, setError] = useState(null);

  // Fetch camera details
  const fetchCamera = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await cameraService.getCamera(id);
      setCamera(data);
    } catch (err) {
      console.error('Erreur lors du chargement de la caméra :', err);
      setError("Impossible de charger les détails de la caméra. Veuillez réessayer.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => { fetchCamera(); }, [fetchCamera]);

  const handlePlay = () => setIsPlaying(true);
  const handlePause = () => setIsPlaying(false);
  const handleFullscreen = () => console.log('Mode plein écran activé');
  const handleConfigure = () => console.log('Configuration caméra');

  if (loading) {
    return (
      <PageLayout title="Détails de la caméra">
        <Box display="flex" justifyContent="center" alignItems="center" minHeight="300px">
          <CircularProgress />
          <Typography variant="h6" sx={{ ml: 2 }}>Chargement des détails...</Typography>
        </Box>
      </PageLayout>
    );
  }

  if (error) {
    return (
      <PageLayout 
        title="Détails de la caméra" 
        actions={
          <Button variant="outlined" startIcon={<BackIcon />} onClick={() => navigate('/cameras')}>
            Retour aux caméras
          </Button>
        }
      >
        <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>
        <Button variant="contained" onClick={fetchCamera}>Réessayer</Button>
      </PageLayout>
    );
  }

  if (!camera) {
    return (
      <PageLayout 
        title="Caméra introuvable" 
        actions={
          <Button variant="outlined" startIcon={<BackIcon />} onClick={() => navigate('/cameras')}>
            Retour aux caméras
          </Button>
        }
      >
        <Alert severity="warning">Caméra avec l’ID {id} introuvable.</Alert>
      </PageLayout>
    );
  }

  return (
    <PageLayout
      title={camera.name}
      subtitle={camera.location}
      actions={
        <Button variant="outlined" startIcon={<BackIcon />} onClick={() => navigate('/cameras')}>
          Retour aux caméras
        </Button>
      }
    >
      <Grid container spacing={3}>
        {/* Live Stream Card */}
        <Grid item xs={12}>
          <Card sx={{ borderRadius: 2, boxShadow: 3 }}>
            <CardContent>
              <Box display="flex" justifyContent="space-between" alignItems="center" mb={2}>
                <Box>
                  <Typography variant="h6" gutterBottom>Flux vidéo en direct</Typography>
                  <Chip 
                    icon={camera.is_active ? <ActiveIcon /> : <InactiveIcon />}
                    label={camera.is_active ? 'Active' : 'Inactive'}
                    color={camera.is_active ? 'success' : 'default'}
                    size="small"
                  />
                </Box>
                <Box>
                  <Button 
                    variant="contained"
                    color={isPlaying ? "secondary" : "primary"}
                    startIcon={isPlaying ? <PauseIcon /> : <PlayIcon />}
                    onClick={isPlaying ? handlePause : handlePlay}
                    sx={{ mr: 1, borderRadius: 2 }}
                  >
                    {isPlaying ? 'Pause' : 'Play'}
                  </Button>
                  <Button 
                    variant="outlined"
                    startIcon={<FullscreenIcon />}
                    onClick={handleFullscreen}
                    sx={{ mr: 1, borderRadius: 2 }}
                  >
                    Plein écran
                  </Button>
                  <Button 
                    variant="outlined"
                    startIcon={<SettingsIcon />}
                    onClick={handleConfigure}
                    sx={{ borderRadius: 2 }}
                  >
                    Configurer
                  </Button>
                </Box>
              </Box>
              <CameraPlayer 
                camera={camera} 
                isPlaying={isPlaying} 
                onPlay={handlePlay} 
                onPause={handlePause} 
                onFullscreen={handleFullscreen} 
              />
            </CardContent>
          </Card>
        </Grid>

        {/* Camera Details Card */}
        <Grid item xs={12}>
          <Card sx={{ borderRadius: 2, boxShadow: 3 }}>
            <CardContent>
              <Typography variant="h6" gutterBottom>Détails de la caméra</Typography>
              <Grid container spacing={2}>
                {[
                  { label: 'Statut', value: camera.is_active ? 'Active' : 'Inactive', icon: camera.is_active ? <ActiveIcon /> : <InactiveIcon /> },
                  { label: 'URL RTSP', value: camera.rtsp_url },
                  { label: 'Dernière connexion', value: camera.last_seen || 'Jamais' },
                  { label: 'ID Caméra', value: camera.id },
                  { label: 'Modèle', value: camera.model || 'Inconnu' },
                  { label: 'Version Firmware', value: camera.firmware_version || 'Inconnu' },
                ].map((item, idx) => (
                  <Grid item xs={12} sm={6} md={4} key={idx}>
                    <Typography variant="body2" color="textSecondary"><strong>{item.label}</strong></Typography>
                    {item.icon ? (
                      <Chip icon={item.icon} label={item.value} color={camera.is_active ? 'success' : 'default'} size="small"/>
                    ) : (
                      <Typography variant="body1" sx={{ wordBreak: 'break-all', bgcolor: 'grey.100', p: 1, borderRadius: 1 }}>
                        {item.value}
                      </Typography>
                    )}
                  </Grid>
                ))}
              </Grid>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </PageLayout>
  );
};

export default CameraDetail;
