import React, { memo } from "react";
import {
  List,
  ListItem,
  ListItemText,
  Divider,
  Typography,
  Box,
  Chip,
  Fade,
} from "@mui/material";
import { History, Chat as ChatIcon } from "@mui/icons-material";

const ChatHistory = ({ history = [], onSelectConversation }) => {
  return (
    <Box
      sx={{
        height: "100%",
        display: "flex",
        flexDirection: "column",
        bgcolor: "background.paper",
      }}
    >
      {/* HEADER */}
      <Box
        display="flex"
        alignItems="center"
        p={2}
        sx={{
          bgcolor: "primary.main",
          color: "white",
          boxShadow: 2,
        }}
      >
        <History sx={{ mr: 1 }} />
        <Typography variant="h6" fontWeight="bold">
          Conversation History
        </Typography>
      </Box>

      <Divider />

      {/* LIST CONTENT */}
      <Box sx={{ flex: 1, overflowY: "auto" }}>
        <List sx={{ p: 0 }}>
          {history.length > 0 ? (
            history.map((conversation, index) => (
              <Fade in key={index} timeout={500}>
                <ListItem
                  button
                  onClick={() =>
                    onSelectConversation &&
                    onSelectConversation(conversation)
                  }
                  sx={{
                    py: 2,
                    px: 2,
                    borderBottom: "1px solid",
                    borderColor: "divider",
                    transition: "0.2s",
                    "&:hover": {
                      bgcolor: "action.hover",
                      transform: "scale(1.01)",
                    },
                  }}
                >
                  <Box
                    sx={{
                      mr: 2,
                      color: "primary.main",
                      display: "flex",
                      alignItems: "center",
                    }}
                  >
                    <ChatIcon />
                  </Box>

                  <ListItemText
                    primary={
                      <Typography variant="body1" fontWeight="medium">
                        {conversation.title ||
                          `Conversation ${conversation.id ?? index + 1}`}
                      </Typography>
                    }
                    secondary={
                      <Typography variant="caption" color="text.secondary">
                        {new Date(conversation.timestamp).toLocaleString()}
                      </Typography>
                    }
                  />

                  <Chip
                    label={conversation.messages?.length || 0}
                    size="small"
                    variant="outlined"
                    color="primary"
                    sx={{ ml: 1 }}
                  />
                </ListItem>
              </Fade>
            ))
          ) : (
            <ListItem
              sx={{
                justifyContent: "center",
                py: 5,
              }}
            >
              <Box textAlign="center">
                <History
                  sx={{
                    fontSize: 48,
                    color: "text.secondary",
                    mb: 1,
                  }}
                />
                <Typography variant="body1" color="text.secondary">
                  No conversation history
                </Typography>
              </Box>
            </ListItem>
          )}
        </List>
      </Box>
    </Box>
  );
};

// Prevent unnecessary rerenders
export default memo(ChatHistory);
