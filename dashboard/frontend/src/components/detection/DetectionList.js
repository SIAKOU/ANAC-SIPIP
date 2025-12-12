import React from 'react';
import {
  Table, TableBody, TableCell, TableContainer, TableHead, TableRow,
  Paper, Typography, Chip, Box, IconButton, Tooltip
} from '@mui/material';
import { Delete, Image } from '@mui/icons-material';

const DetectionList = ({ detections = [], onDelete, onViewImage }) => {
  // Format timestamp
  const formatTimestamp = (timestamp) => {
    if (!timestamp) return 'N/A';
    const date = new Date(timestamp);
    return date.toLocaleString('fr-FR');
  };

  // Get confidence level
  const getConfidenceLevel = (confidence) => {
    if (confidence >= 0.8) return 'high';
    if (confidence >= 0.5) return 'medium';
    return 'low';
  };

  // Get confidence color
  const getConfidenceColor = (confidence) => {
    const level = getConfidenceLevel(confidence);
    switch (level) {
      case 'high': return 'success';
      case 'medium': return 'warning';
      case 'low': return 'error';
      default: return 'default';
    }
  };

  // Get object type color
  const getObjectTypeColor = (objectType) => {
    const colors = {
      'person': 'primary',
      'car': 'secondary',
      'truck': 'info',
      'bus': 'success',
      'motorcycle': 'warning',
      'bicycle': 'error',
      'animal': 'success',
      'default': 'default'
    };
    return colors[objectType] || colors.default;
  };

  if (detections.length === 0) {
    return (
      <Box textAlign="center" p={4}>
        <Typography color="textSecondary">
          Aucune détection trouvée
        </Typography>
      </Box>
    );
  }

  return (
    <TableContainer component={Paper}>
      <Table>
        <TableHead>
          <TableRow>
            <TableCell>Horodatage</TableCell>
            <TableCell>Caméra</TableCell>
            <TableCell>Type d'objet</TableCell>
            <TableCell>Confiance</TableCell>
            <TableCell>Position</TableCell>
            <TableCell>Actions</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {detections.map((detection) => (
            <TableRow 
              key={detection.id} 
              hover
              sx={{ '&:last-child td, &:last-child th': { border: 0 } }}
            >
              <TableCell component="th" scope="row">
                {formatTimestamp(detection.timestamp)}
              </TableCell>
              <TableCell>
                <Chip 
                  label={detection.camera_id} 
                  size="small" 
                  variant="outlined"
                />
              </TableCell>
              <TableCell>
                <Chip 
                  label={detection.object_type} 
                  color={getObjectTypeColor(detection.object_type)}
                  size="small"
                />
              </TableCell>
              <TableCell>
                <Chip 
                  label={`${(detection.confidence * 100).toFixed(1)}%`}
                  color={getConfidenceColor(detection.confidence)}
                  size="small"
                />
              </TableCell>
              <TableCell>
                <Typography variant="caption">
                  ({detection.x_min}, {detection.y_min}) - ({detection.x_max}, {detection.y_max})
                </Typography>
              </TableCell>
              <TableCell>
                <Tooltip title="Voir l'image">
                  <IconButton 
                    size="small" 
                    onClick={() => onViewImage && onViewImage(detection)}
                  >
                    <Image />
                  </IconButton>
                </Tooltip>
                <Tooltip title="Supprimer">
                  <IconButton 
                    size="small" 
                    onClick={() => onDelete && onDelete(detection.id)}
                    color="error"
                  >
                    <Delete />
                  </IconButton>
                </Tooltip>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  );
};

export default DetectionList;