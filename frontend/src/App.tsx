import { BrowserRouter, Navigate, Outlet, Route, Routes } from 'react-router-dom';
import { ConsumerLayout } from './components/ConsumerLayout';
import { Footer } from './components/Footer';
import { Navbar } from './components/Navbar';
import { ProtectedRoute } from './components/ProtectedRoute';
import { AuthProvider } from './context/AuthContext';
import { AlertsAndFaults } from './pages/AlertsAndFaults';
import { ApplianceManagement } from './pages/ApplianceManagement';
import { ChannelManagement } from './pages/ChannelManagement';
import { CustomerDashboard } from './pages/CustomerDashboard';
import { DeviceManagement } from './pages/DeviceManagement';
import { EnergyAnalytics } from './pages/EnergyAnalytics';
import { Home } from './pages/Home';
import { IndustryDashboard } from './pages/IndustryDashboard';
import { LiveMonitoring } from './pages/LiveMonitoring';
import { Login } from './pages/Login';
import { ProfileSettings } from './pages/ProfileSettings';
import { Register } from './pages/Register';

function PublicShell() {
  return (
    <div className="app-shell">
      <Navbar />
      <main className="main-content">
        <Outlet />
      </main>
      <Footer />
    </div>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route element={<PublicShell />}>
            <Route path="/" element={<Home />} />
            <Route path="/register" element={<Register />} />
            <Route path="/login" element={<Login />} />
            <Route
              path="/industry/dashboard"
              element={
                <ProtectedRoute allowedRole="industry">
                  <IndustryDashboard />
                </ProtectedRoute>
              }
            />
          </Route>

          <Route
            path="/customer"
            element={
              <ProtectedRoute allowedRole="customer">
                <ConsumerLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<Navigate to="dashboard" replace />} />
            <Route path="dashboard" element={<CustomerDashboard />} />
            <Route path="live" element={<LiveMonitoring />} />
            <Route path="devices" element={<DeviceManagement />} />
            <Route path="channels" element={<ChannelManagement />} />
            <Route path="appliances" element={<ApplianceManagement />} />
            <Route path="analytics" element={<EnergyAnalytics />} />
            <Route path="alerts" element={<AlertsAndFaults />} />
            <Route path="profile" element={<ProfileSettings />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
