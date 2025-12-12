import api from './api';

export const detectionService = {
  async getDetections(params = {}) {
    try {
      const response = await api.get('/detections', { params });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch detections');
    }
  },

  async getDetection(detectionId) {
    try {
      const response = await api.get(`/detections/${detectionId}`);
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch detection');
    }
  },

  async createDetection(detectionData) {
    try {
      const response = await api.post('/detections', detectionData);
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to create detection');
    }
  },

  async deleteDetection(detectionId) {
    try {
      await api.delete(`/detections/${detectionId}`);
      return true;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to delete detection');
    }
  },

  async getDetectionsByCamera(cameraId, params = {}) {
    try {
      const response = await api.get(`/detections/camera/${cameraId}`, { params });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch detections by camera');
    }
  },

  async getDetectionStatistics(hours = 24) {
    try {
      const response = await api.get('/detections/statistics', {
        params: { hours }
      });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch detection statistics');
    }
  },

  async getRealTimeDetections(minutes = 5) {
    try {
      const response = await api.get('/detections/realtime', {
        params: { minutes }
      });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch real-time detections');
    }
  }
};