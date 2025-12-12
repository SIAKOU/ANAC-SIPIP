import React, { useRef, useEffect, useCallback } from "react";
import {
  Card,
  CardContent,
  Typography,
  Box,
  IconButton,
} from "@mui/material";
import { PlayArrow, Pause, Fullscreen, VolumeUp } from "@mui/icons-material";

const CameraPlayer = ({ camera, isPlaying, onPlay, onPause, onFullscreen }) => {
  const imgRef = useRef(null);
  const intervalRef = useRef(null);

  // Function to fetch and display camera frames
  const fetchCameraFrame = useCallback(async () => {
    if (!camera?.camera_id || !isPlaying) return;
    
    try {
      // Fetch frame from our API endpoint
      const response = await fetch(`http://localhost:8000/api/v1/streams/${camera.camera_id}/frame`);
      if (response.ok) {
        const blob = await response.blob();
        const imageUrl = URL.createObjectURL(blob);
        
        // Update the image source
        if (imgRef.current) {
          imgRef.current.src = imageUrl;
          // Clean up the object URL after use
          setTimeout(() => URL.revokeObjectURL(imageUrl), 5000);
        }
      }
    } catch (error) {
      console.error("Erreur lors de la récupération de l'image:", error);
    }
  }, [camera?.camera_id, isPlaying]);

  // Start/stop frame fetching
  useEffect(() => {
    if (isPlaying) {
      // Fetch frame immediately
      fetchCameraFrame();
      
      // Set up interval to fetch frames periodically
      intervalRef.current = setInterval(fetchCameraFrame, 500); // 2 FPS
    } else {
      // Clear interval when paused
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    }

    // Cleanup on unmount
    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
      }
    };
  }, [isPlaying, fetchCameraFrame]);

  // Gestion du Fullscreen natif
  const handleFullscreen = useCallback(() => {
    if (imgRef.current) {
      if (imgRef.current.requestFullscreen) {
        imgRef.current.requestFullscreen();
      }
      onFullscreen && onFullscreen();
    }
  }, [onFullscreen]);

  return (
    <Card
      sx={{
        borderRadius: 3,
        overflow: "hidden",
        boxShadow: "0 4px 20px rgba(0,0,0,0.1)",
      }}
    >
      <CardContent sx={{ pb: 0 }}>
        <Typography variant="h6" component="h3" sx={{ fontWeight: 600 }}>
          {camera?.name || "Camera inconnue"}
        </Typography>
      </CardContent>

      <Box position="relative" sx={{ backgroundColor: "#000" }}>
        {/* Using img tag instead of video for API-served frames */}
        <img
          ref={imgRef}
          alt={`Flux de ${camera?.name || "la caméra"}`}
          style={{
            width: "100%",
            height: "auto",
            backgroundColor: "#000",
            display: camera ? "block" : "none",
          }}
          onError={() => {
            console.error("Erreur de chargement de l'image");
          }}
        />
        
        {!camera && (
          <Box
            height={350}
            display="flex"
            alignItems="center"
            justifyContent="center"
            bgcolor="grey.200"
          >
            <Typography variant="body1" color="textSecondary">
              Flux caméra non disponible
            </Typography>
          </Box>
        )}

        {/* Overlay des contrôles */}
        <Box
          position="absolute"
          bottom={10}
          left={10}
          right={10}
          display="flex"
          justifyContent="space-between"
          alignItems="center"
          sx={{
            background: "rgba(0, 0, 0, 0.45)",
            backdropFilter: "blur(6px)",
            p: 1,
            borderRadius: 2,
          }}
        >
          {/* Play / Pause */}
          <IconButton
            color="primary"
            onClick={isPlaying ? onPause : onPlay}
            sx={{ color: "#fff" }}
          >
            {isPlaying ? <Pause /> : <PlayArrow />}
          </IconButton>

          {/* Volume + Fullscreen */}
          <Box display="flex" gap={1}>
            <IconButton sx={{ color: "#fff" }}>
              <VolumeUp />
            </IconButton>

            <IconButton sx={{ color: "#fff" }} onClick={handleFullscreen}>
              <Fullscreen />
            </IconButton>
          </Box>
        </Box>
      </Box>
    </Card>
  );
};

export default CameraPlayer;