import React from 'react';
import { AppBar, Toolbar, Typography, IconButton, Button, Box } from '@mui/material';
import { Brightness4, Brightness7 } from '@mui/icons-material';
import { useAuth } from '../../context';
import { useNavigate } from 'react-router-dom';

const Header = ({ toggleTheme, currentTheme }) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login'); // Redirige vers la page login
  };

  return (
    <AppBar
      position="static"
      sx={{
        borderRadius: 2,
        mb: 2,
        boxShadow: 3,
      }}
    >
      <Toolbar sx={{ display: 'flex', gap: 2 }}>
        {/* Logo */}
        <Box
          component="img"
          src="/logo.png"
          alt="SIPIP Logo"
          sx={{
            height: 45,
            borderRadius: 1,
            boxShadow: 2,
          }}
        />

        {/* Titre */}
        <Typography
          variant="h6"
          component="div"
          sx={{
            flexGrow: 1,
            fontWeight: 600,
            textShadow: '0 1px 2px rgba(0,0,0,0.2)',
          }}
        >
          SIPIP – Système Intelligent de Prévention des Incursions sur Piste
        </Typography>

        {/* Bouton de changement de thème */}
        <IconButton
          color="inherit"
          onClick={toggleTheme}
          sx={{
            borderRadius: 2,
            transition: 'all 0.3s',
            '&:hover': {
              bgcolor: 'rgba(255,255,255,0.2)',
              transform: 'scale(1.1)',
            },
          }}
        >
          {currentTheme === 'light' ? <Brightness4 /> : <Brightness7 />}
        </IconButton>

        {/* Bouton Login / Déconnexion */}
        {user ? (
          <Button
            variant="outlined"
            color="inherit"
            onClick={handleLogout}
            sx={{
              borderRadius: 3,
              textTransform: 'none',
              fontWeight: 500,
              ml: 1,
              borderColor: 'rgba(255,255,255,0.7)',
              '&:hover': {
                borderColor: '#fff',
                bgcolor: 'rgba(255,255,255,0.1)',
              },
            }}
          >
            Déconnexion ({user.username})
          </Button>
        ) : (
          <Button
            variant="outlined"
            color="inherit"
            onClick={() => navigate('/login')}
            sx={{
              borderRadius: 3,
              textTransform: 'none',
              fontWeight: 500,
              ml: 1,
              borderColor: 'rgba(255,255,255,0.7)',
              '&:hover': {
                borderColor: '#fff',
                bgcolor: 'rgba(255,255,255,0.1)',
              },
            }}
          >
            Login
          </Button>
        )}
      </Toolbar>
    </AppBar>
  );
};

export default Header;
