import api from './api';

export const reportsService = {
  async getDailySummary(date = null) {
    try {
      const params = date ? { date } : {};
      const response = await api.get('/reports/daily-summary', { params });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch daily summary');
    }
  },

  async getWeeklySummary(weekStart = null) {
    try {
      const params = weekStart ? { week_start: weekStart } : {};
      const response = await api.get('/reports/weekly-summary', { params });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch weekly summary');
    }
  },

  async getMonthlySummary(month = null) {
    try {
      const params = month ? { month } : {};
      const response = await api.get('/reports/monthly-summary', { params });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch monthly summary');
    }
  },

  async getCustomRangeReport(startDate, endDate) {
    try {
      const response = await api.get('/reports/custom-range', {
        params: { start_date: startDate, end_date: endDate }
      });
      return response.data;
    } catch (error) {
      throw new Error(error.response?.data?.detail || 'Failed to fetch custom range report');
    }
  },

  async generateReport(reportType, params = {}) {
    try {
      let response;
      switch (reportType) {
        case 'daily':
          response = await this.getDailySummary(params.date);
          break;
        case 'weekly':
          response = await this.getWeeklySummary(params.weekStart);
          break;
        case 'monthly':
          response = await this.getMonthlySummary(params.month);
          break;
        case 'custom':
          response = await this.getCustomRangeReport(params.startDate, params.endDate);
          break;
        default:
          throw new Error('Invalid report type');
      }
      return response;
    } catch (error) {
      throw new Error(error.message || 'Failed to generate report');
    }
  }
};