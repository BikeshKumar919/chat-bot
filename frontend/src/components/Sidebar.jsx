
import { NavLink } from 'react-router-dom'

function Sidebar() {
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
      </nav>
    </aside>
  )
}

export default Sidebar
