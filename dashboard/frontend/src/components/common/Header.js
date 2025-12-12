import React from 'react';
import { AppBar, Toolbar, Typography, Button, IconButton, Tooltip } from '@mui/material';
import { 
  Menu as MenuIcon, 
  Notifications as NotificationsIcon,
  LightMode,
  DarkMode
} from '@mui/icons-material';

import { useAuth } from '../../context/AuthContext';
import { useThemeMode } from '../../context/ThemeContext';
import { useNavigate } from 'react-router-dom';

const Header = ({ onMenuClick }) => {
  const { user, logout } = useAuth();
  const { mode, toggleColorMode } = useThemeMode();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login', { replace: true });
  };

  return (
    <AppBar 
      position="static"
      elevation={3}
      sx={{
        backdropFilter: "blur(6px)",
        backgroundColor: mode === "light" 
          ? "rgba(25, 118, 210, 0.9)" 
          : "rgba(18, 18, 18, 0.8)"
      }}
    >
      <Toolbar>

        {/* Menu button */}
        <IconButton 
          edge="start" 
          color="inherit" 
          aria-label="menu" 
          onClick={onMenuClick}
          sx={{ mr: 2 }}
        >
          <MenuIcon />
        </IconButton>

        {/* Title */}
        <Typography 
          variant="h6" 
          sx={{ flexGrow: 1, fontWeight: 'bold', letterSpacing: 0.5 }}
        >
          SIPIP – Système Intelligent de Prévention des Incursions sur Piste
        </Typography>

        {/* Toggle Theme */}
        <Tooltip title={`Activer le mode ${mode === "light" ? "sombre" : "clair"}`}>
          <IconButton color="inherit" onClick={toggleColorMode}>
            {mode === "light" ? <DarkMode /> : <LightMode />}
          </IconButton>
        </Tooltip>

        {/* Notifications */}
        <Tooltip title="Notifications">
          <IconButton color="inherit">
            <NotificationsIcon />
          </IconButton>
        </Tooltip>

        {/* Logout */}
        {user && (
          <Button 
            color="inherit" 
            onClick={handleLogout}
            sx={{
              ml: 1,
              textTransform: "none",
              fontWeight: "bold"
            }}
          >
            Déconnexion ({user.username})
          </Button>
        )}
      </Toolbar>
    </AppBar>
  );
};

export default Header;
