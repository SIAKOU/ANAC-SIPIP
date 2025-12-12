import api from './api';

export const parkingService = {
  async getParkingZones(params = {}) {
    try {
      const response = await api.get('/parking/zones', { params });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch parking zones');
    }
  },

  async getParkingZone(zoneId) {
    try {
      const response = await api.get(`/parking/zones/${zoneId}`);
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch parking zone');
    }
  },

  async createParkingZone(zoneData) {
    try {
      const response = await api.post('/parking/zones', zoneData);
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to create parking zone');
    }
  },

  async updateParkingZone(zoneId, zoneData) {
    try {
      const response = await api.put(`/parking/zones/${zoneId}`, zoneData);
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to update parking zone');
    }
  },

  async deleteParkingZone(zoneId) {
    try {
      await api.delete(`/parking/zones/${zoneId}`);
      return true;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to delete parking zone');
    }
  },

  async getParkingEvents(params = {}) {
    try {
      const response = await api.get('/parking/events', { params });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch parking events');
    }
  },

  async getCurrentOccupancy() {
    try {
      const response = await api.get('/parking/occupancy');
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch parking occupancy');
    }
  },

  async getParkingStatistics() {
    try {
      const response = await api.get('/parking/statistics');
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch parking statistics');
    }
  }
};