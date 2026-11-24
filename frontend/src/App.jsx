import { Routes, Route } from 'react-router-dom'

import Sidebar from './components/Sidebar'

import Dashboard from './pages/Dashboard'
import Jobs from './pages/Jobs'
import Candidates from './pages/Candidates'

import './App.css'

function App() {
  return (
    <div className="app-container">

      <Sidebar />

      <main className="main-content">

        <header className="topbar">
          <h5>AI Resume Screening</h5>
          <span className="text-muted">
            Recruiter Portal
          </span>
        </header>

        <section className="dashboard-content">

          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/jobs" element={<Jobs />} />
            <Route path="/candidates" element={<Candidates />} />
          </Routes>

        </section>

      </main>

    </div>
  )
}

export default App