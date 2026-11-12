import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";

// Demo navigation only. Backend authorization must be enforced independently.
export default function RequireRole({ role, children }) {
  const { session } = useAuth();
  const location = useLocation();

  if (!session) {
    return <Navigate to="/login" replace state={{ from: `${location.pathname}${location.search}${location.hash}` }} />;
  }

  const currentRole = String(session.role || "").trim().toLowerCase();
  const targetRole = String(role || "").trim().toLowerCase();
  const matches = targetRole === "admin"
    ? (currentRole === "admin" || currentRole === "administrator")
    : currentRole === targetRole;

  if (!matches) {
    return <Navigate to="/" replace />;
  }

  return children;
}
