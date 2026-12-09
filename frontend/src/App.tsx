import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Shell from "./components/Shell";
import Login from "./pages/Login";
import Overview from "./pages/Overview";
import TaskList from "./pages/TaskList";
import Projects from "./pages/Projects";
import ProjectPage from "./pages/ProjectPage";
import Alerts from "./pages/Alerts";

export default function App() {
  const { user, loading } = useAuth();

  if (loading) return <div className="boot" aria-busy="true" />;
  if (!user) return <Login />;

  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<Overview />} />
        <Route path="tasks" element={<TaskList mode="all" />} />
        <Route path="mine" element={<TaskList mode="mine" />} />
        <Route path="projects" element={<Projects />} />
        <Route path="projects/:id" element={<ProjectPage />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
