import React from 'react';
import { 
  BrowserRouter as Router, 
  Routes, 
  Route
} from 'react-router-dom';
import { ThemeProvider, createTheme } from '@mui/material/styles';
import CssBaseline from '@mui/material/CssBaseline';

// Layout components
import Header from './components/layout/Header';
import Sidebar from './components/layout/Sidebar';
import Footer from './components/layout/Footer';

// Page components
import Dashboard from './pages/Dashboard';
import CamerasList from './pages/Cameras/CamerasList';
import CameraDetail from './pages/Cameras/CameraDetail';
import AlertsList from './pages/Alerts/AlertsList';
import ParkingOverview from './pages/Parking/ParkingOverview';
import DetectionOverview from './pages/Detection/DetectionOverview';
import SystemOverview from './pages/System/SystemOverview';
import ReportsOverview from './pages/Reports/ReportsOverview';
import ChatBotPage from './pages/ChatBotPage';
import Login from './pages/Login';

// Context providers
import { AuthProvider, AlertProvider } from './context';

const theme = createTheme({
  palette: {
    primary: {
      main: '#1976d2',
    },
    secondary: {
      main: '#dc004e',
    },
    background: {
      default: '#f5f7fa',
    },
  },
  typography: {
    fontFamily: [
      'Roboto',
      'Helvetica',
      'Arial',
      'sans-serif',
    ].join(','),
  },
  components: {
    MuiCard: {
      styleOverrides: {
        root: {
          borderRadius: 8,
          boxShadow: '0 2px 10px rgba(0, 0, 0, 0.1)',
        },
      },
    },
  },
});

function App() {
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <AuthProvider>
        <AlertProvider>
          <Router 
            future={{
              v7_startTransition: true,
              v7_relativeSplatPath: true
            }}
          >
            <div className="app">
              <Header />
              <div className="main-container">
                <Sidebar />
                <main className="content">
                  <Routes>
                    <Route path="/" element={<Dashboard />} />
                    <Route path="/login" element={<Login />} />
                    <Route path="/dashboard" element={<Dashboard />} />
                    <Route path="/cameras" element={<CamerasList />} />
                    <Route path="/cameras/:id" element={<CameraDetail />} />
                    <Route path="/alerts" element={<AlertsList />} />
                    <Route path="/parking" element={<ParkingOverview />} />
                    <Route path="/detection" element={<DetectionOverview />} />
                    <Route path="/system" element={<SystemOverview />} />
                    <Route path="/reports" element={<ReportsOverview />} />
                    <Route path="/chatbot" element={<ChatBotPage />} />
                  </Routes>
                </main>
              </div>
              <Footer />
            </div>
          </Router>
        </AlertProvider>
      </AuthProvider>
    </ThemeProvider>
  );
}

export default App;