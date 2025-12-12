import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Box, List, ListItemButton, ListItemIcon, ListItemText, Tooltip } from '@mui/material';
import {
  Dashboard as DashboardIcon,
  Videocam as CamerasIcon,
  Warning as AlertsIcon,
  LocalParking as ParkingIcon,
  Insights as DetectionIcon,
  Settings as SystemIcon,
  BarChart as ReportsIcon,
  Chat as ChatIcon
} from '@mui/icons-material';

const Sidebar = () => {
  const location = useLocation();

  const menuItems = [
    { path: '/dashboard', label: 'Dashboard', icon: <DashboardIcon /> },
    { path: '/cameras', label: 'Cameras', icon: <CamerasIcon /> },
    { path: '/alerts', label: 'Alerts', icon: <AlertsIcon /> },
    { path: '/parking', label: 'Parking', icon: <ParkingIcon /> },
    { path: '/detection', label: 'Detection', icon: <DetectionIcon /> },
    { path: '/system', label: 'System', icon: <SystemIcon /> },
    { path: '/reports', label: 'Reports', icon: <ReportsIcon /> },
    { path: '/chatbot', label: 'Chatbot', icon: <ChatIcon /> },
  ];

  return (
    <Box
      sx={{
        width: 250,
        height: '100vh',
        bgcolor: '#f5f5f5',
        borderRadius: '12px 0 0 12px',
        boxShadow: '2px 0 6px rgba(0,0,0,0.1)',
        display: 'flex',
        flexDirection: 'column',
        p: 2
      }}
    >
      <Box sx={{ mb: 4, textAlign: 'center' }}>
        <img src="/logo.png" alt="Logo" style={{ height: 50, marginBottom: 8 }} />
        <Box component="h3" sx={{ fontWeight: 600, color: '#1976d2', m: 0 }}>
          SIPIP
        </Box>
      </Box>

      <List sx={{ flex: 1 }}>
        {menuItems.map((item) => {
          const isActive = location.pathname === item.path;

          return (
            <Tooltip key={item.path} title={item.label} placement="right" arrow>
              <ListItemButton
                component={Link}
                to={item.path}
                sx={{
                  borderRadius: 2,
                  mb: 1,
                  bgcolor: isActive ? 'primary.main' : 'transparent',
                  color: isActive ? 'white' : 'text.primary',
                  '&:hover': {
                    bgcolor: isActive ? 'primary.dark' : 'rgba(25, 118, 210, 0.1)'
                  },
                  transition: 'all 0.2s ease'
                }}
              >
                <ListItemIcon sx={{ color: isActive ? 'white' : 'primary.main' }}>
                  {item.icon}
                </ListItemIcon>
                <ListItemText
                  primary={item.label}
                  primaryTypographyProps={{
                    fontWeight: 500
                  }}
                />
              </ListItemButton>
            </Tooltip>
          );
        })}
      </List>
    </Box>
  );
};

export default Sidebar;
