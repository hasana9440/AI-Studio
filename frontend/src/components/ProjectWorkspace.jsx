import { useEffect, useState } from 'react'
import { api, resolveMediaUrl } from '../api'
import StudioPlayer from './StudioPlayer'

const MOODS = ['mystery', 'eerie', 'tension', 'reveal', 'dramatic', 'calm']
const clean = {
  motion: 'storyboard', grade: 'original', transition: 'cut', transition_seconds: 0.6,
  fog: false, dust: false, light: false, grain: false, vignette: false, whoosh: false,
}
const looks = {
  'Reset effects': clean,
  'Midnight mist': { ...clean, motion: 'gentle', grade: 'moonlight', transition: 'dissolve', fog: true, vignette: true },
  'Desert dusk': { ...clean, motion: 'dramatic', grade: 'amber', transition: 'black', light: true, dust: true },
}
const MOTIONS = [
  'slow-zoom-in',
  'slow-zoom-out',
  'pan-left',
  'pan-right',
  'tilt-up',
  'ken-burns',
  'static-pulse',
]

export default function ProjectWorkspace({
  project,
  ffmpeg,
  neural,
  presets,
  onBack,
  onRefresh,
  onDelete,
  onDuplicate,
  onNotify,
}) {
  const [tab, setTab] = useState('player')
  const [busy, setBusy] = useState(false)
  const [editingSceneId, setEditingSceneId] = useState(null)
  const [sceneDraft, setSceneDraft] = useState(null)
  const [addingScene, setAddingScene] = useState(false)
  const [newScene, setNewScene] = useState({
    title: '',
    narration: '',
    mood: 'mystery',
    camera_motion: 'slow-zoom-in',
    duration: 8,
  })
  const [settingsDraft, setSettingsDraft] = useState({
    title: project.title,
    script: project.script,
    duration: project.duration,
    style: project.style,
    voice: project.voice,
    aspect_ratio: project.aspect_ratio,
    language: project.language || 'te',
  })

  useEffect(() => {
    setSettingsDraft({
      title: project.title,
      script: project.script,
      duration: project.duration,
      style: project.style,
      voice: project.voice,
      aspect_ratio: project.aspect_ratio,
      language: project.language || 'te',
    })
  }, [
    project.id,
    project.title,
    project.script,
    project.duration,
    project.style,
    project.voice,
    project.aspect_ratio,
    project.language,
  ])

  const styleOptions = presets?.styles || [
    { id: 'cinematic', label: 'Cinematic' },
    { id: 'documentary', label: 'Documentary' },
    { id: 'dark', label: 'Dark mystery' },
    { id: 'animated', label: 'Animated' },
  ]
  const voiceOptions = presets?.voices || [
    { id: 'rahasya-deep', label: 'Rahasya Deep' },
    { id: 'narrator-warm', label: 'Narrator Warm' },
    { id: 'mystery-whisper', label: 'Mystery Whisper' },
    { id: 'documentary-crisp', label: 'Documentary Crisp' },
  ]
  const ratioOptions = presets?.aspect_ratios || [
    { id: '16:9', label: 'YouTube Wide (16:9)' },
    { id: '9:16', label: 'Reels / Shorts (9:16)' },
    { id: '1:1', label: 'Square Feed (1:1)' },
  ]

  const scenes = project.scenes || []
  const isGenerating = project.status === 'generating'

  const [options, setOptions] = useState({
    ...clean,
    resolution: 720, music_percent: 5, subtitles: false, font_size: 32,
    position: 'bottom', quality: 'standard', allow_silence: false,
  })
  function changeOption(event) {
    const { name, type, checked, value } = event.target
    const next = type === 'checkbox' ? checked :
      ['resolution', 'music_percent', 'font_size', 'transition_seconds'].includes(name) ? Number(value) : value
    setOptions((current) => ({ ...current, [name]: next }))
  }

  async function exportVideo(event) {
    event.preventDefault()
    setBusy(true)
    try {
      await api.render(project.id, options)
      await onRefresh(project.id)
    } catch (error) {
      onNotify?.(error.message, 'error')
    } finally {
      setBusy(false)
    }
  }

  async function handleGenerate(options = {}) {
    setBusy(true)
    try {
      await api.generateProject(project.id, options)
      onNotify?.(
        options.refresh_speech ? 'Creating offline Telugu narration...' : options.rebuild_scenes
          ? 'Rebuilding scenes, visuals & soundtrack…'
          : 'Generating video pipeline…',
        'success'
      )
      await onRefresh(project.id)
    } catch (err) {
      onNotify?.(err.message, 'error')
    } finally {
      setBusy(false)
    }
  }

  async function handleSaveProjectMeta() {
    if (settingsDraft.title.trim().length < 3 || settingsDraft.script.trim().length < 10) {
      onNotify?.('Title (3+ chars) and script (10+ chars) are required.', 'error')
      return false
    }
    setBusy(true)
    try {
      await api.updateProject(project.id, {
        title: settingsDraft.title.trim(),
        script: settingsDraft.script.trim(),
        duration: Number(settingsDraft.duration),
        style: settingsDraft.style,
        voice: settingsDraft.voice,
        aspect_ratio: settingsDraft.aspect_ratio,
        language: settingsDraft.language,
      })
      onNotify?.('Project script and settings saved.', 'success')
      await onRefresh(project.id)
      return true
    } catch (err) {
      onNotify?.(err.message, 'error')
      return false
    } finally {
      setBusy(false)
    }
  }

  function startEditScene(scene) {
    setEditingSceneId(scene.id)
    setSceneDraft({
      title: scene.title,
      narration: scene.narration,
      visual_prompt: scene.visual_prompt,
      mood: scene.mood,
      camera_motion: scene.camera_motion,
      duration: scene.duration,
      regenerate_visual: false,
    })
  }

  async function saveSceneEdit(sceneId) {
    setBusy(true)
    try {
      await api.updateScene(project.id, sceneId, sceneDraft)
      setEditingSceneId(null)
      setSceneDraft(null)
      onNotify?.('Scene updated.', 'success')
      await onRefresh(project.id)
    } catch (err) {
      onNotify?.(err.message, 'error')
    } finally {
      setBusy(false)
    }
  }

  async function regenerateScene(sceneId) {
    setBusy(true)
    try {
      await api.regenerateSceneVisual(project.id, sceneId)
      onNotify?.('Scene visual re-rendered.', 'success')
      await onRefresh(project.id)
    } catch (err) {
      onNotify?.(err.message, 'error')
    } finally {
      setBusy(false)
    }
  }

  async function handleAddScene(event) {
    event.preventDefault()
    setBusy(true)
    try {
      await api.createScene(project.id, {
        ...newScene,
        duration: Number(newScene.duration),
      })
      setNewScene({
        title: '',
        narration: '',
        mood: 'mystery',
        camera_motion: 'slow-zoom-in',
        duration: 8,
      })
      setAddingScene(false)
      onNotify?.('New scene added to storyboard.', 'success')
      await onRefresh(project.id)
    } catch (err) {
      onNotify?.(err.message, 'error')
    } finally {
      setBusy(false)
    }
  }

  async function handleDeleteScene(sceneId) {
    setBusy(true)
    try {
      await api.deleteScene(project.id, sceneId)
      onNotify?.('Scene removed.', 'success')
      await onRefresh(project.id)
    } catch (err) {
      onNotify?.(err.message, 'error')
    } finally {
      setBusy(false)
    }
  }

  async function handleMoveScene(index, direction) {
    const target = index + direction
    if (target < 0 || target >= scenes.length) return
    const nextIds = scenes.map((s) => s.id)
    ;[nextIds[index], nextIds[target]] = [nextIds[target], nextIds[index]]
    setBusy(true)
    try {
      await api.reorderScenes(project.id, nextIds)
      await onRefresh(project.id)
    } catch (err) {
      onNotify?.(err.message, 'error')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel workspace-panel">
      <div className="workspace-header">
        <div>
          <button type="button" className="back-link" onClick={onBack}>
            ← Back to projects
          </button>
          <div className="workspace-title-row">
            <h2 className="telugu-text">{project.title}</h2>
            <span className={`status-badge status-${project.status}`}>
              {isGenerating ? `${project.stage} · ${project.progress}%` : project.status}
            </span>
          </div>
          <p className="workspace-meta">
            {project.duration}s · {project.style} · {project.aspect_ratio} · {project.voice} ·{' '}
            {scenes.length} scenes
          </p>
        </div>

        <div className="workspace-actions">
          <button
            type="button"
            className="primary-sm-btn"
            disabled={busy || isGenerating}
            onClick={() => handleGenerate({ rebuild_scenes: scenes.length === 0 })}
          >
            {isGenerating ? 'Generating…' : scenes.length ? '↻ Regenerate' : '✦ Generate video'}
          </button>
          {neural && project.language === 'te' && scenes.length > 0 && (
            <button type="button" className="secondary-sm-btn" disabled={busy || isGenerating}
              onClick={() => {
                if (window.confirm('Replace every voice clip with the local Telugu female voice and retime scenes? Images stay the same.')) {
                  handleGenerate({ refresh_speech: true })
                }
              }}>Refresh Telugu voice</button>
          )}
          <a className="secondary-sm-btn" href={api.exportUrl(project.id)} download>
            ↓ Export ZIP
          </a>
          <button
            type="button"
            className="secondary-sm-btn"
            onClick={() => onDuplicate(project.id)}
          >
            ⧉ Duplicate
          </button>
          <button
            type="button"
            className="danger-sm-btn"
            onClick={() => onDelete(project.id)}
          >
            Delete
          </button>
        </div>
      </div>

      <form className="offline-export" onSubmit={exportVideo}>
        <div>
          <strong>{ffmpeg ? 'Offline export' : 'FFmpeg unavailable'}</strong>
          <p>Saved scenes only (script edits do not rebuild scenes) - No AI credits - {scenes.filter(s => s.audio_url).length}/{scenes.length} voice clips</p>
          <p>{project.video_url ? 'MP4 ready' : ffmpeg ? 'No current MP4' : 'Install backend requirements and restart FastAPI.'}</p>
        </div>
        <label>Resolution
          <select name="resolution" value={options.resolution} onChange={changeOption}>
            <option value="360">360p preview</option><option value="720">720p</option><option value="1080">1080p</option>
          </select>
        </label>
        <label>Quality
          <select name="quality" value={options.quality} onChange={changeOption}>
            <option value="standard">Standard</option><option value="high">High</option>
          </select>
        </label>
        <label>Background {options.music_percent}%
          <input type="range" name="music_percent" value={options.music_percent} onChange={changeOption} />
        </label>
        <label><input type="checkbox" name="allow_silence" checked={options.allow_silence} onChange={changeOption} /> Allow missing voices</label>
        <label><input type="checkbox" name="subtitles" checked={options.subtitles} onChange={changeOption} /> Burn in captions</label>
        {options.subtitles && <>
          <label>Size {options.font_size}
            <input type="range" min="18" max="52" name="font_size" value={options.font_size} onChange={changeOption} />
          </label>
          <label>Position
            <select name="position" value={options.position} onChange={changeOption}>
              <option value="bottom">Bottom</option><option value="top">Top</option>
            </select>
          </label>
        </>}
        <details className="cinema-options">
          <summary>Cinematic effects <span>{options.motion} / {options.grade} / {options.transition}</span></summary>
          <p>Animates saved stills in the exported MP4. Try 360p first. The storyboard stays unchanged.</p>
          <fieldset disabled={busy || isGenerating}>
            <div className="cinema-presets">
              {Object.entries(looks).map(([label, look]) => (
                <button type="button" key={label} className="secondary-sm-btn"
                  onClick={() => setOptions(current => ({ ...current, ...look }))}>{label}</button>
              ))}
            </div>
            <label>Camera
              <select name="motion" value={options.motion} onChange={changeOption}>
                <option value="storyboard">Storyboard</option><option value="still">Locked</option>
                <option value="gentle">Gentle</option><option value="dramatic">Dramatic</option>
              </select>
            </label>
            <label>Color
              <select name="grade" value={options.grade} onChange={changeOption}>
                <option value="original">Original</option><option value="moonlight">Moonlight</option><option value="amber">Amber</option>
              </select>
            </label>
            <label>Transition
              <select name="transition" value={options.transition} onChange={changeOption}>
                <option value="cut">Cut</option><option value="dissolve">Dissolve</option><option value="black">Fade to black</option>
              </select>
            </label>
            {(options.transition !== 'cut' || options.whoosh) && <label>Duration {options.transition_seconds}s
              <input type="range" name="transition_seconds" min="0.2" max="1.5" step="0.1"
                value={options.transition_seconds} onChange={changeOption} />
            </label>}
            <div className="cinema-layers">
              {Object.entries({ fog: 'Drifting fog', dust: 'Dust', light: 'Light rays', grain: 'Film grain',
                vignette: 'Vignette', whoosh: 'Transition sound' }).map(([name, label]) => (
                <label key={name}><input type="checkbox" name={name} checked={options[name]} onChange={changeOption} /> {label}</label>
              ))}
            </div>
          </fieldset>
        </details>
        <button type="submit" className="primary-sm-btn" disabled={!ffmpeg || busy || isGenerating || !scenes.length}>Export MP4</button>
        {project.video_url && <a className="secondary-sm-btn" href={api.videoUrl(project.id)}>Download MP4</a>}
      </form>

      {isGenerating && (
        <div className="pipeline-banner" aria-live="polite">
          <div className="pipeline-banner-top">
            <strong>{project.stage.startsWith('render_') ? 'Rendering offline' : 'Generating your story'}…</strong>
            <span>
              {project.stage.replace(/_/g, ' ')} · {project.progress}%
            </span>
          </div>
          <div className="progress-track">
            <div
              className="progress-fill"
              style={{ width: `${Math.max(5, project.progress || 0)}%` }}
            />
          </div>
        </div>
      )}

      {project.status === 'failed' && project.error_message && (
        <div className="error-banner" role="alert">
          Generation failed: {project.error_message}
        </div>
      )}

      {project.status === 'ready' && project.error_message && (
        <div className="warning-banner" role="alert">
          ⚠ {project.error_message}
        </div>
      )}

      <div className="workspace-tabs" role="tablist">
        {[
          { id: 'player', label: 'Player' },
          { id: 'storyboard', label: `Storyboard (${scenes.length})` },
          { id: 'script', label: 'Script & Settings' },
          { id: 'captions', label: 'Captions (SRT)' },
          { id: 'log', label: 'Log' },
        ].map((item) => (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={tab === item.id}
            className={`tab-btn ${tab === item.id ? 'active' : ''}`}
            onClick={() => setTab(item.id)}
          >
            {item.label}
          </button>
        ))}
      </div>

      {tab === 'player' && <StudioPlayer key={project.id + project.video_url} project={project} />}

      {tab === 'storyboard' && (
        <div className="storyboard-tab">
          <div className="storyboard-toolbar">
            <p className="muted-text">
              Fine-tune narration, visual mood, camera motion, or order of each scene.
            </p>
            <div className="toolbar-btns">
              <button
                type="button"
                className="secondary-sm-btn"
                disabled={busy || isGenerating}
                onClick={() => handleGenerate({ rebuild_scenes: true })}
              >
                Auto-split from script
              </button>
              <button
                type="button"
                className="primary-sm-btn"
                onClick={() => setAddingScene((v) => !v)}
              >
                + Add scene
              </button>
            </div>
          </div>

          {addingScene && (
            <form className="scene-add-form" onSubmit={handleAddScene}>
              <div className="field-row">
                <input
                  required
                  minLength="2"
                  placeholder="Scene title"
                  className="telugu-text"
                  value={newScene.title}
                  onChange={(e) => setNewScene((s) => ({ ...s, title: e.target.value }))}
                />
                <input
                  type="number"
                  min="2"
                  max="60"
                  step="0.5"
                  value={newScene.duration}
                  onChange={(e) => setNewScene((s) => ({ ...s, duration: e.target.value }))}
                />
              </div>
              <textarea
                required
                minLength="4"
                className="telugu-text compact-textarea"
                placeholder="Scene narration..."
                value={newScene.narration}
                onChange={(e) => setNewScene((s) => ({ ...s, narration: e.target.value }))}
              />
              <div className="field-row">
                <select
                  value={newScene.mood}
                  onChange={(e) => setNewScene((s) => ({ ...s, mood: e.target.value }))}
                >
                  {MOODS.map((m) => (
                    <option key={m} value={m}>
                      Mood: {m}
                    </option>
                  ))}
                </select>
                <select
                  value={newScene.camera_motion}
                  onChange={(e) => setNewScene((s) => ({ ...s, camera_motion: e.target.value }))}
                >
                  {MOTIONS.map((m) => (
                    <option key={m} value={m}>
                      Motion: {m}
                    </option>
                  ))}
                </select>
              </div>
              <div className="inline-actions">
                <button type="submit" className="primary-sm-btn" disabled={busy}>
                  Save scene
                </button>
                <button
                  type="button"
                  className="secondary-sm-btn"
                  onClick={() => setAddingScene(false)}
                >
                  Cancel
                </button>
              </div>
            </form>
          )}

          <div className="scene-grid">
            {scenes.map((scene, index) => {
              const isEditing = editingSceneId === scene.id
              return (
                <article key={scene.id} className="scene-card">
                  <div className="scene-thumb">
                    {scene.image_url ? (
                      <img src={resolveMediaUrl(scene.image_url)} alt={scene.title} loading="lazy" />
                    ) : (
                      <span>Scene {index + 1}</span>
                    )}
                    <span className="scene-index-tag">#{index + 1}</span>
                    <span className="scene-dur-tag">{scene.duration}s</span>
                  </div>

                  {isEditing && sceneDraft ? (
                    <div className="scene-edit-body">
                      <input
                        className="telugu-text"
                        value={sceneDraft.title}
                        onChange={(e) =>
                          setSceneDraft((d) => ({ ...d, title: e.target.value }))
                        }
                      />
                      <textarea
                        className="telugu-text compact-textarea"
                        value={sceneDraft.narration}
                        onChange={(e) =>
                          setSceneDraft((d) => ({ ...d, narration: e.target.value }))
                        }
                      />
                      <div className="field-row">
                        <select
                          value={sceneDraft.mood}
                          onChange={(e) =>
                            setSceneDraft((d) => ({ ...d, mood: e.target.value }))
                          }
                        >
                          {MOODS.map((m) => (
                            <option key={m} value={m}>
                              {m}
                            </option>
                          ))}
                        </select>
                        <select
                          value={sceneDraft.camera_motion}
                          onChange={(e) =>
                            setSceneDraft((d) => ({ ...d, camera_motion: e.target.value }))
                          }
                        >
                          {MOTIONS.map((m) => (
                            <option key={m} value={m}>
                              {m}
                            </option>
                          ))}
                        </select>
                      </div>
                      <label className="checkbox-row compact-check">
                        <input
                          type="checkbox"
                          checked={sceneDraft.regenerate_visual}
                          onChange={(e) =>
                            setSceneDraft((d) => ({
                              ...d,
                              regenerate_visual: e.target.checked,
                            }))
                          }
                        />
                        <span>Re-render scene frame</span>
                      </label>
                      <div className="inline-actions">
                        <button
                          type="button"
                          className="primary-sm-btn"
                          disabled={busy}
                          onClick={() => saveSceneEdit(scene.id)}
                        >
                          Save
                        </button>
                        <button
                          type="button"
                          className="secondary-sm-btn"
                          onClick={() => {
                            setEditingSceneId(null)
                            setSceneDraft(null)
                          }}
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="scene-card-body">
                      <div className="scene-pills">
                        <span className="mood-pill">{scene.mood}</span>
                        <span className="motion-pill">{scene.camera_motion}</span>
                        {scene.audio_url && <span className="voice-pill">♪ VO</span>}
                      </div>
                      <h4 className="telugu-text">{scene.title}</h4>
                      <p className="telugu-text">{scene.narration}</p>
                      {scene.audio_url && (
                        <audio
                          controls
                          preload="none"
                          className="scene-audio-preview"
                          src={resolveMediaUrl(scene.audio_url)}
                        />
                      )}
                      <div className="scene-card-footer">
                        <div className="inline-actions">
                          <button
                            type="button"
                            className="icon-action-btn"
                            title="Move up"
                            disabled={index === 0 || busy}
                            onClick={() => handleMoveScene(index, -1)}
                          >
                            ↑
                          </button>
                          <button
                            type="button"
                            className="icon-action-btn"
                            title="Move down"
                            disabled={index === scenes.length - 1 || busy}
                            onClick={() => handleMoveScene(index, 1)}
                          >
                            ↓
                          </button>
                          <button
                            type="button"
                            className="secondary-xs-btn"
                            onClick={() => startEditScene(scene)}
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            className="secondary-xs-btn"
                            disabled={busy}
                            onClick={() => regenerateScene(scene.id)}
                          >
                            ↻ Frame
                          </button>
                        </div>
                        <button
                          type="button"
                          className="danger-xs-btn"
                          disabled={busy}
                          onClick={() => handleDeleteScene(scene.id)}
                        >
                          Remove
                        </button>
                      </div>
                    </div>
                  )}
                </article>
              )
            })}
          </div>
        </div>
      )}

      {tab === 'script' && (
        <div className="script-tab">
          <div className="field-row">
            <label>
              <span>Project title</span>
              <input
                className="telugu-text"
                value={settingsDraft.title}
                onChange={(e) =>
                  setSettingsDraft((d) => ({ ...d, title: e.target.value }))
                }
              />
            </label>
            <label>
              <span>Script language</span>
              <select
                value={settingsDraft.language}
                onChange={(e) =>
                  setSettingsDraft((d) => ({ ...d, language: e.target.value }))
                }
              >
                <option value="te">తెలుగు (Telugu)</option>
                <option value="en">English</option>
              </select>
            </label>
          </div>

          <div className="field-row">
            <label>
              <span>Duration</span>
              <select
                value={settingsDraft.duration}
                onChange={(e) =>
                  setSettingsDraft((d) => ({ ...d, duration: Number(e.target.value) }))
                }
              >
                <option value="15">15 seconds</option>
                <option value="30">30 seconds</option>
                <option value="60">60 seconds</option>
                <option value="90">90 seconds</option>
                <option value="120">120 seconds</option>
                <option value="180">180 seconds</option>
              </select>
            </label>

            <label>
              <span>Visual style</span>
              <select
                value={settingsDraft.style}
                onChange={(e) =>
                  setSettingsDraft((d) => ({ ...d, style: e.target.value }))
                }
              >
                {styleOptions.map((style) => (
                  <option key={style.id} value={style.id}>
                    {style.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="field-row">
            <label>
              <span>Voice profile</span>
              <select
                value={settingsDraft.voice}
                onChange={(e) =>
                  setSettingsDraft((d) => ({ ...d, voice: e.target.value }))
                }
              >
                {voiceOptions.map((voice) => (
                  <option key={voice.id} value={voice.id}>
                    {voice.label}
                  </option>
                ))}
              </select>
            </label>

            <label>
              <span>Aspect ratio</span>
              <select
                value={settingsDraft.aspect_ratio}
                onChange={(e) =>
                  setSettingsDraft((d) => ({ ...d, aspect_ratio: e.target.value }))
                }
              >
                {ratioOptions.map((ratio) => (
                  <option key={ratio.id} value={ratio.id}>
                    {ratio.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <label>
            <span>Master script</span>
            <textarea
              className="telugu-text"
              value={settingsDraft.script}
              onChange={(e) =>
                setSettingsDraft((d) => ({ ...d, script: e.target.value }))
              }
            />
          </label>
          <div className="inline-actions">
            <button
              type="button"
              className="primary-sm-btn"
              disabled={busy}
              onClick={handleSaveProjectMeta}
            >
              Save changes
            </button>
            <button
              type="button"
              className="secondary-sm-btn"
              disabled={busy || isGenerating}
              onClick={async () => {
                const ok = await handleSaveProjectMeta()
                if (ok) {
                  await handleGenerate({ rebuild_scenes: true })
                }
              }}
            >
              Save &amp; rebuild video
            </button>
          </div>
        </div>
      )}

      {tab === 'captions' && (
        <div className="captions-tab">
          <div className="storyboard-toolbar">
            <p className="muted-text">
              Synchronized SubRip (.srt) captions generated from your storyboard timing.
            </p>
            {project.captions_srt && (
              <a className="primary-sm-btn" href={api.captionsUrl(project.id)} download>
                ↓ Download .srt
              </a>
            )}
          </div>
          {project.captions_srt ? (
            <pre className="srt-preview telugu-text">{project.captions_srt}</pre>
          ) : (
            <div className="player-empty">
              <p>No captions generated yet. Run video generation to build subtitles.</p>
            </div>
          )}
        </div>
      )}

      {tab === 'log' && (
        <div className="captions-tab">
          <p className="muted-text" style={{ marginBottom: 12 }}>
            Latest generation pipeline log — shows visual, voiceover, and quota messages.
          </p>
          {project.latest_job?.log ? (
            <pre className="srt-preview">{project.latest_job.log}</pre>
          ) : (
            <div className="player-empty">
              <p>No generation log recorded for this project yet.</p>
            </div>
          )}
        </div>
      )}
    </section>
  )
}
