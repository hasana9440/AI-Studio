export default function TemplatesPanel({ templates, onUseTemplate }) {
  return (
    <section className="panel templates-panel">
      <div className="section-heading">
        <div>
          <p className="step-label">RAHASYA LOKAM LIBRARY</p>
          <h2>Story templates</h2>
        </div>
        <span className="credit-pill">{templates.length} PRESETS</span>
      </div>

      <p className="panel-intro">
        Start instantly with curated Telugu mystery narratives. Load any template into the
        composer to customize its style, duration, voice, or script.
      </p>

      <div className="template-grid">
        {templates.map((tpl) => (
          <article key={tpl.id} className="template-card">
            <div className="template-meta">
              <span className={`style-pill style-${tpl.style}`}>{tpl.style}</span>
              <span className="ratio-pill">{tpl.aspect_ratio}</span>
              <span className="duration-pill">{tpl.duration}s</span>
            </div>
            <h3 className="telugu-text">{tpl.title}</h3>
            <p className="template-subtitle">{tpl.subtitle}</p>
            <p className="template-excerpt telugu-text">{tpl.script}</p>
            <button
              type="button"
              className="secondary-button"
              onClick={() => onUseTemplate(tpl)}
            >
              Use this story <span>→</span>
            </button>
          </article>
        ))}
      </div>
    </section>
  )
}
