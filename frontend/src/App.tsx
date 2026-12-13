import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "@/contexts/AuthContext";
import { ThemeProvider } from "@/contexts/ThemeContext";
import { ReducedMotionProvider } from "@/contexts/ReducedMotionContext";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { AppShell } from "@/components/AppShell";
import { LoginPage } from "@/pages/LoginPage";
import { DashboardHomePage } from "@/pages/DashboardHomePage";
import { StudentOnboardingPage } from "@/pages/StudentOnboardingPage";
import { StudentsDirectoryPage } from "@/pages/StudentsDirectoryPage";
import { Student360Page } from "@/pages/Student360Page";
import { AlertCenterPage } from "@/pages/AlertCenterPage";
import { CaseDetailPage } from "@/pages/CaseDetailPage";
import { FollowupsPage } from "@/pages/FollowupsPage";
import { DataImportPage } from "@/pages/DataImportPage";
import { AnalyticsPage, EvaluationLabPage } from "@/pages/AnalyticsAndEvalPage";
import {
  AuditLogPage,
  DemoControlPage,
  RulesSettingsPage,
  UsersConsentPage,
} from "@/pages/AdminGovernancePages";
import { NotificationsPage } from "@/pages/NotificationsPage";
import { ParentConcernPublicPage } from "@/pages/ParentConcernPublicPage";
import { DesignDecisionsPage, PlatformMappingPage } from "@/pages/DesignAndPlatformPages";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, refetchOnWindowFocus: false },
  },
});

const STAFF_ROLES = ["mentor", "counsellor", "financial_aid", "hostel_warden", "admin"];
const CARE_ROLES = ["mentor", "counsellor", "financial_aid", "hostel_warden"];

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <ReducedMotionProvider>
          <AuthProvider>
            <BrowserRouter>
              <Routes>
                <Route path="/login" element={<LoginPage />} />
                <Route path="/parent-concern/:token" element={<ParentConcernPublicPage />} />

                <Route
                  path="/app"
                  element={
                    <ProtectedRoute>
                      <AppShell />
                    </ProtectedRoute>
                  }
                >
                  <Route index element={<DashboardHomePage />} />
                  <Route
                    path="onboarding"
                    element={
                      <ProtectedRoute roles={["student"]}>
                        <StudentOnboardingPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="students"
                    element={
                      <ProtectedRoute roles={STAFF_ROLES}>
                        <StudentsDirectoryPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="students/:id"
                    element={
                      <ProtectedRoute roles={STAFF_ROLES}>
                        <Student360Page />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="alerts"
                    element={
                      <ProtectedRoute roles={STAFF_ROLES}>
                        <AlertCenterPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="cases/:id"
                    element={
                      <ProtectedRoute roles={STAFF_ROLES}>
                        <CaseDetailPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="followups"
                    element={
                      <ProtectedRoute roles={CARE_ROLES}>
                        <FollowupsPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="import"
                    element={
                      <ProtectedRoute roles={["admin"]}>
                        <DataImportPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="analytics"
                    element={
                      <ProtectedRoute roles={["counsellor", "admin"]}>
                        <AnalyticsPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="evaluation"
                    element={
                      <ProtectedRoute roles={["counsellor", "admin"]}>
                        <EvaluationLabPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="rules"
                    element={
                      <ProtectedRoute roles={["admin"]}>
                        <RulesSettingsPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="users-consent"
                    element={
                      <ProtectedRoute roles={["admin"]}>
                        <UsersConsentPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="audit"
                    element={
                      <ProtectedRoute roles={["admin"]}>
                        <AuditLogPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="demo"
                    element={
                      <ProtectedRoute roles={["admin"]}>
                        <DemoControlPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route path="notifications" element={<NotificationsPage />} />
                  <Route path="design-decisions" element={<DesignDecisionsPage />} />
                  <Route
                    path="platform-mapping"
                    element={
                      <ProtectedRoute roles={["mentor", "counsellor", "admin"]}>
                        <PlatformMappingPage />
                      </ProtectedRoute>
                    }
                  />
                </Route>

                <Route path="*" element={<Navigate to="/login" replace />} />
              </Routes>
            </BrowserRouter>
          </AuthProvider>
        </ReducedMotionProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

export default App;
