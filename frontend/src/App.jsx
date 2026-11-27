import { Navigate, Route, Routes } from "react-router-dom";
import Caregiver from "./pages/Caregiver";
import Patient from "./pages/Patient";
import TestLab from "./pages/TestLab";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Patient />} />
      <Route path="/caregiver" element={<Caregiver />} />
      <Route path="/test" element={<TestLab />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
