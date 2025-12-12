import React, {
  useState,
  useRef,
  useEffect,
  useCallback
} from "react";

import {
  Box,
  Paper,
  Typography,
  CircularProgress,
  Fab,
  Tooltip,
  Fade
} from "@mui/material";

import {
  SmartToy,
  Refresh as RefreshIcon,
  History as HistoryIcon
} from "@mui/icons-material";

import ChatMessage from "./ChatMessage";
import ChatInput from "./ChatInput";
import ChatHistory from "./ChatHistory";
import { useChatBot } from "../../hooks/useChatBot";

const ChatBot = () => {
  const [messages, setMessages] = useState([]);
  const [inputValue, setInputValue] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [conversationHistory, setConversationHistory] = useState([]);
  const messagesEndRef = useRef(null);

  const { sendMessage, getConversationHistory } = useChatBot();

  /** -----------------------------------------------
   * Smooth scroll to bottom
   * ----------------------------------------------- */
  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  /** -----------------------------------------------
   * Load conversation history (Optimized)
   * ----------------------------------------------- */
  const loadConversationHistory = useCallback(async () => {
    try {
      await new Promise((res) => setTimeout(res, 120)); // anti-spam calls
      const history = await getConversationHistory();
      setConversationHistory(history || []);
    } catch (error) {
      console.error("Error loading conversation history:", error);
    }
  }, [getConversationHistory]);

  /** -----------------------------------------------
   * Initial setup: Welcome message & history
   * ----------------------------------------------- */
  useEffect(() => {
    setMessages([
      {
        id: 1,
        text: "👋 Bonjour ! Je suis votre assistant de supervision vidéo. Comment puis-je vous aider aujourd'hui ?",
        sender: "bot",
        timestamp: new Date()
      }
    ]);

    loadConversationHistory();
  }, [loadConversationHistory]);

  /** -----------------------------------------------
   * Reload history when toggled
   * ----------------------------------------------- */
  useEffect(() => {
    if (showHistory) loadConversationHistory();
  }, [showHistory, loadConversationHistory]);

  /** -----------------------------------------------
   * Send Message
   * ----------------------------------------------- */
  const handleSend = async () => {
    if (!inputValue.trim()) return;

    const userMessage = {
      id: Date.now(),
      text: inputValue,
      sender: "user",
      timestamp: new Date()
    };

    setMessages((prev) => [...prev, userMessage]);
    setInputValue("");
    setIsLoading(true);

    try {
      const response = await sendMessage(inputValue);

      const botMessage = {
        id: Date.now() + 1,
        text:
          response.response ||
          "Je ne suis pas sûr de comprendre. Pouvez-vous reformuler ?",
        sender: "bot",
        timestamp: new Date()
      };

      setMessages((prev) => [...prev, botMessage]);

      if (showHistory) loadConversationHistory();
    } catch (error) {
      console.error("Chatbot error:", error);

      setMessages((prev) => [
        ...prev,
        {
          id: Date.now(),
          text:
            "❗ Désolé, un problème est survenu. Veuillez réessayer dans un instant.",
          sender: "bot",
          timestamp: new Date()
        }
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  /** -----------------------------------------------
   * Send message with Enter
   * ----------------------------------------------- */
  const handleKeyPress = (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      handleSend();
    }
  };

  /** -----------------------------------------------
   * Clear Chat
   * ----------------------------------------------- */
  const handleClearChat = () => {
    setMessages([
      {
        id: Date.now(),
        text: "🧹 Discussion effacée. Comment puis-je vous aider maintenant ?",
        sender: "bot",
        timestamp: new Date()
      }
    ]);
  };

  const handleSelectConversation = (conversation) => {
    console.log("Selected conversation:", conversation);
    setShowHistory(false);
  };

  return (
    <Paper
      elevation={4}
      sx={{
        height: "100%",
        display: "flex",
        flexDirection: "column",
        borderRadius: 4,
        overflow: "hidden",
        backgroundColor: "#ffffff"
      }}
    >
      {/* ---------------------- HEADER ---------------------- */}
      <Box
        p={2}
        display="flex"
        alignItems="center"
        justifyContent="space-between"
        sx={{
          background: "linear-gradient(135deg, #1976d2, #004ba0)",
          color: "white",
          boxShadow: 2
        }}
      >
        <Box display="flex" alignItems="center">
          <SmartToy sx={{ mr: 1 }} />
          <Typography variant="h6" fontWeight="bold">
            Assistant de Supervision Vidéo
          </Typography>
        </Box>

        <Box>
          <Tooltip title="Historique des conversations">
            <Fab
              size="small"
              sx={{
                bgcolor: "rgba(255,255,255,0.2)",
                color: "white",
                mr: 1,
                transition: "0.3s",
                "&:hover": { bgcolor: "rgba(255,255,255,0.35)" }
              }}
              onClick={() => setShowHistory((prev) => !prev)}
            >
              <HistoryIcon />
            </Fab>
          </Tooltip>

          <Tooltip title="Effacer la discussion">
            <Fab
              size="small"
              sx={{
                bgcolor: "rgba(255,255,255,0.2)",
                color: "white",
                transition: "0.3s",
                "&:hover": { bgcolor: "rgba(255,255,255,0.35)" }
              }}
              onClick={handleClearChat}
            >
              <RefreshIcon />
            </Fab>
          </Tooltip>
        </Box>
      </Box>

      {/* ---------------------- MAIN BODY ---------------------- */}
      <Box flex={1} display="flex" overflow="hidden">
        {showHistory && (
          <Fade in={showHistory}>
            <Box
              width={{ xs: "100%", sm: 300 }}
              borderRight={1}
              borderColor="divider"
              sx={{
                bgcolor: "#f5f7fa",
                overflowY: "auto",
                boxShadow: 1
              }}
            >
              <ChatHistory
                history={conversationHistory}
                onSelectConversation={handleSelectConversation}
              />
            </Box>
          </Fade>
        )}

        {/* Chat Zone */}
        <Box flex={1} display="flex" flexDirection="column">
          <Box
            flex={1}
            overflow="auto"
            p={2}
            sx={{
              bgcolor: "#f9fafb",
              backgroundImage:
                "radial-gradient(#d6d6d6 1px, transparent 1px)",
              backgroundSize: "18px 18px"
            }}
          >
            <Box maxWidth="800px" mx="auto">
              {messages.map((msg) => (
                <ChatMessage key={msg.id} message={msg} />
              ))}

              {/* Elegant loading bubble */}
              {isLoading && (
                <Fade in={isLoading}>
                  <Box
                    display="flex"
                    alignItems="center"
                    p={2}
                    sx={{
                      bgcolor: "white",
                      borderRadius: 4,
                      borderBottomLeftRadius: 1,
                      maxWidth: "80%",
                      mb: 2,
                      boxShadow: 2
                    }}
                  >
                    <CircularProgress size={20} sx={{ mr: 2 }} />
                    <Typography fontSize={14}>Analyse en cours…</Typography>
                  </Box>
                </Fade>
              )}

              <div ref={messagesEndRef} />
            </Box>
          </Box>

          {/* Input Area */}
          <Box
            p={2}
            borderTop={1}
            borderColor="divider"
            sx={{ bgcolor: "white" }}
          >
            <ChatInput
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onSend={handleSend}
              onKeyDown={handleKeyPress}
              disabled={isLoading}
            />
          </Box>
        </Box>
      </Box>
    </Paper>
  );
};

export default ChatBot;
