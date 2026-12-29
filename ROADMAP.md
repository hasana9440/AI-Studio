# Roadmap

1. **Local export implemented.** Saved assets, 24 fps H.264/AAC, motion, narration timeline, volume, clipping protection, optional Telugu captions, ZIP, SRT, download, progress and failure handling. Limitations include scene-based caption estimates, one export at a time, and retained older renders consuming disk. A canceled process can leave temporary files. Only referenced assets enter ZIP.
2. **Cinematic motion implemented.** Optional eased camera moves, dissolves, fades, color grades, moving atmospheric layers, vignette, grain and transition sound. Saved images remain still sources.
3. **Hybrid media.** Validate uploads, trim and fit clips, track licenses and reuse assets. Verify stock provider terms before integration.
4. **Voice.** Basic offline eSpeak NG speech added to fix missing narration. Research higher quality voices and verify terms. Add recording, caching and regeneration.
5. **Real video.** Evaluate open models and optional free GPU availability. Design import from authorized external rendering environments with offline fallback. Current laptop cannot realistically run large video models.
6. **Story planning.** Explore small local language models, Telugu context, continuity, camera direction and separation of fact, legend and fiction.
7. **Editor.** Add track editing, drag and drop, undo, recovery, autosave and a render queue.

Cross-phase work includes finer cache invalidation and retrying only failed scenes. Keep the existing local workflow functional at every step.
