import api from './api';

export const cameraService = {
  async getCameras(params = {}) {
    try {
      // Ensure we're using the correct URL without double slashes
      const response = await api.get('/cameras', { params });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch cameras');
    }
  },

  async getCamera(cameraId) {
    try {
      const response = await api.get(`/cameras/${cameraId}`);
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch camera');
    }
  },

  async createCamera(cameraData) {
    try {
      const response = await api.post('/cameras', cameraData);
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to create camera');
    }
  },

  async updateCamera(cameraId, cameraData) {
    try {
      const response = await api.put(`/cameras/${cameraId}`, cameraData);
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to update camera');
    }
  },

  async deleteCamera(cameraId) {
    try {
      await api.delete(`/cameras/${cameraId}`);
      return true;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to delete camera');
    }
  },

  async getCameraStatus(cameraId) {
    try {
      const response = await api.get(`/cameras/${cameraId}/status`);
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch camera status');
    }
  },

  async getAllCameraStatuses() {
    try {
      const response = await api.get('/cameras/statuses');
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch camera statuses');
    }
  }
};