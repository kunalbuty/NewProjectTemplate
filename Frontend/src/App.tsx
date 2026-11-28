import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import {
  ArrowUpRight,
  Box,
  Check,
  ChevronRight,
  LayoutDashboard,
  Layers,
  LogOut,
  Plus,
  Sparkles,
} from 'lucide-react'
import { api, ApiError, type Dashboard, type User } from './api'

const appName = import.meta.env.VITE_APP_NAME || 'Project Starter'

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
  const [signup, setSignup] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const navigate = useNavigate()
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    if (signup && data.get('password') !== data.get('confirm_password')) {
      setError('Passwords do not match.')
      return
    }
    data.delete('confirm_password')
    setBusy(true)
    setError('')
    try {
      const user = await api<User>(signup ? '/auth/signup' : '/auth/login', {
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
          <h2>{signup ? 'Create your account' : 'Welcome back'}</h2>
          <p className="muted">
            {signup
              ? 'Sign up to start your workspace.'
              : 'Sign in to your account to get started.'}
          </p>
          <form onSubmit={submit} key={signup ? 'signup' : 'login'}>
            {signup && (
              <>
                <label htmlFor="display_name">Display name</label>
                <input
                  id="display_name"
                  name="display_name"
                  autoComplete="name"
                  required
                  maxLength={100}
                  pattern=".*\S.*"
                  disabled={busy}
                />
              </>
            )}
            <label htmlFor="email">Email address</label>
            <input
              id="email"
              name="email"
              type="email"
              autoComplete="username"
              placeholder="you@example.com"
              required
              maxLength={254}
              disabled={busy}
            />
            <label htmlFor="password">Password</label>
            <input
              id="password"
              name="password"
              type="password"
              autoComplete={signup ? 'new-password' : 'current-password'}
              placeholder="Enter your password"
              required
              maxLength={128}
              disabled={busy}
            />
            {signup && (
              <>
                <label htmlFor="confirm_password">Confirm password</label>
                <input
                  id="confirm_password"
                  name="confirm_password"
                  type="password"
                  autoComplete="new-password"
                  required
                  maxLength={128}
                  disabled={busy}
                />
              </>
            )}
            {error && (
              <div className="error" role="alert">
                {error}
              </div>
            )}
            <button className="primary" disabled={busy}>
              {busy
                ? signup
                  ? 'Creating account…'
                  : 'Signing in…'
                : signup
                  ? 'Create account'
                  : 'Sign in'}
            </button>
          </form>
          <p className="login-help">
            {signup ? 'Already have an account? ' : 'New here? '}
            <button
              type="button"
              className="text-button"
              disabled={busy}
              onClick={() => {
                setSignup(!signup)
                setError('')
              }}
            >
              {signup ? 'Sign in' : 'Sign up'}
            </button>
          </p>
        </div>
        <footer className="login-footer">
          {appName} <span>A space for your next chapter.</span>
        </footer>
      </section>
    </main>
  )
}

function Workspace({ user, onLogout }: { user: User; onLogout: () => void }) {
  const [data, setData] = useState<Dashboard | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const load = useCallback(async () => {
    setError('')
    setLoading(true)
    try {
      setData(await api<Dashboard>('/content'))
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) onLogout()
      else setError((error as Error).message)
    } finally {
      setLoading(false)
    }
  }, [onLogout])
  useEffect(() => {
    void load()
  }, [load])
  async function logout() {
    setBusy(true)
    try {
      await api('/auth/logout', { method: 'POST' })
      onLogout()
    } catch (error) {
      setError((error as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="workspace">
      <aside className="sidebar">
        <Brand />
        <div className="nav-label">WORKSPACE</div>
        <a className="nav-item active" href="/" aria-current="page">
          <LayoutDashboard size={18} /> Overview
        </a>
        <div className="sidebar-bottom">
          <div className="avatar">
            {user.display_name.slice(0, 1).toUpperCase()}
          </div>
          <div className="account">
            <strong>{user.display_name}</strong>
            <span>{user.email}</span>
          </div>
          <button
            className="icon-button"
            onClick={logout}
            disabled={busy}
            aria-label="Sign out"
            title="Sign out"
          >
            <LogOut size={18} />
          </button>
        </div>
      </aside>
      <div className="main-area">
        <header className="topbar">
          <span>
            Workspace <ChevronRight size={14} /> <strong>Overview</strong>
          </span>
          <span className="workspace-label">PERSONAL WORKSPACE</span>
        </header>
        <main className="dashboard">
          <div className="page-heading">
            <div>
              <span className="eyebrow">LET’S MAKE SOMETHING</span>
              <h1>Hello, {user.display_name.split(' ')[0]}.</h1>
              <p className="muted">
                A fresh canvas for whatever you have in mind.
              </p>
            </div>
            <span className="outline-tag">
              <Layers size={15} /> Your workspace
            </span>
          </div>
          {error && (
            <div className="error" role="alert">
              {error}{' '}
              <button className="text-button" onClick={load}>
                Try again
              </button>
            </div>
          )}
          <section className="welcome-card">
            <div>
              <span className="card-kicker">
                <Sparkles size={15} /> THE BEGINNING OF SOMETHING GOOD
              </span>
              <h2>Make room for your next idea.</h2>
              <p>{data?.message || 'Your workspace is taking shape.'}</p>
              <span className="welcome-note">
                Start small. Build something that matters.
              </span>
            </div>
            <div className="welcome-art" aria-hidden="true">
              <Layers size={100} strokeWidth={0.8} />
            </div>
          </section>
          <div className="section-heading">
            <h2>Overview</h2>
            <span>Just the essentials</span>
          </div>
          <div className="stat-grid">
            <article className="stat-card">
              <div className="stat-icon">
                <Box size={19} />
              </div>
              <span>Workspace</span>
              <strong>{data?.project_name || appName}</strong>
              <small>Your starting point</small>
            </article>
            <article className="stat-card">
              <div className="stat-icon">
                <Check size={19} />
              </div>
              <span>Account</span>
              <strong>Signed in</strong>
              <small>You’re ready to go</small>
            </article>
            <article className="stat-card">
              <div className="stat-icon">
                <ArrowUpRight size={19} />
              </div>
              <span>Connection</span>
              <strong>
                {loading
                  ? 'Connecting…'
                  : error
                    ? 'Needs attention'
                    : 'Connected'}
              </strong>
              <small>
                {data && !error
                  ? 'Workspace is up to date'
                  : 'Checking your workspace'}
              </small>
            </article>
          </div>
          <section className="empty-card">
            <span className="empty-icon">
              <Plus size={24} />
            </span>
            <h3>Your next chapter starts here</h3>
            <p>
              This space is yours. Your project’s features
              <br className="desktop-break" /> will find a home right here.
            </p>
            <span className="outline-tag">Ready to make it your own</span>
          </section>
          <footer className="dashboard-footer">
            <span>{appName}</span>
            <span>A foundation for what’s next.</span>
          </footer>
        </main>
      </div>
    </div>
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
      setUser(await api<User>('/auth/me'))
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
            <Workspace user={user} onLogout={logout} />
          ) : (
            <Navigate to={login} replace />
          )
        }
      />
      <Route path="*" element={<Navigate to={home} replace />} />
    </Routes>
  )
}
