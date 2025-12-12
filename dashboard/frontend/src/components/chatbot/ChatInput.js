import React from "react";
import { Box, TextField, Fab } from "@mui/material";
import { Send as SendIcon } from "@mui/icons-material";

const ChatInput = ({ value, onChange, onSend, onKeyDown, disabled }) => {
  const handleKeyDown = (e) => {
    // ENTER pour envoyer / SHIFT+ENTER pour nouvelle ligne
    if (onKeyDown) onKeyDown(e);
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (!disabled && value.trim() !== "") {
        onSend();
      }
    }
  };

  return (
    <Box
      display="flex"
      alignItems="flex-end"
      gap={1}
      sx={{ padding: "8px", backgroundColor: "transparent" }}
    >
      <TextField
        fullWidth
        multiline
        maxRows={6}
        value={value}
        onChange={onChange}
        onKeyDown={handleKeyDown}
        placeholder="Écris ton message ici…"
        variant="outlined"
        size="small"
        disabled={disabled}
        sx={{
          "& .MuiOutlinedInput-root": {
            borderRadius: "22px",
            backgroundColor: "white",
            paddingRight: "12px",
            transition: "border-color 0.2s ease",
            "& fieldset": {
              borderColor: "#d6d6d6",
            },
            "&:hover fieldset": {
              borderColor: "#1565c0",
            },
            "&.Mui-focused fieldset": {
              borderColor: "#1976d2",
              borderWidth: "2px",
            },
          },
        }}
      />

      <Fab
        color="primary"
        onClick={onSend}
        disabled={disabled || !value.trim()}
        size="small"
        aria-label="send"
        sx={{
          boxShadow: 2,
          transition: "all 0.25s ease",
          "&:hover": {
            boxShadow: 4,
            transform: "scale(1.1)",
          },
          "&:active": {
            transform: "scale(0.95)",
          },
          "&:disabled": {
            opacity: 0.5,
            boxShadow: "none",
            transform: "none",
          },
        }}
      >
        <SendIcon />
      </Fab>
    </Box>
  );
};

export default ChatInput;
