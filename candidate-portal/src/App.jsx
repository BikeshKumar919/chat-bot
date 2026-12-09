import { Link, Route, Routes } from 'react-router-dom'
import JobsListPage from './pages/JobsListPage'
import JobApplyPage from './pages/JobApplyPage'

function App() {
  return (
    <div className="min-vh-100 d-flex flex-column">
      <header className="portal-navbar">
        <div className="container d-flex justify-content-between align-items-center">
          <Link to="/" className="portal-brand">
            <i className="bi bi-briefcase-fill"></i>
            <span>Careers Portal</span>
          </Link>

          <span className="badge bg-light text-dark">
            Open Positions
          </span>
        </div>
      </header>

      <main className="container py-4 flex-grow-1">
        <Routes>
          <Route path="/" element={<JobsListPage />} />
          <Route path="/jobs/:jobId" element={<JobApplyPage />} />
        </Routes>
      </main>

      <footer className="py-3 text-center text-muted small border-top bg-white">
        AI Resume Screening — Candidate Application Portal
      </footer>
    </div>
  )
}

export default App
