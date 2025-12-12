// Simple test file to verify that our icon system works correctly
import React from 'react';
import { Box } from '@mui/material';
import { 
  Dashboard, 
  Videocam, 
  Warning, 
  LocalParking, 
  Insights,
  Settings,
  BarChart,
  Chat,
  Brightness4,
  Brightness7,
  LockOutlined,
  Google,
  Apple,
  Windows
} from './index';

// Test component to verify icons are imported correctly
const IconTest = () => {
  return (
    <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 2, p: 2 }}>
      <Dashboard />
      <Videocam />
      <Warning />
      <LocalParking />
      <Insights />
      <Settings />
      <BarChart />
      <Chat />
      <Brightness4 />
      <Brightness7 />
      <LockOutlined />
      <Google />
      <Apple />
      <Windows />
    </Box>
  );
};

export default IconTest;