import { resolveMediaUrl } from '../api'

const STATUS_FILTERS = [
  { id: 'all', label: 'All' },
  { id: 'ready', label: 'Ready' },
  { id: 'generating', label: 'Generating' },
  { id: 'draft', label: 'Draft' },
]

export default function ProjectsPanel({
  projects,
  selectedId,
  search,
  onSearchChange,
  statusFilter,
  onStatusFilterChange,
  onOpenProject,
  onDuplicateProject,
  onDeleteProject,
  deletingId,
  compact = false,
}) {
  return (
    <section className={`panel projects ${compact ? 'projects-compact' : ''}`} id="projects">
      <div className="section-heading">
        <div>
          <p className="step-label">{compact ? 'RECENT' : 'LIBRARY'}</p>
          <h2>Projects</h2>
        </div>
        <span className="project-count">{projects.length}</span>
      </div>

      <div className="projects-toolbar">
        <input
          type="search"
          className="search-input"
          value={search}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search projects…"
          aria-label="Search projects"
        />
        <div className="filter-pills" role="tablist" aria-label="Filter by status">
          {STATUS_FILTERS.map((filter) => (
            <button
              key={filter.id}
              type="button"
              role="tab"
              aria-selected={statusFilter === filter.id}
              className={`filter-pill ${statusFilter === filter.id ? 'active' : ''}`}
              onClick={() => onStatusFilterChange(filter.id)}
            >
              {filter.label}
            </button>
          ))}
        </div>
      </div>

      {projects.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">✦</div>
          <h3>No projects found</h3>
          <p>
            {search || statusFilter !== 'all'
              ? 'Try clearing your search or status filter.'
              : 'Your created Telugu video stories will appear here.'}
          </p>
        </div>
      ) : (
        <div className={`project-list ${compact ? '' : 'project-grid-expanded'}`}>
          {projects.map((project) => (
            <article
              key={project.id}
              className={`project-card ${selectedId === project.id ? 'selected' : ''}`}
              onClick={() => onOpenProject(project.id)}
            >
              <div className="project-preview">
                {project.thumbnail_url ? (
                  <img
                    src={resolveMediaUrl(project.thumbnail_url)}
                    alt={project.title}
                    loading="lazy"
                  />
                ) : (
                  <span>{project.title.slice(0, 1).toUpperCase()}</span>
                )}
              </div>

              <div className="project-info">
                <div className="project-info-top">
                  <h3 className="telugu-text">{project.title}</h3>
                  <span className={`status-badge status-${project.status}`}>
                    {project.status === 'generating'
                      ? `${project.progress || 0}%`
                      : project.status}
                  </span>
                </div>
                <p>
                  {project.duration}s · {project.style} · {project.aspect_ratio || '16:9'} ·{' '}
                  {project.scene_count || 0} scenes
                </p>
                {project.status === 'generating' && (
                  <div className="mini-progress-track">
                    <div
                      className="mini-progress-fill"
                      style={{ width: `${Math.max(5, project.progress || 0)}%` }}
                    />
                  </div>
                )}
              </div>

              <div className="card-actions" onClick={(e) => e.stopPropagation()}>
                {!compact && (
                  <button
                    className="icon-action-btn"
                    type="button"
                    title="Duplicate project"
                    aria-label={`Duplicate ${project.title}`}
                    onClick={() => onDuplicateProject(project.id)}
                  >
                    ⧉
                  </button>
                )}
                <button
                  className="delete-button"
                  type="button"
                  aria-label={`Delete ${project.title}`}
                  title="Delete project"
                  disabled={deletingId === project.id}
                  onClick={() => onDeleteProject(project.id)}
                >
                  {deletingId === project.id ? '…' : '×'}
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  )
}
