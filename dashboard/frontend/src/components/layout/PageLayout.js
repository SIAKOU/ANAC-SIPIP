import React from 'react';
import { Box, Typography, Divider } from '@mui/material';

const PageLayout = ({ title, subtitle, actions, children, maxWidth = '1200px' }) => {
  return (
    <Box
      sx={{
        width: '100%',
        maxWidth: maxWidth,
        mx: 'auto', // centrer horizontalement
        px: 3, // padding horizontal
        py: 2 // padding vertical
      }}
    >
      {/* Header de la page */}
      <Box display="flex" justifyContent="space-between" alignItems="center" mb={2} flexWrap="wrap">
        <Box>
          {title && (
            <Typography variant="h4" component="h1" gutterBottom sx={{ fontWeight: 600 }}>
              {title}
            </Typography>
          )}
          {subtitle && (
            <Typography variant="subtitle1" color="textSecondary">
              {subtitle}
            </Typography>
          )}
        </Box>
        {actions && (
          <Box sx={{ mt: { xs: 1, sm: 0 } }}>
            {actions}
          </Box>
        )}
      </Box>

      <Divider sx={{ mb: 3 }} />

      {/* Contenu principal */}
      <Box>
        {children}
      </Box>
    </Box>
  );
};

export default PageLayout;
