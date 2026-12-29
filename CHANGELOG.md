# Changelog

## 2026-12-29 · Phase 1

- Separated explicit MP4 export from generation. Replaced the ambient-only encoder with sequential motion clips and a synchronized, peak-adjusted narration track, configurable ambience and a limiter.
- Added offline export controls, 360/720/1080 short-edge presets, quality selection, caption size and placement, progress, native playback and attachment download.
- Restricted project bundles to referenced assets including MP3. Removed job diagnostics from bundle metadata. Invalidate old video links after edits, regeneration, interruptions and failed exports. Preserve prior media using unique names.
- External AI now requires explicit opt-in. Scene edits default to retaining images. Edited narration unlinks obsolete voice clips without deleting files.
- Added Windows imageio-ffmpeg fallback and isolated render verification with synthetic audio and optional copies of saved media. No schema migration or paid service.
