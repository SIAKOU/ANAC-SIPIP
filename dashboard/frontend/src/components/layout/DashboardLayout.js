import React, { useState } from 'react';
import { Box, useTheme } from '@mui/material';
import Header from '../common/Header';
import Sidebar from '../common/Sidebar';
import { useNavigate } from 'react-router-dom';

const DashboardLayout = ({ children }) => {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [darkMode, setDarkMode] = useState(false);
  const theme = useTheme();
  const navigate = useNavigate();

  const handleMenuClick = () => setSidebarOpen(true);
  const handleSidebarClose = () => setSidebarOpen(false);

  const toggleTheme = () => setDarkMode(prev => !prev);

  const handleLogout = () => {
    // Ici tu peux clear le token/session
    navigate('/login'); 
  };

  return (
    <Box 
      display="flex" 
      flexDirection="column" 
      height="100vh" 
      sx={{
        bgcolor: darkMode ? 'background.default' : 'grey.100',
        color: darkMode ? 'text.primary' : 'text.primary',
        transition: 'all 0.3s ease'
      }}
    >
      <Header 
        onMenuClick={handleMenuClick} 
        title="SIPIP – Système Intelligent de Prévention des Incursions sur Piste"
        onToggleTheme={toggleTheme}
        darkMode={darkMode}
        onLogout={handleLogout}
      />

      <Box display="flex" flex={1} overflow="hidden">
        <Sidebar open={sidebarOpen} onClose={handleSidebarClose} darkMode={darkMode} />
        <Box 
          component="main" 
          flex={1} 
          overflow="auto" 
          p={3} 
          sx={{ transition: 'all 0.3s ease' }}
        >
          {children}
        </Box>
      </Box>
    </Box>
  );
};

export default DashboardLayout;
