import React from 'react';
import ChatBot from '../components/chatbot/ChatBot';
import { Box, Typography, Paper } from '@mui/material';

const ChatBotPage = () => {
  return (
    <Box
      sx={{
        minHeight: '100vh',
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        background: 'linear-gradient(135deg, #42a5f5 0%, #1976d2 100%)',
        p: 2,
      }}
    >
      <Paper
        elevation={8}
        sx={{
          p: 3,
          width: '100%',
          maxWidth: 500,
          borderRadius: 3,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
        }}
      >
        <Typography variant="h5" gutterBottom fontWeight="bold" sx={{ mb: 2 }}>
          Assistance Intelligente
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 3, textAlign: 'center' }}>
          Posez vos questions ou obtenez de l’aide instantanément
        </Typography>

        {/* Conteneur du chatbot */}
        <Box
          sx={{
            width: '100%',
            height: '600px',
            maxHeight: '80vh',
            overflow: 'hidden',
            borderRadius: 2,
            border: '1px solid #ccc',
          }}
        >
          <ChatBot />
        </Box>
      </Paper>
    </Box>
  );
};

export default ChatBotPage;
