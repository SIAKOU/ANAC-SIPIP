import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context';
import { authService } from '../services/auth';
import { LockOutlined, Google, Apple } from '@mui/icons-material';
import { 
  Box, Paper, Typography, TextField, Button, CircularProgress, Alert, Divider 
} from '@mui/material';

const Login = () => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const { login } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');

    try {
      const tokenData = await authService.login(username, password);
      authService.setAuthToken(tokenData.access_token);
      await login(username, password);
      navigate('/dashboard');
    } catch (err) {
      setError(err.message || 'Échec de la connexion');
    } finally {
      setLoading(false);
    }
  };

  const handleSocialLogin = async (provider) => {
    setLoading(true);
    setError('');
    try {
      const tokenData = await authService.socialLogin(provider);
      authService.setAuthToken(tokenData.access_token);
      await login(tokenData.user);
      navigate('/dashboard');
    } catch (err) {
      setError(`Échec de la connexion avec ${provider}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Box 
      sx={{
        minHeight: '100vh',
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        background: 'linear-gradient(135deg, #1976d2 0%, #42a5f5 100%)',
        p: 2
      }}
    >
      <Paper elevation={8} sx={{ p: 4, maxWidth: 400, width: '100%', borderRadius: 3 }}>
        <Box textAlign="center" mb={3}>
          <LockOutlined sx={{ fontSize: 50, color: 'primary.main', mb: 1 }} />
          <Typography variant="h5" component="h1" gutterBottom fontWeight="bold">
            Système de Supervision Vidéo
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Connectez-vous pour continuer
          </Typography>
        </Box>

        {error && (
          <Alert severity="error" sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}

        <form onSubmit={handleSubmit}>
          <TextField
            fullWidth
            label="Nom d’utilisateur"
            id="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
            disabled={loading}
            margin="normal"
            variant="outlined"
          />
          <TextField
            fullWidth
            label="Mot de passe"
            type="password"
            id="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            disabled={loading}
            margin="normal"
            variant="outlined"
          />
          <Button
            type="submit"
            fullWidth
            variant="contained"
            color="primary"
            size="large"
            disabled={loading}
            sx={{ mt: 3, py: 1.5 }}
            endIcon={loading ? <CircularProgress size={20} color="inherit" /> : null}
          >
            {loading ? 'Connexion...' : 'Se connecter'}
          </Button>
        </form>

        {/* Séparation */}
        <Box display="flex" alignItems="center" my={3}>
          <Divider sx={{ flexGrow: 1 }} />
          <Typography variant="body2" sx={{ mx: 1, color: 'text.secondary' }}>
            OU
          </Typography>
          <Divider sx={{ flexGrow: 1 }} />
        </Box>

        {/* Connexion sociale */}
        <Box display="flex" flexDirection="column" gap={2}>
          <Button
            variant="outlined"
            fullWidth
            startIcon={<Google />}
            onClick={() => handleSocialLogin('google')}
            disabled={loading}
          >
            Se connecter avec Google
          </Button>
          <Button
            variant="outlined"
            fullWidth
            onClick={() => handleSocialLogin('microsoft')}
            disabled={loading}
          >
            Se connecter avec Microsoft
          </Button>
          <Button
            variant="outlined"
            fullWidth
            startIcon={<Apple />}
            onClick={() => handleSocialLogin('apple')}
            disabled={loading}
          >
            Se connecter avec Apple
          </Button>
        </Box>
      </Paper>
    </Box>
  );
};

export default Login;