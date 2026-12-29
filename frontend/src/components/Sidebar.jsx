const NAV_ITEMS = [
  { id: 'create', label: 'Create', icon: '✦' },
  { id: 'projects', label: 'Projects', icon: '▦' },
  { id: 'templates', label: 'Templates', icon: '◈' },
]

export default function Sidebar({
  activeView,
  onNavigate,
  health,
  stats,
  credits,
  hasActiveProject,
}) {
  const isOnline = health?.status === 'UP'
  const statusLabel = health
    ? isOnline
      ? 'All systems ready'
      : 'Database degraded'
    : 'Backend offline'
  const provider = health?.capabilities?.llm_provider || 'local'

  const tts = credits?.tts
  const creditStatus = tts?.status || 'not_configured'
  let creditLabel = health?.capabilities?.tts_provider === 'espeak-ng' ? 'Offline speech · No credits' : 'Ambient fallback'
  if (tts?.remaining_characters != null && tts?.character_limit > 0) {
    creditLabel = `${tts.remaining_characters.toLocaleString()} / ${tts.character_limit.toLocaleString()} chars`
  } else if (creditStatus === 'missing_permissions') {
    creditLabel = 'TTS active (no balance perm)'
  } else if (creditStatus === 'exhausted' || creditStatus === 'quota_exceeded') {
    creditLabel = 'Credits exhausted'
  } else if (creditStatus === 'unauthorized') {
    creditLabel = 'API key rejected'
  } else if (tts?.configured) {
    creditLabel = 'TTS active'
  }

  return (
    <aside className="sidebar">
      <button
        className="brand"
        type="button"
        onClick={() => onNavigate('create')}
        aria-label="Rahasya AI Studio home"
      >
        <span className="brand-mark">R</span>
        <span className="brand-text">Rahasya</span>
      </button>

      <nav className="nav-list" aria-label="Primary navigation">
        {NAV_ITEMS.map((item) => (
          <button
            key={item.id}
            type="button"
            className={`nav-item ${activeView === item.id ? 'active' : ''}`}
            onClick={() => onNavigate(item.id)}
          >
            <span className="nav-icon">{item.icon}</span>
            <span className="nav-label">{item.label}</span>
            {item.id === 'projects' && stats?.total_projects > 0 && (
              <em className="nav-badge">{stats.total_projects}</em>
            )}
          </button>
        ))}

        {hasActiveProject && (
          <button
            type="button"
            className={`nav-item ${activeView === 'workspace' ? 'active' : ''}`}
            onClick={() => onNavigate('workspace')}
          >
            <span className="nav-icon">▶</span>
            <span className="nav-label">Studio</span>
          </button>
        )}
      </nav>

      {stats && (
        <div className="sidebar-stats">
          <div>
            <strong>{stats.ready_projects}</strong>
            <span>Ready</span>
          </div>
          <div>
            <strong>{stats.total_scenes}</strong>
            <span>Scenes</span>
          </div>
          <div>
            <strong>{Math.round((stats.total_duration_seconds || 0) / 60)}m</strong>
            <span>Output</span>
          </div>
        </div>
      )}

      {tts && (
        <div
          className={`sidebar-credits credits-${creditStatus}`}
          title={tts.message || ''}
        >
          <strong>Voice credits</strong>
          <small>{creditLabel}</small>
        </div>
      )}

      <div className="sidebar-footer">
        <span className={`status-dot ${isOnline ? 'online' : 'offline'}`} />
        <div className="sidebar-footer-text">
          <strong>Studio status</strong>
          <small>{statusLabel}</small>
          {isOnline && <small className="provider-tag">{provider}</small>}
        </div>
      </div>
    </aside>
  )
}
