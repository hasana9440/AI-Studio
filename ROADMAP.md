# Roadmap

1. **Local export implemented.** Saved assets, 24 fps H.264/AAC, motion, narration timeline, volume, clipping protection, optional Telugu captions, ZIP, SRT, download, progress and failure handling. Limitations include scene-based caption estimates, no automatic voice generation offline, one export at a time, and retained older renders consuming disk. A canceled process can leave temporary files. Only referenced assets enter ZIP.
2. **Voice, pending approval.** Research Telugu coverage, quality, licenses and usage terms for eSpeak NG, Piper and Edge TTS. Add provider selection, recording upload, caching, preview, speed and individual regeneration.
3. **Cinematic effects.** Add optional transitions, grading, atmosphere, sound effects and improved motion.
4. **Hybrid media.** Validate uploads, trim and fit clips, track licenses and reuse assets. Verify stock provider terms before integration.
5. **Real video.** Evaluate open models and optional free GPU availability. Design import from authorized external rendering environments with offline fallback. Current laptop cannot realistically run large video models.
6. **Story planning.** Explore small local language models, Telugu context, continuity, camera direction and separation of fact, legend and fiction.
7. **Editor.** Add track editing, drag and drop, undo, recovery, autosave and a render queue.

Cross-phase work includes finer cache invalidation and retrying only failed scenes. Keep the existing local workflow functional at every step.
