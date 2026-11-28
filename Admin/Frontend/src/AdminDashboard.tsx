import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Layers, LogOut, ShieldCheck, Users } from 'lucide-react'
import { api, ApiError, type User } from './api'

type ManagedUser = User & { is_active: boolean }
type UserList = { users: ManagedUser[]; total: number }
const pageSize = 20

export default function AdminDashboard({
  user,
  onLogout,
}: {
  user: User
  onLogout: () => void
}) {
  const [data, setData] = useState<UserList>({ users: [], total: 0 })
  const [page, setPage] = useState(0)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const handleError = useCallback(
    (error: unknown) => {
      if (error instanceof ApiError && error.status === 401) onLogout()
      else setError((error as Error).message)
    },
    [onLogout],
  )
  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      setData(
        await api<UserList>(
          `/admin/users?limit=${pageSize}&offset=${page * pageSize}`,
        ),
      )
    } catch (error) {
      handleError(error)
    } finally {
      setLoading(false)
    }
  }, [page, handleError])
  useEffect(() => {
    void load()
  }, [load])
  async function createUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await api('/admin/users', {
        method: 'POST',
        body: JSON.stringify(Object.fromEntries(new FormData(form))),
      })
      form.reset()
      setNotice('User created. They can now sign in to the main workspace.')
      if (page === 0) await load()
      else setPage(0)
    } catch (error) {
      handleError(error)
    } finally {
      setBusy(false)
    }
  }
  async function toggleUser(target: ManagedUser) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await api(`/admin/users/${target.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_active: !target.is_active }),
      })
      setNotice(
        `${target.display_name} ${target.is_active ? 'disabled' : 'enabled'}.`,
      )
      await load()
    } catch (error) {
      handleError(error)
    } finally {
      setBusy(false)
    }
  }
  async function logout() {
    setBusy(true)
    try {
      await api('/admin/auth/logout', { method: 'POST' })
      onLogout()
    } catch (error) {
      handleError(error)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="workspace admin-workspace">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-icon">
            <Layers size={21} />
          </span>
          Administration
        </div>
        <div className="nav-label">MANAGE</div>
        <Link className="nav-item active" to="/" aria-current="page">
          <Users size={18} /> User access
        </Link>
        <a
          className="nav-item"
          href={import.meta.env.VITE_MAIN_APP_URL || 'http://localhost:5173'}
        >
          Main workspace
        </a>
        <div className="sidebar-bottom">
          <div className="avatar">
            <ShieldCheck size={18} />
          </div>
          <div className="account">
            <strong>{user.display_name}</strong>
            <span>Administrator</span>
          </div>
          <button
            className="icon-button"
            onClick={logout}
            disabled={busy}
            aria-label="Sign out of admin"
          >
            <LogOut size={18} />
          </button>
        </div>
      </aside>
      <div className="main-area">
        <header className="topbar">
          <span>Administration / User access</span>
          <a
            href={import.meta.env.VITE_MAIN_APP_URL || 'http://localhost:5173'}
            className="text-link"
          >
            Main workspace
          </a>
        </header>
        <main className="dashboard">
          <div className="page-heading">
            <div>
              <span className="eyebrow">WORKSPACE ADMINISTRATION</span>
              <h1>User access</h1>
              <p className="muted">
                Give people a place to start. Manage who can sign in.
              </p>
            </div>
            <span className="outline-tag">
              <ShieldCheck size={15} /> Admin area
            </span>
          </div>
          {error && (
            <div className="error" role="alert">
              {error}{' '}
              <button className="text-button" onClick={load}>
                Retry list
              </button>
            </div>
          )}
          {notice && (
            <div className="notice" role="status">
              {notice}
            </div>
          )}
          <section className="admin-card">
            <h2>Create a user</h2>
            <p className="muted">
              New accounts have access to the main workspace.
            </p>
            <form className="create-user-form" onSubmit={createUser}>
              <div>
                <label htmlFor="new-name">Display name</label>
                <input
                  id="new-name"
                  name="display_name"
                  required
                  maxLength={100}
                  placeholder="Alex Morgan"
                  disabled={busy}
                />
              </div>
              <div>
                <label htmlFor="new-email">Email address</label>
                <input
                  id="new-email"
                  name="email"
                  type="email"
                  required
                  maxLength={254}
                  placeholder="alex@example.com"
                  disabled={busy}
                />
              </div>
              <div>
                <label htmlFor="new-password">Initial password</label>
                <input
                  id="new-password"
                  name="password"
                  type="password"
                  autoComplete="new-password"
                  required
                  minLength={1}
                  maxLength={128}
                  placeholder="Enter an initial password"
                  disabled={busy}
                />
              </div>
              <button className="primary" disabled={busy}>
                {busy ? 'Saving…' : 'Create user'}
              </button>
            </form>
          </section>
          <section className="admin-card">
            <div className="section-heading">
              <h2>
                Users <span className="count">{data.total}</span>
              </h2>
              <span>{loading ? 'Loading…' : `${data.total} total`}</span>
            </div>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Email</th>
                    <th>Status</th>
                    <th>Access</th>
                  </tr>
                </thead>
                <tbody>
                  {data.users.map((item) => (
                    <tr key={item.id}>
                      <td>{item.display_name}</td>
                      <td>{item.email}</td>
                      <td>
                        <span
                          className={`status-pill ${item.is_active ? '' : 'disabled'}`}
                        >
                          {item.is_active ? 'Active' : 'Disabled'}
                        </span>
                      </td>
                      <td>
                        <button
                          className="secondary"
                          disabled={busy || loading}
                          onClick={() => toggleUser(item)}
                          aria-label={`${item.is_active ? 'Disable' : 'Enable'} ${item.email}`}
                        >
                          {item.is_active ? 'Disable' : 'Enable'}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {!loading && data.users.length === 0 && (
              <p className="empty-table">
                No users here yet. Create an account above.
              </p>
            )}
            <div className="pagination">
              <button
                className="secondary"
                disabled={page === 0 || busy || loading}
                onClick={() => setPage(page - 1)}
              >
                Previous
              </button>
              <span>Page {page + 1}</span>
              <button
                className="secondary"
                disabled={
                  (page + 1) * pageSize >= data.total || busy || loading
                }
                onClick={() => setPage(page + 1)}
              >
                Next
              </button>
            </div>
          </section>
        </main>
      </div>
    </div>
  )
}
