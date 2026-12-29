import { useState } from 'react'
import { api } from '../api'

export default function ComposerPanel({
  capabilities,
  form,
  setForm,
  presets,
  credits,
  saving,
  error,
  onSubmit,
  onNotify,
}) {
  const [aiOpen, setAiOpen] = useState(false)
  const [aiTopic, setAiTopic] = useState('')
  const [aiTone, setAiTone] = useState('suspense')
  const [generatingScript, setGeneratingScript] = useState(false)
  const [previewScenes, setPreviewScenes] = useState(null)
  const [loadingPreview, setLoadingPreview] = useState(false)

  const styles = presets?.styles || [
    { id: 'cinematic', label: 'Cinematic' },
    { id: 'documentary', label: 'Documentary' },
    { id: 'dark', label: 'Dark mystery' },
    { id: 'animated', label: 'Animated' },
  ]
  const voices = presets?.voices || [
    { id: 'rahasya-deep', label: 'Rahasya Deep' },
    { id: 'narrator-warm', label: 'Narrator Warm' },
    { id: 'mystery-whisper', label: 'Mystery Whisper' },
    { id: 'documentary-crisp', label: 'Documentary Crisp' },
  ]
  const ratios = presets?.aspect_ratios || [
    { id: '16:9', label: 'YouTube Wide (16:9)' },
    { id: '9:16', label: 'Reels / Shorts (9:16)' },
    { id: '1:1', label: 'Square Feed (1:1)' },
  ]
  const tones = presets?.tones || [
    { id: 'suspense', label: 'Suspense' },
    { id: 'dramatic', label: 'Dramatic' },
    { id: 'investigative', label: 'Investigative' },
    { id: 'mythological', label: 'Mythological' },
  ]

  function updateField(event) {
    const { name, value, type, checked } = event.target
    setForm((current) => ({
      ...current,
      [name]: type === 'checkbox' ? checked : name === 'duration' ? Number(value) : value,
    }))
    if (name === 'script' || name === 'duration' || name === 'style') {
      setPreviewScenes(null)
    }
  }

  async function handleGenerateScript() {
    if (aiTopic.trim().length < 3) {
      onNotify?.('Enter a topic with at least 3 characters.', 'error')
      return
    }
    setGeneratingScript(true)
    try {
      const result = await api.generateScript({
        topic: aiTopic.trim(),
        style: form.style,
        duration: form.duration,
        tone: aiTone,
        language: form.language,
      })
      setForm((current) => ({
        ...current,
        title: result.title,
        script: result.script,
      }))
      setPreviewScenes(null)
      setAiOpen(false)
      onNotify?.(
        `Generated ${result.estimated_scenes}-scene script via ${result.provider}.`,
        'success'
      )
    } catch (err) {
      onNotify?.(err.message, 'error')
    } finally {
      setGeneratingScript(false)
    }
  }

  async function handlePreviewScenes() {
    if (form.script.trim().length < 10) {
      onNotify?.('Write at least 10 characters of script to preview scenes.', 'error')
      return
    }
    setLoadingPreview(true)
    try {
      const items = await api.previewScenes({
        script: form.script,
        duration: form.duration,
        style: form.style,
      })
      setPreviewScenes(items)
    } catch (err) {
      onNotify?.(err.message, 'error')
    } finally {
      setLoadingPreview(false)
    }
  }

  const wordCount = form.script.trim() ? form.script.trim().split(/\s+/).length : 0
  const tts = credits?.tts
  const creditWarning =
    tts && form.auto_generate
      ? tts.status === 'exhausted' || tts.status === 'quota_exceeded'
        ? tts.message
        : tts.remaining_characters != null && form.script.length > tts.remaining_characters
          ? `Your script exceeds the remaining online voice credits. Offline speech will be attempted.`
          : tts.status === 'unauthorized'
            ? tts.message
            : ''
      : ''

  return (
    <section className="panel composer" id="create">
      <div className="section-heading">
        <div>
          <p className="step-label">NEW PROJECT</p>
          <h2>Create a story</h2>
        </div>
        <button
          type="button"
          className="ai-toggle-btn"
          onClick={() => setAiOpen((open) => !open)}
        >
          ✦ {aiOpen ? 'Close AI Writer' : 'AI Script Writer'}
        </button>
      </div>

      {aiOpen && (
        <div className="ai-drawer">
          <div className="ai-drawer-head">
            <strong>Generate a mystery script</strong>
            <span>Creates title &amp; scene-ready narration</span>
          </div>
          <div className="ai-drawer-grid">
            <input
              value={aiTopic}
              onChange={(e) => setAiTopic(e.target.value)}
              placeholder={
                form.language === 'te'
                  ? 'e.g. చీకటి కోటలోని రహస్యం or ancient temple bell'
                  : 'e.g. the vanished lighthouse keeper'
              }
            />
            <select value={aiTone} onChange={(e) => setAiTone(e.target.value)}>
              {tones.map((tone) => (
                <option key={tone.id} value={tone.id}>
                  {tone.label}
                </option>
              ))}
            </select>
            <button
              type="button"
              className="secondary-accent-btn"
              onClick={handleGenerateScript}
              disabled={generatingScript}
            >
              {generatingScript ? 'Writing…' : 'Generate'}
            </button>
          </div>
        </div>
      )}

      {error && (
        <div className="error-banner" role="alert">
          {error}
        </div>
      )}

      {creditWarning && (
        <div className="warning-banner" role="alert">
          ⚠ {creditWarning}
        </div>
      )}

      {capabilities && (
        <p className="workspace-meta">
          {capabilities.visual_engine === 'pillow-cinema-renderer'
            ? 'Offline illustrations · Limited scene types' : capabilities.visual_engine}
          {' / '}
          {capabilities.telugu_neural && form.language === 'te' && capabilities.tts_provider !== 'elevenlabs'
            ? 'Telugu Tiny-Voca (offline female voice)'
            : capabilities.tts_provider === 'espeak-ng' ? 'Offline speech · eSpeak NG (synthetic)'
            : capabilities.tts_provider === 'ambient-synth' ? 'Background audio only · Speech unavailable'
            : capabilities.tts_provider}
        </p>
      )}
      <form onSubmit={onSubmit}>
        <label>
          <span>Project title</span>
          <input
            name="title"
            className="telugu-text"
            value={form.title}
            onChange={updateField}
            placeholder="e.g. చీకటి కోటలోని రహస్యం"
            minLength="3"
            maxLength="120"
            required
          />
        </label>

        <label>
          <div className="label-row">
            <span>{form.language === 'te' ? 'Telugu script' : 'English script'}</span>
            <select
              name="language"
              className="inline-select"
              value={form.language}
              onChange={updateField}
              aria-label="Script language"
            >
              <option value="te">తెలుగు (Telugu)</option>
              <option value="en">English</option>
            </select>
          </div>
          <textarea
            name="script"
            className="telugu-text"
            value={form.script}
            onChange={updateField}
            placeholder={
              form.language === 'te'
                ? 'మీ కథను ఇక్కడ తెలుగులో రాయండి...'
                : 'Write your mystery narration here...'
            }
            minLength="10"
            maxLength="5000"
            required
          />
          <div className="script-meta-row">
            <button
              type="button"
              className="text-action-btn"
              onClick={handlePreviewScenes}
              disabled={loadingPreview}
            >
              {loadingPreview ? 'Analyzing…' : 'Preview scene breakdown'}
            </button>
            <small className="character-count">
              {wordCount} words · {form.script.length}/5000 chars
            </small>
          </div>
        </label>

        {previewScenes && (
          <div className="scene-preview-strip">
            <div className="preview-strip-head">
              <strong>Estimated {previewScenes.length} scenes</strong>
              <button
                type="button"
                className="text-action-btn"
                onClick={() => setPreviewScenes(null)}
              >
                Hide
              </button>
            </div>
            <div className="preview-scene-list">
              {previewScenes.map((scene) => (
                <div key={scene.scene_index} className="preview-scene-chip">
                  <span className="preview-scene-num">#{scene.scene_index + 1}</span>
                  <div>
                    <strong className="telugu-text">{scene.title}</strong>
                    <small>
                      {scene.duration}s · {scene.mood} · {scene.camera_motion}
                    </small>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="field-row">
          <label>
            <span>Duration</span>
            <select name="duration" value={form.duration} onChange={updateField}>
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
            <select name="style" value={form.style} onChange={updateField}>
              {styles.map((style) => (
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
            <select name="voice" value={form.voice} onChange={updateField}>
              {voices.map((voice) => (
                <option key={voice.id} value={voice.id}>
                  {voice.label}
                </option>
              ))}
            </select>
          </label>

          <label>
            <span>Aspect ratio</span>
            <select name="aspect_ratio" value={form.aspect_ratio} onChange={updateField}>
              {ratios.map((ratio) => (
                <option key={ratio.id} value={ratio.id}>
                  {ratio.label}
                </option>
              ))}
            </select>
          </label>
        </div>

        <label className="checkbox-row">
          <input
            type="checkbox"
            name="auto_generate"
            checked={form.auto_generate}
            onChange={updateField}
          />
          <span>Auto-generate storyboard visuals, ambient soundtrack &amp; SRT captions</span>
        </label>

        <button className="create-button" type="submit" disabled={saving}>
          {saving
            ? 'Creating project…'
            : form.auto_generate
              ? 'Create & generate video'
              : 'Save as draft'}
          <span>→</span>
        </button>
      </form>
    </section>
  )
}
