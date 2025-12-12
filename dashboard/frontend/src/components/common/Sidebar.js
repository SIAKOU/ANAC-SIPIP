import React from 'react';
import { 
  Drawer, 
  List, 
  ListItemButton, 
  ListItemIcon, 
  ListItemText, 
  Divider, 
  Typography,
  Box
} from '@mui/material';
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
import { useNavigate } from 'react-router-dom';
import { useTheme } from '@mui/material/styles';

const Sidebar = ({ open, onClose }) => {
  const navigate = useNavigate();
  const theme = useTheme();

  const menuGroups = [
    {
      title: 'Tableau de bord',
      items: [{ text: 'Dashboard', icon: <DashboardIcon />, path: '/' }]
    },
    {
      title: 'Monitoring',
      items: [
        { text: 'Cameras', icon: <CamerasIcon />, path: '/cameras' },
        { text: 'Alerts', icon: <AlertsIcon />, path: '/alerts' },
        { text: 'Détection', icon: <DetectionIcon />, path: '/detection' }
      ]
    },
    {
      title: 'Gestion',
      items: [
        { text: 'Parking', icon: <ParkingIcon />, path: '/parking' },
        { text: 'Rapports', icon: <ReportsIcon />, path: '/reports' }
      ]
    },
    {
      title: 'Système',
      items: [
        { text: 'Paramètres', icon: <SystemIcon />, path: '/system' },
        { text: 'ChatBot', icon: <ChatIcon />, path: '/chatbot' }
      ]
    }
  ];

  return (
    <Drawer anchor="left" open={open} onClose={onClose}>
      <Box
        sx={{
          width: 280,
          height: '100%',
          bgcolor: theme.palette.mode === 'dark' ? '#1e1e1e' : '#f9f9f9',
          display: 'flex',
          flexDirection: 'column',
          p: 2
        }}
      >
        {/* HEADER LOGO */}
        <Box
          sx={{
            display: 'flex',
            alignItems: 'center',
            mb: 3,
            pb: 2,
            borderBottom: `1px solid ${theme.palette.divider}`
          }}
        >
          <img
            src="/logo.png"
            alt="Logo"
            style={{ height: 48, marginRight: 12 }}
          />

          <Typography
            variant="subtitle1"
            fontWeight={700}
            sx={{
              color: theme.palette.primary.main,
              lineHeight: 1.2
            }}
          >
            SIPIP
            <Typography
              variant="caption"
              sx={{ display: 'block', opacity: 0.7 }}
            >
              Système Intelligent de Prévention
              <br />des Incursions sur Piste
            </Typography>
          </Typography>
        </Box>

        {/* MENU */}
        <List sx={{ flex: 1 }}>
          {menuGroups.map((group, index) => (
            <Box key={index} mb={1}>
              <Typography
                variant="overline"
                sx={{
                  ml: 2,
                  fontWeight: 700,
                  opacity: 0.7,
                  color: theme.palette.text.secondary
                }}
              >
                {group.title}
              </Typography>

              {group.items.map((item) => (
                <ListItemButton
                  key={item.text}
                  onClick={() => {
                    navigate(item.path);
                    onClose();
                  }}
                  sx={{
                    borderRadius: 2,
                    mx: 1,
                    my: 0.5,
                    transition: '0.2s',
                    '&:hover': {
                      bgcolor:
                        theme.palette.mode === 'dark'
                          ? 'rgba(255,255,255,0.08)'
                          : 'rgba(25,118,210,0.10)'
                    }
                  }}
                >
                  <ListItemIcon sx={{ minWidth: 40 }}>
                    {item.icon}
                  </ListItemIcon>

                  <ListItemText
                    primary={item.text}
                    primaryTypographyProps={{ fontWeight: 500 }}
                  />
                </ListItemButton>
              ))}

              {index < menuGroups.length - 1 && (
                <Divider sx={{ my: 1.5 }} />
              )}
            </Box>
          ))}
        </List>
      </Box>
    </Drawer>
  );
};

export default Sidebar;
