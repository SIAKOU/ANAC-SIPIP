import React, { useState } from 'react';
import { Grid, Card, CardContent, Typography, Button, Box, FormControl, InputLabel, Select, MenuItem, TextField, Alert } from '@mui/material';
import { PictureAsPdf as PdfIcon, TableChart as CsvIcon } from '@mui/icons-material';
import PageLayout from '../../components/layout/PageLayout';
import BarChart from '../../components/charts/BarChart';
import { reportsService } from '../../services/reports';

const ReportsOverview = () => {
  const [reportType, setReportType] = useState('daily');
  const [dateRange, setDateRange] = useState({ start: '', end: '' });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);

  // Données exemple pour le graphique
  const alertData = {
    labels: ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim'],
    datasets: [
      {
        label: 'Alertes',
        data: [12, 19, 3, 5, 2, 3, 9],
        backgroundColor: 'rgba(255, 99, 132, 0.2)',
        borderColor: 'rgba(255, 99, 132, 1)',
        borderWidth: 1,
      },
    ],
  };

  const handleGenerateReport = async () => {
    try {
      setLoading(true);
      setError(null);
      setSuccess(null);
      
      let params = {};
      switch (reportType) {
        case 'daily':
          params = { date: new Date().toISOString().split('T')[0] };
          break;
        case 'weekly':
          const today = new Date();
          const weekStart = new Date(today.setDate(today.getDate() - today.getDay()));
          params = { weekStart: weekStart.toISOString().split('T')[0] };
          break;
        case 'monthly':
          params = { month: new Date().toISOString().slice(0, 7) };
          break;
        case 'custom':
          if (!dateRange.start || !dateRange.end) {
            throw new Error('Veuillez sélectionner une date de début et de fin');
          }
          params = { startDate: dateRange.start, endDate: dateRange.end };
          break;
        default:
          throw new Error('Type de rapport invalide');
      }

      const report = await reportsService.generateReport(reportType, params);
      setSuccess(`Rapport généré avec succès !`);
      console.log('Rapport généré:', report);
    } catch (err) {
      setError(err.message || 'Échec de la génération du rapport');
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadPDF = () => {
    console.log('Téléchargement du rapport PDF');
    setSuccess('Rapport PDF téléchargé avec succès !');
  };

  const handleDownloadCSV = () => {
    console.log('Téléchargement du rapport CSV');
    setSuccess('Rapport CSV téléchargé avec succès !');
  };

  return (
    <PageLayout
      title="Rapports"
      subtitle="Générer et télécharger les rapports du système"
    >
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {success && <Alert severity="success" sx={{ mb: 2 }}>{success}</Alert>}

      <Grid container spacing={3}>
        {/* Génération de rapport */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Générer un rapport
              </Typography>
              <Box display="flex" flexWrap="wrap" gap={2} alignItems="center">
                <FormControl variant="outlined" size="small" sx={{ minWidth: 180 }}>
                  <InputLabel>Type de rapport</InputLabel>
                  <Select
                    value={reportType}
                    onChange={(e) => setReportType(e.target.value)}
                    label="Type de rapport"
                  >
                    <MenuItem value="daily">Résumé quotidien</MenuItem>
                    <MenuItem value="weekly">Résumé hebdomadaire</MenuItem>
                    <MenuItem value="monthly">Résumé mensuel</MenuItem>
                    <MenuItem value="custom">Plage personnalisée</MenuItem>
                  </Select>
                </FormControl>

                {reportType === 'custom' && (
                  <>
                    <TextField
                      label="Date de début"
                      type="date"
                      InputLabelProps={{ shrink: true }}
                      size="small"
                      value={dateRange.start}
                      onChange={(e) => setDateRange({ ...dateRange, start: e.target.value })}
                    />
                    <TextField
                      label="Date de fin"
                      type="date"
                      InputLabelProps={{ shrink: true }}
                      size="small"
                      value={dateRange.end}
                      onChange={(e) => setDateRange({ ...dateRange, end: e.target.value })}
                    />
                  </>
                )}

                <Button
                  variant="contained"
                  color="primary"
                  onClick={handleGenerateReport}
                  disabled={loading}
                >
                  {loading ? 'Génération...' : 'Générer le rapport'}
                </Button>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Graphique */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Box display="flex" justifyContent="space-between" alignItems="center" mb={2}>
                <Typography variant="h6">Tendances des alertes hebdomadaires</Typography>
                <Box>
                  <Button variant="outlined" startIcon={<PdfIcon />} sx={{ mr: 1 }} onClick={handleDownloadPDF}>
                    PDF
                  </Button>
                  <Button variant="outlined" startIcon={<CsvIcon />} onClick={handleDownloadCSV}>
                    CSV
                  </Button>
                </Box>
              </Box>
              <BarChart data={alertData} />
            </CardContent>
          </Card>
        </Grid>

        {/* Rapports récents */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>Rapports récents</Typography>
              <Box mt={2}>
                <Typography variant="body2" gutterBottom>Résumé quotidien - 08 Déc 2025 (PDF)</Typography>
                <Typography variant="body2" gutterBottom>Résumé hebdomadaire - Semaine 49 (PDF, CSV)</Typography>
                <Typography variant="body2" gutterBottom>Performance des caméras - Novembre 2025 (PDF)</Typography>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        {/* Rapports programmés */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>Rapports programmés</Typography>
              <Box mt={2}>
                <Typography variant="body2" gutterBottom>Résumé hebdomadaire - Chaque lundi à 09:00</Typography>
                <Typography variant="body2" gutterBottom>Résumé mensuel - Premier jour de chaque mois</Typography>
              </Box>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </PageLayout>
  );
};

export default ReportsOverview;
