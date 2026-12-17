import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AppLayout } from "@/components/layout/AppLayout";
import { AuthProvider } from "@/features/auth/AuthContext";
import { LoginPage } from "@/features/auth/LoginPage";
import { ProtectedRoute } from "@/features/auth/ProtectedRoute";
import { ThemeProvider } from "@/features/theme/ThemeContext";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { CommercialPage } from "@/features/commercial/CommercialPage";
import { CopilotPage } from "@/features/copilot/CopilotPage";
import { KnowledgeHubPage } from "@/features/knowledge/KnowledgeHubPage";
import { SettingsPage } from "@/features/pages/SettingsPage";
import { ProcessExcellencePage } from "@/features/process/ProcessExcellencePage";
import { ProjectFormPage } from "@/features/projects/ProjectFormPage";
import { ProjectOverview } from "@/features/projects/ProjectOverview";
import { ProjectsPage } from "@/features/projects/ProjectsPage";
import { ProjectWorkspace } from "@/features/projects/ProjectWorkspace";
import { ReportsPage } from "@/features/reports/ReportsPage";
import { TasksRaidPage } from "@/features/tasks/TasksRaidPage";
import { DataUploadPage } from "@/features/uploads/DataUploadPage";

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route element={<ProtectedRoute />}>
              <Route element={<AppLayout />}>
                <Route path="/" element={<Navigate to="/dashboard" replace />} />
                <Route path="/dashboard" element={<DashboardPage />} />
                <Route path="/projects" element={<ProjectsPage />} />
                <Route path="/projects/new" element={<ProjectFormPage />} />
                <Route
                  path="/projects/:projectId/edit"
                  element={<ProjectFormPage />}
                />
                <Route path="/projects/:projectId" element={<ProjectWorkspace />}>
                  <Route index element={<ProjectOverview />} />
                  <Route path="tasks-raid" element={<TasksRaidPage />} />
                  <Route
                    path="process-excellence"
                    element={<ProcessExcellencePage />}
                  />
                  <Route path="po-invoices" element={<CommercialPage />} />
                  <Route path="reports" element={<ReportsPage />} />
                  <Route path="data-upload" element={<DataUploadPage />} />
                  <Route path="knowledge-hub" element={<KnowledgeHubPage />} />
                  <Route path="copilot" element={<CopilotPage />} />
                </Route>
                <Route path="/tasks-raid" element={<TasksRaidPage />} />
                <Route
                  path="/process-excellence"
                  element={<ProcessExcellencePage />}
                />
                <Route path="/po-invoices" element={<CommercialPage />} />
                <Route path="/reports" element={<ReportsPage />} />
                <Route path="/data-upload" element={<DataUploadPage />} />
                <Route path="/knowledge-hub" element={<KnowledgeHubPage />} />
                <Route path="/copilot" element={<CopilotPage />} />
                <Route path="/settings" element={<SettingsPage />} />
              </Route>
            </Route>
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}
