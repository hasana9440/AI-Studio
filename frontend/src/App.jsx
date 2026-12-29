import { useCallback, useEffect, useState } from 'react'
import './App.css'
import { api } from './api'
import ComposerPanel from './components/ComposerPanel'
import ProjectsPanel from './components/ProjectsPanel'
import ProjectWorkspace from './components/ProjectWorkspace'
import Sidebar from './components/Sidebar'
import TemplatesPanel from './components/TemplatesPanel'

const INITIAL_FORM = {
  title: '',
  script: '',
  duration: 60,
  style: 'cinematic',
  voice: 'rahasya-deep',
  aspect_ratio: '16:9',
  language: 'te',
  auto_generate: true,
}

export default function App() {
  const [activeView, setActiveView] = useState('create')
  const [health, setHealth] = useState(null)
  const [presets, setPresets] = useState(null)
  const [stats, setStats] = useState(null)
  const [credits, setCredits] = useState(null)

  const [projects, setProjects] = useState([])
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')

  const [form, setForm] = useState(INITIAL_FORM)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [activeProject, setActiveProject] = useState(null)
  const [deletingId, setDeletingId] = useState(null)
  const [toast, setToast] = useState(null)

  const notify = useCallback((message, type = 'info') => {
    setToast({ message, type })
  }, [])

  useEffect(() => {
    if (!toast) return undefined
    const timer = setTimeout(() => setToast(null), 3500)
    return () => clearTimeout(timer)
  }, [toast])

  const loadMeta = useCallback(async () => {
    try {
      const [h, p, s, c] = await Promise.all([
        api.health(),
        api.presets(),
        api.stats(),
        api.credits().catch(() => null),
      ])
      setHealth(h)
      setPresets(p)
      setStats(s)
      if (c) setCredits(c)
      setError('')
    } catch {
      setHealth(null)
      setError('Backend is not reachable. Start FastAPI on port 8000.')
    }
  }, [])

  const loadProjects = useCallback(async () => {
    try {
      const items = await api.listProjects({ search, status: statusFilter })
      setProjects(items)
    } catch {
      setError('Backend is not reachable. Start FastAPI on port 8000.')
    }
  }, [search, statusFilter])

  const refreshProject = useCallback(async (projectId) => {
    try {
      const detail = await api.getProject(projectId)
      setActiveProject(detail)
      setProjects((current) => {
        const exists = current.some((p) => p.id === detail.id)
        if (!exists) return [detail, ...current]
        return current.map((p) => (p.id === detail.id ? { ...p, ...detail } : p))
      })
      api.stats().then(setStats).catch(() => {})
    } catch (err) {
      notify(err.message, 'error')
    }
  }, [notify])

  useEffect(() => {
    loadMeta()
  }, [loadMeta])

  useEffect(() => {
    loadProjects()
  }, [loadProjects])

  // Poll any actively generating projects
  useEffect(() => {
    const hasGenerating =
      projects.some((p) => p.status === 'generating') ||
      activeProject?.status === 'generating'

    if (!hasGenerating) return undefined

    const interval = setInterval(async () => {
      await loadProjects()
      if (activeProject?.id && activeProject.status === 'generating') {
        try {
          const st = await api.getProjectStatus(activeProject.id)
          if (st.status !== 'generating') {
            await refreshProject(activeProject.id)
            if (!st.stage.startsWith('render_')) api.credits(true).then(setCredits).catch(() => {})
            if (st.status === 'ready' && st.error_message) {
              notify(`Completed with warning: ${st.error_message}`, 'error')
            } else {
              notify(
                st.status === 'ready'
                  ? (st.video_url ? 'MP4 ready for download' : 'Storyboard ready')
                  : `Generation failed: ${st.error_message || 'Unknown error'}`,
                st.status === 'ready' ? 'success' : 'error'
              )
            }
          } else {
            setActiveProject((prev) =>
              prev ? { ...prev, ...st } : prev
            )
          }
        } catch {
          // Ignore transient poll errors
        }
      }
    }, 1000)

    return () => clearInterval(interval)
  }, [projects, activeProject, loadProjects, refreshProject, notify])

  async function handleCreateProject(event) {
    event.preventDefault()
    setSaving(true)
    setError('')

    try {
      const created = await api.createProject(form)
      setActiveProject(created)
      setForm(INITIAL_FORM)
      setActiveView('workspace')
      await loadProjects()
      api.stats().then(setStats).catch(() => {})
      notify(
        form.auto_generate
          ? 'Project created — generating scenes, visuals & soundtrack…'
          : 'Draft project saved.',
        'success'
      )
    } catch (err) {
      setError(err.message)
      notify(err.message, 'error')
    } finally {
      setSaving(false)
    }
  }

  async function handleOpenProject(projectId) {
    try {
      const detail = await api.getProject(projectId)
      setActiveProject(detail)
      setActiveView('workspace')
    } catch (err) {
      notify(err.message, 'error')
    }
  }

  async function handleDuplicateProject(projectId) {
    try {
      const copy = await api.duplicateProject(projectId)
      await loadProjects()
      api.stats().then(setStats).catch(() => {})
      notify(`Duplicated "${copy.title}".`, 'success')
    } catch (err) {
      notify(err.message, 'error')
    }
  }

  async function handleDeleteProject(projectId) {
    setDeletingId(projectId)
    setError('')

    try {
      await api.deleteProject(projectId)
      setProjects((current) => current.filter((p) => p.id !== projectId))
      if (activeProject?.id === projectId) {
        setActiveProject(null)
        setActiveView('projects')
      }
      api.stats().then(setStats).catch(() => {})
      notify('Project deleted.', 'success')
    } catch (err) {
      setError(err.message)
      notify(err.message, 'error')
    } finally {
      setDeletingId(null)
    }
  }

  function handleUseTemplate(template) {
    setForm({
      title: template.title,
      script: template.script,
      duration: template.duration,
      style: template.style,
      voice: template.voice,
      aspect_ratio: template.aspect_ratio,
      language: template.language,
      auto_generate: true,
    })
    setActiveView('create')
    notify(`Loaded template "${template.title}".`, 'info')
  }

  const headerSubtitle =
    activeView === 'workspace'
      ? 'Studio Workspace'
      : activeView === 'projects'
        ? 'Project Library'
        : activeView === 'templates'
          ? 'Story Templates'
          : 'Rahasya Lokam'

  const headerTitle =
    activeView === 'workspace' && activeProject
      ? activeProject.title
      : activeView === 'projects'
        ? 'Your videos'
        : activeView === 'templates'
          ? 'Pick a mystery'
          : 'AI video studio'

  return (
    <main className="app-shell">
      <Sidebar
        activeView={activeView}
        onNavigate={setActiveView}
        health={health}
        stats={stats}
        credits={credits}
        hasActiveProject={Boolean(activeProject)}
      />

      <section className="workspace">
        <header className="topbar">
          <div className="topbar-heading">
            <p className="eyebrow">{headerSubtitle}</p>
            <h1 className="telugu-text">{headerTitle}</h1>
          </div>
          <div className="topbar-right">
            <span className="engine-pill">
              {health?.capabilities?.ffmpeg_available ? 'MP4 Engine' : 'Storyboard Engine'}
            </span>
            <button
              className="avatar"
              type="button"
              onClick={() => setActiveView('projects')}
              aria-label="Open projects"
            >
              RL
            </button>
          </div>
        </header>

        {toast && (
          <div className={`toast toast-${toast.type}`} role="status">
            {toast.message}
          </div>
        )}

        <div className="page-container">
          {activeView === 'create' && (
            <div className="content-grid">
              <ComposerPanel
                capabilities={health?.capabilities}
                form={form}
                setForm={setForm}
                presets={presets}
                credits={credits}
                saving={saving}
                error={error}
                onSubmit={handleCreateProject}
                onNotify={notify}
              />
              <ProjectsPanel
                projects={projects}
                selectedId={activeProject?.id}
                search={search}
                onSearchChange={setSearch}
                statusFilter={statusFilter}
                onStatusFilterChange={setStatusFilter}
                onOpenProject={handleOpenProject}
                onDuplicateProject={handleDuplicateProject}
                onDeleteProject={handleDeleteProject}
                deletingId={deletingId}
                compact
              />
            </div>
          )}

          {activeView === 'projects' && (
            <ProjectsPanel
              projects={projects}
              selectedId={activeProject?.id}
              search={search}
              onSearchChange={setSearch}
              statusFilter={statusFilter}
              onStatusFilterChange={setStatusFilter}
              onOpenProject={handleOpenProject}
              onDuplicateProject={handleDuplicateProject}
              onDeleteProject={handleDeleteProject}
              deletingId={deletingId}
            />
          )}

          {activeView === 'templates' && (
            <TemplatesPanel
              templates={presets?.templates || []}
              onUseTemplate={handleUseTemplate}
            />
          )}

          {activeView === 'workspace' && activeProject && (
            <ProjectWorkspace
              project={activeProject}
              neural={health?.capabilities?.telugu_neural}
              ffmpeg={health?.capabilities?.ffmpeg_available}
              presets={presets}
              onBack={() => setActiveView('projects')}
              onRefresh={refreshProject}
              onDelete={handleDeleteProject}
              onDuplicate={handleDuplicateProject}
              onNotify={notify}
            />
          )}
        </div>
      </section>
    </main>
  )
}
