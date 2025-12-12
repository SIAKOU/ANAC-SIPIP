import React, { useState, useEffect } from 'react';
import {
  Grid,
  Card,
  CardMedia,
  CardContent,
  Typography,
  CardActions,
  Button,
  Chip,
  Box,
  CircularProgress,
  Alert
} from '@mui/material';
import { PlayArrow, Stop, Settings } from '@mui/icons-material';
import CameraStatus from './CameraStatus';

const CameraGrid = ({ cameras, onPlay, onStop, onConfigure }) => {
  const [cameraFrames, setCameraFrames] = useState({});
  const [loadingFrames, setLoadingFrames] = useState({});
  const [cameraStatuses, setCameraStatuses] = useState({});
  const [websocketError, setWebsocketError] = useState(null);

  // Setup WebSocket connection for real-time status updates
  useEffect(() => {
    // Use relative WebSocket URL instead of hardcoded localhost
    const wsUrl = `ws://${window.location.host.replace(':3000', '')}/api/v1/ws/camera-status`;
    const ws = new WebSocket(wsUrl);
    
    ws.onopen = () => {
      console.log('Connected to camera status WebSocket');
      setWebsocketError(null);
    };
    
    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === 'camera_status_update' || data.type === 'initial_camera_statuses') {
          const statuses = Array.isArray(data.data) ? data.data : [data.data];
          const statusMap = {};
          statuses.forEach(status => {
            statusMap[status.camera_id] = status;
          });
          setCameraStatuses(statusMap);
        }
      } catch (error) {
        console.error('Error parsing WebSocket message:', error);
      }
    };
    
    ws.onerror = (error) => {
      console.error('WebSocket error:', error);
      setWebsocketError('Erreur de connexion aux mises à jour en temps réel');
    };
    
    ws.onclose = () => {
      console.log('Disconnected from camera status WebSocket');
      // Attempt to reconnect after 5 seconds
      setTimeout(() => {
        // Reconnect logic would go here
      }, 5000);
    };
    
    // Return cleanup function
    return () => {
      if (ws.readyState === WebSocket.OPEN) {
        ws.close();
      }
    };
  }, []);

  // Fetch camera frames periodically
  useEffect(() => {
    const fetchCameraFrames = async () => {
      for (const camera of cameras) {
        if (camera.enabled) {
          try {
            setLoadingFrames(prev => ({ ...prev, [camera.id]: true }));
            // Use relative URL instead of hardcoded localhost
            const response = await fetch(`/api/v1/streams/${camera.camera_id}/frame`);
            if (response.ok) {
              const blob = await response.blob();
              const imageUrl = URL.createObjectURL(blob);
              setCameraFrames(prev => ({ ...prev, [camera.id]: imageUrl }));
            }
          } catch (error) {
            console.error(`Error fetching frame for camera ${camera.id}:`, error);
          } finally {
            setLoadingFrames(prev => ({ ...prev, [camera.id]: false }));
          }
        }
      }
    };

    // Fetch frames immediately
    fetchCameraFrames();

    // Set up interval to fetch frames every 2 seconds
    const interval = setInterval(fetchCameraFrames, 2000);

    // Clean up interval on component unmount
    return () => clearInterval(interval);
  }, [cameras]);

  const placeholderImg = "/placeholder-camera.jpg";

  // Group cameras into pairs for status view
  const groupedCameras = [];
  for (let i = 0; i < cameras.length; i += 2) {
    groupedCameras.push(cameras.slice(i, i + 2));
  }

  return (
    <Box>
      {websocketError && (
        <Alert severity="warning" sx={{ mb: 2 }}>
          {websocketError}. Les mises à jour en temps réel peuvent être affectées.
        </Alert>
      )}
      
      {/* Camera Status View */}
      <Box mb={4}>
        <Typography variant="h5" gutterBottom>
          Statut des Caméras en Temps Réel
        </Typography>
        <Grid container spacing={3}>
          {groupedCameras.map((cameraPair, index) => (
            <Grid item xs={12} key={index}>
              <Grid container spacing={3}>
                {cameraPair.map((camera) => {
                  const status = cameraStatuses[camera.camera_id] || {
                    camera_id: camera.camera_id,
                    is_connected: camera.enabled,
                    last_seen: new Date().toISOString(),
                    fps_actual: camera.fps || 0,
                    resolution: `${camera.width || 0}x${camera.height || 0}`
                  };
                  
                  return (
                    <Grid item xs={12} md={6} key={camera.id}>
                      <CameraStatus
                        camera={camera}
                        status={status}
                        onPlay={onPlay}
                        onStop={onStop}
                        onConfigure={onConfigure}
                      />
                    </Grid>
                  );
                })}
              </Grid>
            </Grid>
          ))}
        </Grid>
      </Box>

      {/* Camera Feed View */}
      <Box>
        <Typography variant="h5" gutterBottom>
          Flux Vidéo en Direct
        </Typography>
        <Grid container spacing={3}>
          {cameras.map((camera) => (
            <Grid item xs={12} sm={6} md={4} key={camera.id}>
              <Card
                sx={{
                  borderRadius: 3,
                  boxShadow: 4,
                  transition: "0.25s ease",
                  ":hover": { transform: "scale(1.02)", boxShadow: 8 }
                }}
              >
                {/* Camera Feed or Preview */}
                <Box sx={{ position: 'relative', height: 200 }}>
                  {loadingFrames[camera.id] ? (
                    <Box 
                      sx={{ 
                        height: 200, 
                        display: 'flex', 
                        alignItems: 'center', 
                        justifyContent: 'center',
                        backgroundColor: '#f5f5f5'
                      }}
                    >
                      <CircularProgress />
                    </Box>
                  ) : (
                    <CardMedia
                      component="img"
                      height="200"
                      image={cameraFrames[camera.id] || camera.thumbnail || placeholderImg}
                      alt={camera.name}
                      sx={{
                        objectFit: "cover",
                        borderTopLeftRadius: 12,
                        borderTopRightRadius: 12
                      }}
                    />
                  )}
                  
                  {/* Camera Status Indicator */}
                  <Chip
                    label={camera.enabled ? "Active" : "Inactive"}
                    color={camera.enabled ? "success" : "error"}
                    size="small"
                    sx={{
                      position: 'absolute',
                      top: 8,
                      right: 8,
                      fontWeight: 600
                    }}
                  />
                </Box>

                {/* Informations */}
                <CardContent>
                  <Typography variant="h6" fontWeight={700}>
                    {camera.name}
                  </Typography>
                  
                  <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
                    📍 {camera.location || "Localisation inconnue"}
                  </Typography>
                </CardContent>

                {/* Actions */}
                <CardActions sx={{ justifyContent: "space-between", px: 2, pb: 2 }}>
                  <Button
                    size="small"
                    startIcon={<PlayArrow />}
                    variant="contained"
                    color="success"
                    onClick={() => onPlay(camera.id)}
                    disabled={!camera.enabled}
                    sx={{ textTransform: "none", fontWeight: 600 }}
                  >
                    Lancer
                  </Button>

                  <Button
                    size="small"
                    startIcon={<Stop />}
                    variant="outlined"
                    color="error"
                    onClick={() => onStop(camera.id)}
                    sx={{ textTransform: "none", fontWeight: 600 }}
                  >
                    Arrêter
                  </Button>

                  <Button
                    size="small"
                    startIcon={<Settings />}
                    variant="text"
                    color="primary"
                    onClick={() => onConfigure(camera.id)}
                    sx={{ textTransform: "none", fontWeight: 600 }}
                  >
                    Configurer
                  </Button>
                </CardActions>
              </Card>
            </Grid>
          ))}
        </Grid>
      </Box>
    </Box>
  );
};

export default CameraGrid;