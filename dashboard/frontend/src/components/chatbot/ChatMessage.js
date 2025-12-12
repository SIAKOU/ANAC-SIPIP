import React from 'react';
import { Box, Typography, Paper, Avatar } from '@mui/material';
import { AccountCircle, SmartToy } from '@mui/icons-material';

const ChatMessage = ({ message }) => {
  const isBot = message.sender === 'bot';

  return (
    <Box
      display="flex"
      justifyContent={isBot ? "flex-start" : "flex-end"}
      mb={2}
      mx="auto"
      maxWidth="800px"
      sx={{
        animation: "fadeIn 0.25s ease-in-out",
        "@keyframes fadeIn": {
          from: { opacity: 0, transform: "translateY(5px)" },
          to: { opacity: 1, transform: "translateY(0)" }
        }
      }}
    >
      {/* Avatar Bot */}
      {isBot && (
        <Avatar
          sx={{
            bgcolor: "#1976d2",
            width: 34,
            height: 34,
            mr: 1
          }}
        >
          <SmartToy fontSize="small" />
        </Avatar>
      )}

      {/* Bulle du message */}
      <Paper
        elevation={2}
        sx={{
          maxWidth: "75%",
          padding: "12px 16px",
          backgroundColor: isBot ? "#ffffff" : "#1976d2",
          color: isBot ? "#333" : "#fff",
          borderRadius: "18px",
          borderBottomLeftRadius: isBot ? "4px" : "18px",
          borderBottomRightRadius: isBot ? "18px" : "4px",
          boxShadow: "0 2px 4px rgba(0,0,0,0.12)",
        }}
      >
        <Typography
          variant="body1"
          sx={{
            wordWrap: "break-word",
            whiteSpace: "pre-line",
            lineHeight: 1.5
          }}
        >
          {message.text}
        </Typography>

        {/* Timestamp */}
        <Typography
          variant="caption"
          sx={{
            display: "block",
            mt: 0.7,
            opacity: 0.6,
            textAlign: isBot ? "left" : "right",
            fontSize: "0.72rem"
          }}
        >
          {message.timestamp.toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit"
          })}
        </Typography>
      </Paper>

      {/* Avatar User */}
      {!isBot && (
        <Avatar
          sx={{
            bgcolor: "#1976d2",
            width: 34,
            height: 34,
            ml: 1
          }}
        >
          <AccountCircle fontSize="small" />
        </Avatar>
      )}
    </Box>
  );
};

export default ChatMessage;
