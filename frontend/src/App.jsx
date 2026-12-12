
import { useEffect, useState } from 'react'
import { Routes, Route } from 'react-router-dom'

import Sidebar from './components/Sidebar'

import Dashboard from './pages/Dashboard'
import Jobs from './pages/Jobs'
import Candidates from './pages/Candidates'
import ResumeUpload from './pages/ResumeUpload'
import CandidateDetails from './pages/CandidateDetails'

import { getCurrentUser } from './services/authService'
import './App.css'

function App() {
  const [session, setSession] = useState('checking')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    getCurrentUser(controller.signal)
      .then((user) => {
        if (!controller.signal.aborted) {
          setSession(user?.authenticated === true ? 'signed-in' : 'signed-out')
        }
      })
      .catch((error) => {
        if (!controller.signal.aborted) {
          setSession(error.response?.status === 401 ? 'signed-out' : 'unavailable')
        }
      })

    return () => controller.abort()
  }, [attempt])

  if (session !== 'signed-in') {
    const loginUrl = `${import.meta.env.VITE_API_BASE_URL}/auth/login`

    return (
      <main className="min-vh-100 d-flex align-items-center justify-content-center p-4">
        <section className="card shadow-sm p-4 w-100" style={{ maxWidth: '400px' }}>
          <h1 className="h4">Recruiter sign-in</h1>
          {session === 'checking' && <p className="mb-0" role="status">Checking your session…</p>}
          {session === 'signed-out' && (
            <a className="btn btn-primary mt-3" href={loginUrl}>Sign in</a>
          )}
          {session === 'unavailable' && (
            <>
              <p role="alert">The sign-in service is unavailable from this address.</p>
              <button
                type="button"
                className="btn btn-outline-primary"
                onClick={() => {
                  setSession('checking')
                  setAttempt((previous) => previous + 1)
                }}
              >
                Try again
              </button>
            </>
          )}
        </section>
      </main>
    )
  }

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
            <Route path="/upload-resumes" element={<ResumeUpload />} />
            <Route
              path="/applications/:applicationId"
              element={<CandidateDetails />}
            />
          </Routes>

        </section>

      </main>

    </div>
  )
}

export default App
