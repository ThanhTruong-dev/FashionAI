import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";

// Demo navigation only. Backend authorization must be enforced independently.
export default function RequireRole({ role, children }) {
  const { session } = useAuth();
  const location = useLocation();

  if (!session) {
    return <Navigate to="/login" replace state={{ from: `${location.pathname}${location.search}${location.hash}` }} />;
  }

  if (String(session.role || "").trim().toLowerCase() !== role) {
    return <Navigate to="/" replace />;
  }

  return children;
}
