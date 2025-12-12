import React from 'react';
import { Box, Typography } from '@mui/material';

const Footer = () => {
  return (
    <Box
      component="footer"
      sx={{
        py: 2,
        px: 3,
        mt: 'auto',
        bgcolor: 'primary.main',
        color: 'white',
        textAlign: 'center',
        fontSize: 14
      }}
    >
      <Typography variant="body2">
        &copy; 2025 SIPIP – Système Intelligent de Prévention des Incursions sur Piste. Tous droits réservés.
      </Typography>
      <Typography variant="caption" display="block">
        Version 2.0.0
      </Typography>
    </Box>
  );
};

export default Footer;
