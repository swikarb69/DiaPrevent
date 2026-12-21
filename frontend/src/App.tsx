import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { AssessmentDetailPage } from "./pages/AssessmentDetailPage";
import { AssessmentWizardPage } from "./pages/AssessmentWizardPage";
import { AuthPage } from "./pages/AuthPage";
import { CoachPage } from "./pages/CoachPage";
import { DashboardPage } from "./pages/DashboardPage";
import { SettingsPage } from "./pages/SettingsPage";

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, initializing } = useAuth();
  if (initializing) {
    return (
      <div className="dp-canvas flex min-h-screen items-center justify-center text-sm text-slate-600 dark:text-slate-300">
        Restoring secure session...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/auth" replace />;
  }
  return <Layout>{children}</Layout>;
}

function PublicAuthRoute() {
  const { user, initializing } = useAuth();
  if (initializing) {
    return (
      <div className="dp-canvas flex min-h-screen items-center justify-center text-sm text-slate-600 dark:text-slate-300">
        Loading DiaPrevent...
      </div>
    );
  }
  if (user) {
    return <Navigate to="/dashboard" replace />;
  }
  return <AuthPage />;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/auth" element={<PublicAuthRoute />} />
      <Route
        path="/dashboard"
        element={
          <ProtectedRoute>
            <DashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/assessment/new"
        element={
          <ProtectedRoute>
            <AssessmentWizardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/assessments/:assessmentId"
        element={
          <ProtectedRoute>
            <AssessmentDetailPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/coach"
        element={
          <ProtectedRoute>
            <CoachPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/settings"
        element={
          <ProtectedRoute>
            <SettingsPage />
          </ProtectedRoute>
        }
      />
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <BrowserRouter>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </BrowserRouter>
    </ThemeProvider>
  );
}
