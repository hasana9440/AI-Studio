import { useEffect, useMemo, useRef, useState } from 'react'
import { resolveMediaUrl } from '../api'

function formatTime(seconds) {
  const safe = Math.max(0, Math.floor(seconds || 0))
  const m = Math.floor(safe / 60)
  const s = safe % 60
  return `${m}:${String(s).padStart(2, '0')}`
}

export default function StudioPlayer({ project }) {
  const scenes = project.scenes || []
  const timeline = useMemo(() => {
    let cursor = 0
    return scenes.map((scene) => {
      const dur = Math.max(1, Number(scene.duration) || 6)
      const start = cursor
      const end = cursor + dur
      cursor = end
      return { ...scene, start, end, dur }
    })
  }, [scenes])

  const totalDuration = useMemo(
    () => (timeline.length ? timeline[timeline.length - 1].end : project.duration || 0),
    [timeline, project.duration]
  )

  const [playing, setPlaying] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const [showCaptions, setShowCaptions] = useState(true)
  const [muted, setMuted] = useState(false)
  const [audioNotice, setAudioNotice] = useState('')
  const [mode, setMode] = useState(project.video_url ? 'mp4' : 'storyboard')

  const stageRef = useRef(null)
  const audioRef = useRef(null)
  const voiceAudioRef = useRef(null)
  const lastTickRef = useRef(null)

  useEffect(() => {
    setPlaying(false)
    setElapsed(0)
    setMode(project.video_url ? 'mp4' : 'storyboard')
  }, [project.id, project.video_url])

  useEffect(() => {
    if (!playing || mode !== 'storyboard' || totalDuration <= 0) {
      lastTickRef.current = null
      return undefined
    }

    let rafId
    const tick = (now) => {
      if (lastTickRef.current === null) {
        lastTickRef.current = now
      }
      const delta = (now - lastTickRef.current) / 1000
      lastTickRef.current = now

      setElapsed((prev) => {
        const next = prev + delta
        if (next >= totalDuration) {
          setPlaying(false)
          if (audioRef.current) {
            audioRef.current.pause()
            audioRef.current.currentTime = 0
          }
          return 0
        }
        return next
      })
      rafId = requestAnimationFrame(tick)
    }

    rafId = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(rafId)
  }, [playing, mode, totalDuration])

  const activeIndex = useMemo(() => {
    if (!timeline.length) return -1
    const found = timeline.findIndex((item) => elapsed >= item.start && elapsed < item.end)
    return found === -1 ? timeline.length - 1 : found
  }, [timeline, elapsed])

  const activeScene = activeIndex >= 0 ? timeline[activeIndex] : null

  useEffect(() => {
    const audio = audioRef.current
    const voiceAudio = voiceAudioRef.current
    if (audio) {
      audio.muted = muted
      audio.volume = activeScene?.audio_url ? 0.35 : 0.95
      if (playing && mode === 'storyboard') {
        if (audio.paused) {
          audio.play().catch((err) => {
            setAudioNotice(`Audio could not start automatically (${err.name}). Click Play or unmute.`)
          })
        }
      } else {
        audio.pause()
      }
    }
    if (voiceAudio) {
      voiceAudio.muted = muted
      voiceAudio.volume = 1.0
      if (playing && mode === 'storyboard' && activeScene?.audio_url) {
        const offset = Math.max(0, elapsed - (activeScene?.start || 0))
        if (Math.abs(voiceAudio.currentTime - offset) > 0.6) {
          voiceAudio.currentTime = offset
        }
        if (voiceAudio.paused) {
          voiceAudio.play().catch(() => {})
        }
      } else {
        voiceAudio.pause()
      }
    }
  }, [playing, muted, mode, activeScene?.id, activeScene?.audio_url])

  function seekTo(seconds) {
    const clamped = Math.max(0, Math.min(totalDuration, seconds))
    setElapsed(clamped)
    if (audioRef.current && Number.isFinite(audioRef.current.duration)) {
      audioRef.current.currentTime = Math.min(clamped, audioRef.current.duration)
    }
    const targetScene = timeline.find((item) => clamped >= item.start && clamped < item.end)
    if (voiceAudioRef.current && targetScene && targetScene.id === activeScene?.id) {
      try {
        voiceAudioRef.current.currentTime = Math.max(0, clamped - targetScene.start)
      } catch {
        // Ignore seek before metadata loaded
      }
    }
  }

  function togglePlay() {
    if (!timeline.length) return
    const willPlay = !playing
    setAudioNotice('')

    let startAt = elapsed
    if (willPlay && elapsed >= totalDuration - 0.1) {
      startAt = 0
      setElapsed(0)
    }

    // Start audio synchronously inside the user click gesture so browsers allow playback.
    if (willPlay && mode === 'storyboard') {
      const audio = audioRef.current
      if (audio) {
        audio.muted = muted
        audio.volume = activeScene?.audio_url ? 0.35 : 0.95
        try {
          if (Number.isFinite(audio.duration) && audio.duration > 0) {
            audio.currentTime = Math.min(startAt, audio.duration)
          }
        } catch {
          // Ignore seek before metadata loaded
        }
        const p = audio.play()
        if (p && typeof p.catch === 'function') {
          p.catch((err) => {
            setAudioNotice(`Browser blocked audio playback (${err.name}). Click Unmute or try again.`)
          })
        }
      }
      const voiceAudio = voiceAudioRef.current
      if (voiceAudio && activeScene?.audio_url) {
        voiceAudio.muted = muted
        voiceAudio.volume = 1.0
        const vOffset = Math.max(0, startAt - (activeScene?.start || 0))
        try {
          voiceAudio.currentTime = vOffset
        } catch {
          // Ignore seek before metadata loaded
        }
        voiceAudio.play().catch(() => {})
      }
    } else {
      audioRef.current?.pause()
      voiceAudioRef.current?.pause()
    }

    setPlaying(willPlay)
  }

  function stepScene(direction) {
    if (!timeline.length) return
    const nextIdx = Math.max(0, Math.min(timeline.length - 1, activeIndex + direction))
    seekTo(timeline[nextIdx].start)
  }

  function toggleFullscreen() {
    if (!stageRef.current) return
    if (document.fullscreenElement) {
      document.exitFullscreen().catch(() => {})
    } else {
      stageRef.current.requestFullscreen?.().catch(() => {})
    }
  }

  const ratioClass =
    project.aspect_ratio === '9:16'
      ? 'ratio-vertical'
      : project.aspect_ratio === '1:1'
        ? 'ratio-square'
        : 'ratio-wide'

  if (!scenes.length) {
    return (
      <div className="player-empty">
        <div className="empty-icon">▶</div>
        <h3>No scenes ready yet</h3>
        <p>Click &ldquo;Generate video&rdquo; to build storyboard frames, audio, and captions.</p>
      </div>
    )
  }

  return (
    <div className="studio-player">
      {project.video_url && (
        <div className="player-mode-switch">
          <button
            type="button"
            className={mode === 'storyboard' ? 'active' : ''}
            onClick={() => setMode('storyboard')}
          >
            Interactive Storyboard
          </button>
          <button
            type="button"
            className={mode === 'mp4' ? 'active' : ''}
            onClick={() => setMode('mp4')}
          >
            Rendered MP4
          </button>
        </div>
      )}

      {mode === 'mp4' && project.video_url ? (
        <div className={`player-stage ${ratioClass}`}>
          <video controls src={resolveMediaUrl(project.video_url)} className="native-video" />
        </div>
      ) : (
        <>
          <div className={`player-stage ${ratioClass}`} ref={stageRef}>
            {activeScene?.image_url ? (
              <img
                key={activeScene.id}
                src={resolveMediaUrl(activeScene.image_url)}
                alt={activeScene.title}
                className={`stage-image motion-${activeScene.camera_motion || 'slow-zoom-in'} ${
                  playing ? 'is-playing' : ''
                }`}
              />
            ) : (
              <div className="stage-placeholder">
                <strong className="telugu-text">{activeScene?.title}</strong>
                <span>Visual frame not generated yet</span>
              </div>
            )}

            <div className="stage-overlay-top">
              <span className="stage-pill">
                Scene {activeIndex + 1} / {timeline.length}
              </span>
              <span className="stage-pill subtle">
                {activeScene?.mood} · {activeScene?.camera_motion}
              </span>
            </div>

            {!playing && (
              <button
                type="button"
                className="stage-play-overlay"
                onClick={togglePlay}
                aria-label="Play storyboard video"
              >
                <span>▶</span>
              </button>
            )}

            {showCaptions && activeScene && (
              <div className="stage-caption telugu-text">{activeScene.narration}</div>
            )}
          </div>

          {project.audio_url && (
            <audio
              ref={audioRef}
              src={resolveMediaUrl(project.audio_url)}
              preload="metadata"
            />
          )}

          {activeScene?.audio_url && (
            <audio
              key={activeScene.audio_url}
              ref={voiceAudioRef}
              src={resolveMediaUrl(activeScene.audio_url)}
              preload="auto"
            />
          )}

          <div className="player-controls">
            <div className="timeline-segments" aria-label="Scene timeline">
              {timeline.map((item, idx) => {
                const widthPct = totalDuration > 0 ? (item.dur / totalDuration) * 100 : 0
                const fillPct =
                  elapsed >= item.end
                    ? 100
                    : elapsed <= item.start
                      ? 0
                      : ((elapsed - item.start) / item.dur) * 100
                return (
                  <button
                    key={item.id}
                    type="button"
                    className={`timeline-seg ${idx === activeIndex ? 'active' : ''}`}
                    style={{ width: `${widthPct}%` }}
                    title={`${idx + 1}. ${item.title} (${item.dur}s)`}
                    onClick={() => seekTo(item.start)}
                  >
                    <span className="timeline-seg-fill" style={{ width: `${fillPct}%` }} />
                  </button>
                )
              })}
            </div>

            <div className="controls-row">
              <div className="controls-left">
                <button type="button" className="ctrl-btn" onClick={() => stepScene(-1)} title="Previous scene">
                  ⏮
                </button>
                <button type="button" className="ctrl-btn play-main" onClick={togglePlay}>
                  {playing ? '⏸ Pause' : '▶ Play'}
                </button>
                <button type="button" className="ctrl-btn" onClick={() => stepScene(1)} title="Next scene">
                  ⏭
                </button>
                <span className="time-readout">
                  {formatTime(elapsed)} / {formatTime(totalDuration)}
                </span>
              </div>

              <div className="controls-right">
                <button
                  type="button"
                  className={`ctrl-chip ${showCaptions ? 'active' : ''}`}
                  onClick={() => setShowCaptions((v) => !v)}
                >
                  CC
                </button>
                <button
                  type="button"
                  className={`ctrl-chip ${!muted ? 'active' : ''}`}
                  onClick={() => setMuted((v) => !v)}
                  title={muted ? 'Unmute soundtrack' : 'Mute soundtrack'}
                >
                  {muted ? '🔇' : '🔊'}
                </button>
                <button type="button" className="ctrl-chip" onClick={toggleFullscreen} title="Fullscreen">
                  ⛶
                </button>
              </div>
            </div>

            {audioNotice && (
              <p className="player-mode-note" role="alert">{audioNotice}</p>
            )}

            {!project.video_url && (
              <p className="player-mode-note">
                {project.scenes?.some((s) => s.audio_url)
                  ? 'Playing interactive storyboard with voiceover narration, ambient soundtrack & Telugu captions.'
                  : 'Playing interactive storyboard with ambient soundtrack & Telugu captions. Add an ELEVENLABS_API_KEY in backend/.env for spoken Telugu narration, and install ffmpeg for standalone .mp4 export.'}
              </p>
            )}
          </div>
        </>
      )}
    </div>
  )
}
