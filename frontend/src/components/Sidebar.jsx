
import { NavLink } from "react-router-dom";
import { useState } from "react";
import { logout } from "../services/authService";

function Sidebar() {
  const [loggingOut, setLoggingOut] = useState(false);

const handleLogout = async () => {
  try {
    setLoggingOut(true);

    const result = await logout();

    // Clear local CSRF token inside authService.js
    window.location.replace(
      result.cognito_logout_url || `${import.meta.env.VITE_API_BASE_URL}/auth/login`
    );

  } catch (error) {
    console.error("Logout failed:", error);
    console.error("Response:", error.response?.data);

    alert("Unable to logout. Please try again.");
    setLoggingOut(false);
  }
};

  return (
    <aside className="sidebar">
      <div className="brand">
        <i className="bi bi-cpu"></i>
        <span>AI Resume Screening</span>
      </div>

      <div className="menu-title">MAIN MENU</div>

      <nav>
        <NavLink to="/" end className="menu-item">
          <i className="bi bi-grid"></i>
          Dashboard
        </NavLink>

        <NavLink to="/jobs" className="menu-item">
          <i className="bi bi-briefcase"></i>
          Jobs
        </NavLink>

        <NavLink to="/candidates" className="menu-item">
          <i className="bi bi-people"></i>
          Candidates
        </NavLink>

        <NavLink to="/upload-resumes" className="menu-item">
          <i className="bi bi-cloud-upload"></i>
          Upload Resumes
        </NavLink>

        <button
          type="button"
          className="menu-item logout-item"
          onClick={handleLogout}
          disabled={loggingOut}
        >
          <i className="bi bi-box-arrow-right"></i>
          {loggingOut ? "Logging out..." : "Logout"}
        </button>
      </nav>
    </aside>
  );
}

export default Sidebar;
