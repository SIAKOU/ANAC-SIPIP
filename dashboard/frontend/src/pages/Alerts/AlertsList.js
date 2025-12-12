import React, { useState, useEffect, useCallback } from 'react';
import { 
  Box, 
  Button, 
  Grid, 
  FormControl, 
  InputLabel, 
  Select, 
  MenuItem, 
  Chip, 
  TextField, 
  InputAdornment,
  Typography,
  CircularProgress,
  Alert
} from '@mui/material';
import { 
  Refresh as RefreshIcon,
  Search as SearchIcon,
  Warning as WarningIcon
} from '@mui/icons-material';
import PageLayout from '../../components/layout/PageLayout';
import AlertList from '../../components/alerts/AlertList';
import AlertSummary from '../../components/alerts/AlertSummary';
import { alertService } from '../../services/alerts';

const AlertsList = () => {
  const [alerts, setAlerts] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('all');
  const [searchTerm, setSearchTerm] = useState('');
  const [error, setError] = useState(null);

  const fetchAlerts = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      // Use the correct method name from the service
      const data = await alertService.getAlerts({ filter });
      setAlerts(data);
    } catch (error) {
      console.error('Error fetching alerts:', error);
      setError('Failed to load alerts. Please try again.');
    } finally {
      setLoading(false);
    }
  }, [filter]);

  const fetchStats = useCallback(async () => {
    try {
      const data = await alertService.getAlertStatistics();
      setStats(data);
    } catch (error) {
      console.error('Error fetching alert stats:', error);
    }
  }, []);

  useEffect(() => {
    fetchAlerts();
    fetchStats();
  }, [filter, fetchAlerts, fetchStats]);

  const handleAlertClick = (alert) => {
    console.log('Alert clicked:', alert);
    // Implementation for handling alert click
  };

  const handleRefresh = () => {
    fetchAlerts();
    fetchStats();
  };

  // Filter alerts based on search term
  const filteredAlerts = alerts.filter(alert => 
    alert.title?.toLowerCase().includes(searchTerm.toLowerCase()) ||
    alert.description?.toLowerCase().includes(searchTerm.toLowerCase()) ||
    alert.type?.toLowerCase().includes(searchTerm.toLowerCase())
  );

  if (loading && (!alerts || alerts.length === 0)) {
    return (
      <PageLayout
        title="Alerts"
        subtitle="Monitor and manage system alerts"
      >
        <Box display="flex" justifyContent="center" alignItems="center" minHeight="300px">
          <CircularProgress />
          <Typography variant="h6" sx={{ ml: 2 }}>
            Loading alerts...
          </Typography>
        </Box>
      </PageLayout>
    );
  }

  return (
    <PageLayout
      title="Alerts"
      subtitle="Monitor and manage system alerts"
      actions={
        <Button
          variant="outlined"
          startIcon={<RefreshIcon />}
          onClick={handleRefresh}
        >
          Refresh
        </Button>
      }
    >
      {error && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}
      
      <Grid container spacing={3}>
        <Grid item xs={12}>
          <AlertSummary stats={stats} />
        </Grid>
        <Grid item xs={12}>
          <Box display="flex" justifyContent="space-between" alignItems="center" mb={2} flexWrap="wrap" gap={2}>
            <Box display="flex" gap={2} flexWrap="wrap">
              <FormControl variant="outlined" size="small" sx={{ minWidth: 200 }}>
                <InputLabel>Filter</InputLabel>
                <Select
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                  label="Filter"
                >
                  <MenuItem value="all">All Alerts</MenuItem>
                  <MenuItem value="active">Active Only</MenuItem>
                  <MenuItem value="resolved">Resolved Only</MenuItem>
                  <MenuItem value="critical">Critical Only</MenuItem>
                </Select>
              </FormControl>
              <TextField
                size="small"
                placeholder="Search alerts..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                InputProps={{
                  startAdornment: (
                    <InputAdornment position="start">
                      <SearchIcon />
                    </InputAdornment>
                  ),
                }}
                sx={{ minWidth: 200 }}
              />
            </Box>
            <Chip
              icon={<WarningIcon />}
              label={`${filteredAlerts.length} Alerts`}
              color="primary"
              variant="outlined"
            />
          </Box>
          
          {filteredAlerts.length > 0 ? (
            <AlertList alerts={filteredAlerts} onAlertClick={handleAlertClick} />
          ) : (
            <Box 
              display="flex" 
              justifyContent="center" 
              alignItems="center" 
              minHeight="300px"
              textAlign="center"
            >
              <Box>
                <WarningIcon sx={{ fontSize: 64, color: 'text.secondary', mb: 2 }} />
                <Typography variant="h6" gutterBottom>
                  No alerts found
                </Typography>
                <Typography variant="body1" color="textSecondary">
                  {searchTerm ? 
                    `No alerts match your search for "${searchTerm}"` : 
                    'There are no alerts matching the current filter'
                  }
                </Typography>
              </Box>
            </Box>
          )}
        </Grid>
      </Grid>
    </PageLayout>
  );
};

export default AlertsList;