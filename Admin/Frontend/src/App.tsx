import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { Box, Layers } from 'lucide-react'
import { api, ApiError, type User } from './api'
import AdminDashboard from './AdminDashboard'
const appName = import.meta.env.VITE_APP_NAME || 'Project Administration'
function Brand({ light = false }: { light?: boolean }) {
  return (
    <div className={`brand ${light ? 'brand-light' : ''}`}>
      <span className="brand-icon">
        <Layers size={21} />
      </span>
      {appName}
    </div>
  )
}

function Login({ onLogin }: { onLogin: (user: User) => void }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const navigate = useNavigate()
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      const user = await api<User>('/admin/auth/login', {
        method: 'POST',
        body: JSON.stringify(Object.fromEntries(data)),
      })
      onLogin(user)
      navigate('/', { replace: true })
    } catch (error) {
      setError((error as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <main className="login-layout">
      <section className="intro-panel">
        <Brand light />
        <div className="intro-copy">
          <span className="eyebrow">A PLACE TO BEGIN</span>
          <h1>
            Your next idea.
            <br />A fresh start.
          </h1>
          <p>
            A little structure. A lot of possibility.
            <br />
            Welcome to your new workspace.
          </p>
        </div>
        <div className="abstract-art" aria-hidden="true">
          <div className="art-square square-one" />
          <div className="art-square square-two" />
          <div className="art-square square-three">
            <Layers size={56} strokeWidth={1} />
          </div>
          <span className="art-dot" />
        </div>
        <span className="intro-footer">Built for what comes next.</span>
      </section>
      <section className="login-panel">
        <span className="top-note">YOUR WORKSPACE, READY WHEN YOU ARE</span>
        <div className="login-form-wrap">
          <div className="small-icon">
            <Box size={24} />
          </div>
          <h2>Admin sign in</h2>
          <p className="muted">Manage your workspace and user access.</p>
          <form onSubmit={submit}>
            <label htmlFor="email">Username or email</label>
            <input
              id="email"
              name="email"
              type="text"
              autoComplete="username"
              placeholder="admin or you@example.com"
              required
              maxLength={254}
              disabled={busy}
            />
            <label htmlFor="password">Password</label>
            <input
              id="password"
              name="password"
              type="password"
              autoComplete="current-password"
              placeholder="Enter your password"
              required
              maxLength={128}
              disabled={busy}
            />
            {error && (
              <div className="error" role="alert">
                {error}
              </div>
            )}
            <button className="primary" disabled={busy}>
              {busy ? 'Signing in…' : 'Sign in'}
            </button>
          </form>
          <p className="login-help">
            Need access? Contact your workspace administrator.
          </p>
        </div>
        <footer className="login-footer">
          {appName} <span>A space for your next chapter.</span>
        </footer>
      </section>
    </main>
  )
}

export default function App() {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const logout = useCallback(() => setUser(null), [])
  const checkSession = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      setUser(await api<User>('/admin/auth/me'))
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 401))
        setError((error as Error).message)
    } finally {
      setLoading(false)
    }
  }, [])
  useEffect(() => {
    document.title = appName
    void checkSession()
  }, [checkSession])
  if (loading)
    return (
      <main className="center-state" role="status">
        <Brand />
        <p>Opening your workspace…</p>
      </main>
    )
  if (error)
    return (
      <main className="center-state">
        <Brand />
        <p role="alert">{error}</p>
        <button className="primary" onClick={checkSession}>
          Try again
        </button>
      </main>
    )
  const home = '/'
  const login = '/login'
  return (
    <Routes>
      <Route
        path={login}
        element={
          user ? <Navigate to={home} replace /> : <Login onLogin={setUser} />
        }
      />
      <Route
        path={home}
        element={
          user ? (
            <AdminDashboard user={user} onLogout={logout} />
          ) : (
            <Navigate to={login} replace />
          )
        }
      />
      <Route path="*" element={<Navigate to={home} replace />} />
    </Routes>
  )
}
