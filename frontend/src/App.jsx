import { AdminUsersPage } from "./ui/pages/AdminUsersPage";
import { DocumentPage } from "./ui/pages/DocumentPage";
import { ExplorerPage } from "./ui/pages/ExplorerPage";
import { LoginPage } from "./ui/pages/LoginPage";
import { OfficesPage } from "./ui/pages/OfficesPage";
import { PetitionsPage } from "./ui/pages/PetitionsPage";
import { ReviewsPage } from "./ui/pages/ReviewsPage";
import { ReviewPage } from "./ui/pages/ReviewPage";
import { SearchPage } from "./ui/pages/SearchPage";
import { AppFrame } from "./ui/components/Navbar";
import { DialogHost } from "./ui/components/Dialog";
import { PrivateRoute } from "./core/PrivateRoute";
import { useAuth } from "./core/AuthContext";
import { Navigate, Route, Routes } from "react-router-dom";

export function App() {
  const { user } = useAuth();
  return (
    <AppFrame>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/" element={<PrivateRoute><ExplorerPage /></PrivateRoute>} />
          <Route path="/documents/:id" element={<PrivateRoute><DocumentPage /></PrivateRoute>} />
          <Route path="/petitions" element={<PrivateRoute roles={["ADMIN", "PROTOCOLADOR", "ADVOGADO", "SUPER_ADMIN"]}><PetitionsPage /></PrivateRoute>} />
          <Route path="/search" element={<PrivateRoute><SearchPage /></PrivateRoute>} />
          <Route path="/reviews" element={<PrivateRoute roles={["REVISOR", "ADMIN", "SUPER_ADMIN"]}><ReviewsPage /></PrivateRoute>} />
          <Route path="/reviews/:id" element={<PrivateRoute roles={["REVISOR", "ADMIN", "SUPER_ADMIN"]}><ReviewPage /></PrivateRoute>} />
          <Route path="/admin/users" element={<PrivateRoute roles={["ADMIN", "SUPER_ADMIN"]}><AdminUsersPage /></PrivateRoute>} />
          <Route path="/admin/offices" element={<PrivateRoute roles={["SUPER_ADMIN"]}><OfficesPage /></PrivateRoute>} />
          <Route path="*" element={<Navigate to={user ? "/" : "/login"} replace />} />
        </Routes>
        <DialogHost />
    </AppFrame>
  );
}
