import React, { useState } from 'react';
import {
  Card, CardContent, Typography, Chip, Box, LinearProgress,
  Tooltip, IconButton
} from '@mui/material';
import {
  FiberManualRecord as OnlineIcon,
  FiberManualRecordOutlined as OfflineIcon,
  PlayArrow as PlayIcon,
  Stop as StopIcon,
  Settings as SettingsIcon
} from '@mui/icons-material';

const CameraStatus = ({ camera, status, onPlay, onStop, onConfigure }) => {
  const [isHovered, setIsHovered] = useState(false);

  // Get status color
  const getStatusColor = (isConnected) => {
    return isConnected ? 'success' : 'error';
  };

  // Get status text
  const getStatusText = (isConnected) => {
    return isConnected ? 'En ligne' : 'Hors ligne';
  };

  // Format FPS
  const formatFps = (fps) => {
    return fps ? `${fps.toFixed(1)} FPS` : 'N/A';
  };

  // Format resolution
  const formatResolution = (resolution) => {
    return resolution || 'N/A';
  };

  // Format last seen
  const formatLastSeen = (lastSeen) => {
    if (!lastSeen) return 'Jamais';
    
    const now = new Date();
    const seen = new Date(lastSeen);
    const diffMs = now - seen;
    const diffSecs = Math.floor(diffMs / 1000);
    const diffMins = Math.floor(diffSecs / 60);
    const diffHours = Math.floor(diffMins / 60);
    const diffDays = Math.floor(diffHours / 24);

    if (diffSecs < 60) {
      return `Il y a ${diffSecs} secondes`;
    } else if (diffMins < 60) {
      return `Il y a ${diffMins} minutes`;
    } else if (diffHours < 24) {
      return `Il y a ${diffHours} heures`;
    } else {
      return `Il y a ${diffDays} jours`;
    }
  };

  // Check if buttons should be disabled
  const isPlayDisabled = !camera?.enabled || status?.is_connected;
  const isStopDisabled = !status?.is_connected;

  return (
    <Card 
      sx={{ 
        height: '100%',
        boxShadow: isHovered ? 6 : 3,
        transition: 'box-shadow 0.3s ease',
        borderLeft: status?.is_connected ? '4px solid #4caf50' : '4px solid #f44336'
      }}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
    >
      <CardContent>
        <Box display="flex" justifyContent="space-between" alignItems="flex-start" mb={2}>
          <Box>
            <Typography variant="h6" gutterBottom>
              {camera?.name || 'Caméra'}
            </Typography>
            <Typography variant="body2" color="textSecondary">
              {camera?.location || 'Emplacement inconnu'}
            </Typography>
          </Box>
          <Chip
            icon={status?.is_connected ? <OnlineIcon /> : <OfflineIcon />}
            label={getStatusText(status?.is_connected)}
            color={getStatusColor(status?.is_connected)}
            size="small"
            variant="outlined"
          />
        </Box>

        <Box mb={2}>
          <Typography variant="subtitle2" color="textSecondary" gutterBottom>
            Détails de la connexion
          </Typography>
          
          <Box display="flex" justifyContent="space-between" mb={1}>
            <Typography variant="body2">FPS:</Typography>
            <Typography variant="body2" fontWeight="medium">
              {formatFps(status?.fps_actual)}
            </Typography>
          </Box>
          
          <Box display="flex" justifyContent="space-between" mb={1}>
            <Typography variant="body2">Résolution:</Typography>
            <Typography variant="body2" fontWeight="medium">
              {formatResolution(status?.resolution)}
            </Typography>
          </Box>
          
          <Box display="flex" justifyContent="space-between">
            <Typography variant="body2">Dernière activité:</Typography>
            <Typography variant="body2" fontWeight="medium">
              {formatLastSeen(status?.last_seen)}
            </Typography>
          </Box>
        </Box>

        <Box mb={2}>
          <Typography variant="subtitle2" color="textSecondary" gutterBottom>
            Progression
          </Typography>
          <LinearProgress 
            variant="determinate" 
            value={status?.fps_actual ? Math.min(100, (status.fps_actual / 30) * 100) : 0}
            color={status?.fps_actual > 20 ? 'success' : status?.fps_actual > 10 ? 'warning' : 'error'}
          />
          <Box display="flex" justifyContent="space-between" mt={0.5}>
            <Typography variant="caption" color="textSecondary">
              Qualité du flux
            </Typography>
            <Typography variant="caption" color="textSecondary">
              {status?.fps_actual > 20 ? 'Excellente' : status?.fps_actual > 10 ? 'Bonne' : 'Faible'}
            </Typography>
          </Box>
        </Box>

        <Box display="flex" justifyContent="space-between">
          <Tooltip title="Démarrer la caméra">
            {isPlayDisabled ? (
              <span>
                <IconButton 
                  size="small" 
                  color="success"
                  disabled={true}
                >
                  <PlayIcon />
                </IconButton>
              </span>
            ) : (
              <IconButton 
                size="small" 
                color="success"
                onClick={() => onPlay && onPlay(camera?.id)}
              >
                <PlayIcon />
              </IconButton>
            )}
          </Tooltip>
          
          <Tooltip title="Arrêter la caméra">
            {isStopDisabled ? (
              <span>
                <IconButton 
                  size="small" 
                  color="error"
                  disabled={true}
                >
                  <StopIcon />
                </IconButton>
              </span>
            ) : (
              <IconButton 
                size="small" 
                color="error"
                onClick={() => onStop && onStop(camera?.id)}
              >
                <StopIcon />
              </IconButton>
            )}
          </Tooltip>
          
          <Tooltip title="Configurer">
            <IconButton 
              size="small" 
              color="primary"
              onClick={() => onConfigure && onConfigure(camera?.id)}
            >
              <SettingsIcon />
            </IconButton>
          </Tooltip>
        </Box>
      </CardContent>
    </Card>
  );
};

export default CameraStatus;