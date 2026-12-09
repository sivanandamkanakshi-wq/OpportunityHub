import { useEffect } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { SiteLayout } from "./components/SiteLayout.jsx";
import { HomePage, AboutPage, ContactPage, StudentLoginPage, StudentRegistrationPage, AdminLoginPage } from "./pages/PublicPages.jsx";
import StudentDashboard from "./pages/StudentDashboard.jsx";
import AdminDashboard from "./pages/AdminDashboard.jsx";

export default function App() {
  const { pathname } = useLocation();

  useEffect(() => {
    const titles = {
      "/": "OpportunityHub: Internships, jobs, workshops and hackathons",
      "/index.html": "OpportunityHub: Internships, jobs, workshops and hackathons",
      "/about": "About OpportunityHub",
      "/about.html": "About OpportunityHub",
      "/contact": "Contact us: OpportunityHub",
      "/contact.html": "Contact us: OpportunityHub",
      "/student/login": "Student login: OpportunityHub",
      "/student-login.html": "Student login: OpportunityHub",
      "/student/register": "Student registration: OpportunityHub",
      "/student-registration.html": "Student registration: OpportunityHub",
      "/student/dashboard": "Student dashboard: OpportunityHub",
      "/student-dashboard.html": "Student dashboard: OpportunityHub",
      "/admin/login": "Admin login: OpportunityHub",
      "/admin-login.html": "Admin login: OpportunityHub",
      "/admin/dashboard": "Admin dashboard: OpportunityHub",
      "/admin-dashboard.html": "Admin dashboard: OpportunityHub"
    };
    document.title = titles[pathname] || "OpportunityHub";
  }, [pathname]);

  return (
    <Routes>
      <Route element={<SiteLayout />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/index.html" element={<HomePage />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="/about.html" element={<AboutPage />} />
        <Route path="/contact" element={<ContactPage />} />
        <Route path="/contact.html" element={<ContactPage />} />
        <Route path="/student/login" element={<StudentLoginPage />} />
        <Route path="/student-login.html" element={<StudentLoginPage />} />
        <Route path="/student/register" element={<StudentRegistrationPage />} />
        <Route path="/student-registration.html" element={<StudentRegistrationPage />} />
        <Route path="/admin/login" element={<AdminLoginPage />} />
        <Route path="/admin-login.html" element={<AdminLoginPage />} />
      </Route>
      <Route path="/student/dashboard" element={<StudentDashboard />} />
      <Route path="/student-dashboard.html" element={<StudentDashboard />} />
      <Route path="/admin/dashboard" element={<AdminDashboard />} />
      <Route path="/admin-dashboard.html" element={<AdminDashboard />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
