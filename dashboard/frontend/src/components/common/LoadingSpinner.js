import React from 'react';
import { CircularProgress, Box, Typography, Fade } from '@mui/material';
import { useTheme } from '@mui/material/styles';

const LoadingSpinner = ({ 
  message = "Chargement en cours...",
  subMessage = "Veuillez patienter"
}) => {
  const theme = useTheme();

  return (
    <Fade in timeout={400}>
      <Box
        display="flex"
        flexDirection="column"
        alignItems="center"
        justifyContent="center"
        minHeight="260px"
        sx={{
          padding: 2,
          color: theme.palette.mode === 'dark' 
            ? theme.palette.grey[200] 
            : theme.palette.grey[800]
        }}
      >
        {/* Spinner amélioré */}
        <CircularProgress 
          thickness={5} 
          size={60}
          sx={{
            animationDuration: "900ms"
          }}
        />

        {/* Message principal */}
        <Typography 
          variant="h6" 
          sx={{ 
            marginTop: 2, 
            fontWeight: 600,
            textAlign: "center"
          }}
        >
          {message}
        </Typography>

        {/* Sous texte */}
        {subMessage && (
          <Typography 
            variant="body2" 
            sx={{ 
              marginTop: 1, 
              opacity: 0.7,
              textAlign: "center"
            }}
          >
            {subMessage}
          </Typography>
        )}
      </Box>
    </Fade>
  );
};

export default LoadingSpinner;
