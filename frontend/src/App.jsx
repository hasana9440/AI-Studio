import { useEffect, useState } from 'react'
import './App.css'

const API_URL = 'http://localhost:8000'

function App() {
  const [projects, setProjects] = useState([])
  const [form, setForm] = useState({
    title: '',
    script: '',
    duration: 60,
    style: 'cinematic',
  })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [selectedId, setSelectedId] = useState(null)
  const [deletingId, setDeletingId] = useState(null)

  async function loadProjects() {
    try {
      const response = await fetch(`${API_URL}/api/projects`)
      if (!response.ok) throw new Error('Could not load projects')
      setProjects(await response.json())
      setError('')
    } catch {
      setError('Backend is not reachable. Start FastAPI on port 8000.')
    }
  }

  useEffect(() => {
    loadProjects()
  }, [])

  function updateField(event) {
    const { name, value } = event.target
    setForm((current) => ({
      ...current,
      [name]: name === 'duration' ? Number(value) : value,
    }))
  }

  async function createProject(event) {
    event.preventDefault()
    setSaving(true)
    setError('')

    try {
      const response = await fetch(`${API_URL}/api/projects`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(form),
      })

      if (!response.ok) {
        const details = await response.json()
        throw new Error(details.detail?.[0]?.msg || 'Could not create project')
      }

      const project = await response.json()
      setProjects((current) => [project, ...current])
      setSelectedId(project.id)
      setForm({ title: '', script: '', duration: 60, style: 'cinematic' })
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setSaving(false)
    }
  }

  async function deleteProject(projectId) {
    setDeletingId(projectId)
    setError('')

    try {
      const response = await fetch(`${API_URL}/api/projects/${projectId}`, {
        method: 'DELETE',
      })
      if (!response.ok) throw new Error('Could not delete project')

      setProjects((current) => current.filter((project) => project.id !== projectId))
      setSelectedId((current) => (current === projectId ? null : current))
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setDeletingId(null)
    }
  }

  const selectedProject = projects.find((project) => project.id === selectedId)

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="/" aria-label="Rahasya AI Studio home">
          <span className="brand-mark">R</span>
          <span>Rahasya</span>
        </a>

        <nav className="nav-list" aria-label="Primary navigation">
          <a className="nav-item active" href="#create"><span>✦</span> Create</a>
          <a className="nav-item" href="#projects"><span>▦</span> Projects</a>
        </nav>

        <div className="sidebar-footer">
          <span className="status-dot"></span>
          <div>
            <strong>Studio status</strong>
            <small>All systems ready</small>
          </div>
        </div>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div>
            <p className="eyebrow">Rahasya Lokam</p>
            <h1>AI video studio</h1>
          </div>
          <button className="avatar" type="button" aria-label="Open profile">RL</button>
        </header>

        <div className="content-grid">
          <section className="composer" id="create">
            <div className="section-heading">
              <div>
                <p className="step-label">NEW PROJECT</p>
                <h2>Create a story</h2>
              </div>
              <span className="credit-pill">MVP</span>
            </div>

            {error && <div className="error-banner" role="alert">{error}</div>}

            <form onSubmit={createProject}>
              <label>
                <span>Project title</span>
                <input
                  name="title"
                  value={form.title}
                  onChange={updateField}
                  placeholder="e.g. వృద్ధాప్య చీకట్లోని रहस్యం"
                  minLength="3"
                  required
                />
              </label>

              <label>
                <span>Telugu script</span>
                <textarea
                  name="script"
                  value={form.script}
                  onChange={updateField}
                  placeholder="మీ కథను ఇక్కడ తెలుగులో రాయండి..."
                  minLength="10"
                  required
                />
                <small className="character-count">{form.script.length} characters</small>
              </label>

              <div className="field-row">
                <label>
                  <span>Duration</span>
                  <select name="duration" value={form.duration} onChange={updateField}>
                    <option value="30">30 seconds</option>
                    <option value="60">60 seconds</option>
                    <option value="90">90 seconds</option>
                    <option value="120">120 seconds</option>
                  </select>
                </label>

                <label>
                  <span>Visual style</span>
                  <select name="style" value={form.style} onChange={updateField}>
                    <option value="cinematic">Cinematic</option>
                    <option value="documentary">Documentary</option>
                    <option value="dark">Dark mystery</option>
                    <option value="animated">Animated</option>
                  </select>
                </label>
              </div>

              <button className="create-button" type="submit" disabled={saving}>
                {saving ? 'Creating…' : 'Create video project'}
                <span>→</span>
              </button>
            </form>
          </section>

          <section className="projects" id="projects">
            <div className="section-heading">
              <div>
                <p className="step-label">RECENT</p>
                <h2>Projects</h2>
              </div>
              <span className="project-count">{projects.length}</span>
            </div>

            {projects.length === 0 ? (
              <div className="empty-state">
                <div className="empty-icon">✦</div>
                <h3>No projects yet</h3>
                <p>Your created videos will appear here.</p>
              </div>
            ) : (
              <div className="project-list">
                {projects.map((project) => (
                  <article
                    className={`project-card ${selectedId === project.id ? 'selected' : ''}`}
                    key={project.id}
                    onClick={() => setSelectedId(project.id)}
                  >
                    <div className="project-preview">
                      <span>{project.title.slice(0, 1).toUpperCase()}</span>
                    </div>
                    <div className="project-info">
                      <h3>{project.title}</h3>
                      <p>{project.duration}s · {project.style}</p>
                    </div>
                    <button
                      className="delete-button"
                      type="button"
                      aria-label={`Delete ${project.title}`}
                      title="Delete project"
                      disabled={deletingId === project.id}
                      onClick={(event) => {
                        event.stopPropagation()
                        deleteProject(project.id)
                      }}
                    >
                      {deletingId === project.id ? '…' : '×'}
                    </button>
                  </article>
                ))}
              </div>
            )}

            {selectedProject && (
              <div className="project-detail" aria-live="polite">
                <div className="project-detail-heading">
                  <div>
                    <span className="ready-badge">{selectedProject.status}</span>
                    <h3>{selectedProject.title}</h3>
                  </div>
                </div>
                <p>{selectedProject.script}</p>
              </div>
            )}
          </section>
        </div>
      </section>
    </main>
  )
}

export default App
