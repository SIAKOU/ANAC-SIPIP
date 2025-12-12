import React, { useState, useEffect } from 'react';
import {
  Box,
  Button,
  TextField,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  FormControlLabel,
  Switch,
  Alert
} from '@mui/material';
import { cameraService } from '../../services/cameras';

const CameraForm = ({ open, onClose, camera, onSave }) => {
  const [formData, setFormData] = useState({
    camera_id: '',
    name: '',
    location: '',
    url: '',
    enabled: true
  });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (camera) {
      setFormData({
        camera_id: camera.camera_id || '',
        name: camera.name || '',
        location: camera.location || '',
        url: camera.url || '',
        enabled: camera.enabled !== undefined ? camera.enabled : true
      });
    } else {
      setFormData({
        camera_id: '',
        name: '',
        location: '',
        url: '',
        enabled: true
      });
    }

    setError(null);
  }, [camera, open]);

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: type === 'checkbox' ? checked : value
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const cameraData = {
        camera_id: formData.camera_id || formData.name || 'camera_inconnue',
        name: formData.name || formData.camera_id,
        url: formData.url,
        location: formData.location,
        enabled: formData.enabled,
        priority: 1,
        fps: 30.0,
        width: 1920,
        height: 1080
      };

      let result;

      if (camera && camera.id) {
        const updateData = {
          name: cameraData.name,
          url: cameraData.url,
          location: cameraData.location,
          enabled: cameraData.enabled,
          fps: cameraData.fps,
          width: cameraData.width,
          height: cameraData.height
        };

        result = await cameraService.updateCamera(camera.id, updateData);
      } else {
        result = await cameraService.createCamera(cameraData);
      }

      onSave(result);
      onClose();

    } catch (err) {
      setError(err.message || "Une erreur est survenue.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
      
      <DialogTitle sx={{ fontWeight: 700 }}>
        {camera ? 'Modifier la caméra' : 'Ajouter une nouvelle caméra'}
      </DialogTitle>
      
      <DialogContent>
        {error && (
          <Alert severity="error" sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}

        <Box component="form" sx={{ mt: 1 }}>
          <TextField
            fullWidth
            label="Identifiant de la caméra"
            name="camera_id"
            value={formData.camera_id}
            onChange={handleChange}
            margin="normal"
            required
          />
          
          <TextField
            fullWidth
            label="Nom d’affichage"
            name="name"
            value={formData.name}
            onChange={handleChange}
            margin="normal"
          />
          
          <TextField
            fullWidth
            label="Localisation"
            name="location"
            value={formData.location}
            onChange={handleChange}
            margin="normal"
          />
          
          <TextField
            fullWidth
            label="URL de la caméra"
            name="url"
            value={formData.url}
            onChange={handleChange}
            margin="normal"
            placeholder="rtsp://ip:port/flux"
          />
          
          <FormControlLabel
            control={
              <Switch
                checked={formData.enabled}
                onChange={handleChange}
                name="enabled"
                color="primary"
              />
            }
            label="Caméra activée"
            sx={{ mt: 2 }}
          />
        </Box>
      </DialogContent>
      
      <DialogActions sx={{ p: 2 }}>
        <Button onClick={onClose} disabled={loading}>
          Annuler
        </Button>

        <Button
          onClick={handleSubmit}
          variant="contained"
          color="primary"
          disabled={loading}
          sx={{ fontWeight: 600 }}
        >
          {loading ? 'Enregistrement...' : 'Enregistrer'}
        </Button>
      </DialogActions>
    </Dialog>
  );
};

export default CameraForm;