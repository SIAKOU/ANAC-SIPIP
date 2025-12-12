import React, { useState, useEffect, useRef, useCallback } from 'react';
import { 
  Box, Card, CardContent, Typography, CircularProgress, 
  FormControl, InputLabel, Select, MenuItem, Button 
} from '@mui/material';
import { PlayArrow, Stop, PhotoCamera } from '@mui/icons-material';

const DetectionVisualization = ({ cameraId, detections = [], onRefresh }) => {
  const canvasRef = useRef(null);
  const [loading, setLoading] = useState(false);
  const [imageUrl, setImageUrl] = useState(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [selectedDetectionType, setSelectedDetectionType] = useState('all');
  const [filteredDetections, setFilteredDetections] = useState([]);

  // Filter detections based on selected type
  useEffect(() => {
    if (selectedDetectionType === 'all') {
      setFilteredDetections(detections);
    } else {
      setFilteredDetections(detections.filter(d => d.object_type === selectedDetectionType));
    }
  }, [detections, selectedDetectionType]);

  // Fetch camera frame
  const fetchCameraFrame = useCallback(async () => {
    if (!cameraId) return;
    
    try {
      setLoading(true);
      // Use relative URL instead of hardcoded localhost
      const response = await fetch(`/api/v1/streams/${cameraId}/frame`);
      if (response.ok) {
        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        setImageUrl(url);
      }
    } catch (error) {
      console.error('Error fetching camera frame:', error);
    } finally {
      setLoading(false);
    }
  }, [cameraId]);

  // Draw detections on canvas
  const drawDetections = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    
    const ctx = canvas.getContext('2d');
    
    // Clear canvas
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    
    // Draw image if available
    if (imageUrl) {
      const img = new Image();
      img.onload = () => {
        // Set canvas dimensions to match image
        canvas.width = img.width;
        canvas.height = img.height;
        
        // Draw image
        ctx.drawImage(img, 0, 0);
        
        // Draw detections
        filteredDetections.forEach(detection => {
          const { x_min, y_min, x_max, y_max, object_type, confidence } = detection;
          
          // Draw bounding box
          ctx.strokeStyle = getColorForObject(object_type);
          ctx.lineWidth = 2;
          ctx.strokeRect(x_min, y_min, x_max - x_min, y_max - y_min);
          
          // Draw label background
          const label = `${object_type} ${(confidence * 100).toFixed(1)}%`;
          const textWidth = ctx.measureText(label).width;
          const textHeight = 16;
          
          ctx.fillStyle = getColorForObject(object_type);
          ctx.fillRect(x_min, y_min - textHeight - 4, textWidth + 8, textHeight + 4);
          
          // Draw label text
          ctx.fillStyle = 'white';
          ctx.font = '14px Arial';
          ctx.fillText(label, x_min + 4, y_min - 4);
        });
      };
      img.src = imageUrl;
    }
  }, [imageUrl, filteredDetections]);

  // Get color for object type
  const getColorForObject = (objectType) => {
    const colors = {
      'person': '#FF6B6B',
      'car': '#4ECDC4',
      'truck': '#45B7D1',
      'bus': '#96CEB4',
      'motorcycle': '#FFEAA7',
      'bicycle': '#DDA0DD',
      'animal': '#98D8C8',
      'default': '#A0A0A0'
    };
    return colors[objectType] || colors.default;
  };

  // Handle play/pause
  const togglePlayback = () => {
    if (isPlaying) {
      setIsPlaying(false);
    } else {
      setIsPlaying(true);
      fetchCameraFrame();
    }
  };

  // Refresh data
  const handleRefresh = useCallback(() => {
    if (onRefresh) onRefresh();
    fetchCameraFrame();
  }, [onRefresh, fetchCameraFrame]);

  // Draw when image or detections change
  useEffect(() => {
    if (imageUrl) {
      drawDetections();
    }
  }, [imageUrl, filteredDetections, drawDetections]);

  // Auto-refresh when playing
  useEffect(() => {
    let interval;
    if (isPlaying) {
      interval = setInterval(() => {
        fetchCameraFrame();
        if (onRefresh) onRefresh();
      }, 1000); // Refresh every second
    }
    return () => {
      if (interval) clearInterval(interval);
    };
  }, [isPlaying, fetchCameraFrame, onRefresh]);

  // Cleanup image URL
  useEffect(() => {
    return () => {
      if (imageUrl) {
        URL.revokeObjectURL(imageUrl);
      }
    };
  }, [imageUrl]);

  // Get unique object types for filter
  const getObjectTypes = () => {
    const types = [...new Set(detections.map(d => d.object_type))];
    return types;
  };

  return (
    <Card>
      <CardContent>
        <Box display="flex" justifyContent="space-between" alignItems="center" mb={2}>
          <Typography variant="h6">Visualisation des Détections</Typography>
          <Box>
            <FormControl size="small" sx={{ minWidth: 120, mr: 1 }}>
              <InputLabel>Type</InputLabel>
              <Select
                value={selectedDetectionType}
                label="Type"
                onChange={(e) => setSelectedDetectionType(e.target.value)}
              >
                <MenuItem value="all">Tous les types</MenuItem>
                {getObjectTypes().map(type => (
                  <MenuItem key={type} value={type}>{type}</MenuItem>
                ))}
              </Select>
            </FormControl>
            <Button
              variant="contained"
              color={isPlaying ? "secondary" : "primary"}
              startIcon={isPlaying ? <Stop /> : <PlayArrow />}
              onClick={togglePlayback}
              sx={{ mr: 1 }}
            >
              {isPlaying ? 'Pause' : 'Lecture'}
            </Button>
            <Button
              variant="outlined"
              startIcon={<PhotoCamera />}
              onClick={handleRefresh}
            >
              Capturer
            </Button>
          </Box>
        </Box>

        <Box position="relative" sx={{ bgcolor: '#f5f5f5', minHeight: 400 }}>
          {loading ? (
            <Box 
              display="flex" 
              alignItems="center" 
              justifyContent="center" 
              height="100%"
            >
              <CircularProgress />
            </Box>
          ) : (
            <>
              <canvas
                ref={canvasRef}
                style={{
                  maxWidth: '100%',
                  maxHeight: '600px',
                  display: 'block',
                  margin: '0 auto'
                }}
              />
              {!imageUrl && (
                <Box 
                  display="flex" 
                  alignItems="center" 
                  justifyContent="center" 
                  height="100%"
                  position="absolute"
                  top={0}
                  left={0}
                  right={0}
                  bottom={0}
                >
                  <Typography color="textSecondary">
                    Aucune image disponible. Cliquez sur "Capturer" pour obtenir une image.
                  </Typography>
                </Box>
              )}
            </>
          )}
        </Box>

        <Box mt={2}>
          <Typography variant="subtitle1">
            Détections ({filteredDetections.length} affichées sur {detections.length} totales)
          </Typography>
          <Box display="flex" flexWrap="wrap" gap={1} mt={1}>
            {filteredDetections.slice(0, 10).map((detection, index) => (
              <Box
                key={index}
                sx={{
                  p: 1,
                  border: '1px solid',
                  borderColor: getColorForObject(detection.object_type),
                  borderRadius: 1,
                  bgcolor: `${getColorForObject(detection.object_type)}20`
                }}
              >
                <Typography variant="caption">
                  {detection.object_type}: {(detection.confidence * 100).toFixed(1)}%
                </Typography>
              </Box>
            ))}
            {filteredDetections.length > 10 && (
              <Typography variant="caption" color="textSecondary">
                + {filteredDetections.length - 10} autres...
              </Typography>
            )}
          </Box>
        </Box>
      </CardContent>
    </Card>
  );
};

export default DetectionVisualization;