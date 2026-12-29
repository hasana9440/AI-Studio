from __future__ import annotations

import math
import re
from typing import Any

import httpx

from app.core.config import settings

STUDIO_PRESETS: dict[str, Any] = {
    "styles": [
        {
            "id": "cinematic",
            "label": "Cinematic",
            "description": "Dramatic lighting, warm amber highlights, anamorphic depth.",
            "accent": "#ff5c35",
        },
        {
            "id": "documentary",
            "label": "Documentary",
            "description": "Crisp archival tones, measured pacing, journalistic framing.",
            "accent": "#3b82f6",
        },
        {
            "id": "dark",
            "label": "Dark mystery",
            "description": "Deep noir shadows, misty moonlight, suspenseful silhouettes.",
            "accent": "#8b5cf6",
        },
        {
            "id": "animated",
            "label": "Animated",
            "description": "Stylized layered illustration, vivid twilight palettes.",
            "accent": "#10b981",
        },
    ],
    "voices": [
        {
            "id": "rahasya-deep",
            "label": "Rahasya Deep",
            "description": "Low cinematic narrator suited for mystery hooks.",
        },
        {
            "id": "narrator-warm",
            "label": "Narrator Warm",
            "description": "Rich storytelling tone for emotional historical arcs.",
        },
        {
            "id": "mystery-whisper",
            "label": "Mystery Whisper",
            "description": "Hushed, eerie cadence built for midnight tales.",
        },
        {
            "id": "documentary-crisp",
            "label": "Documentary Crisp",
            "description": "Clear, authoritative voice for factual deep dives.",
        },
    ],
    "aspect_ratios": [
        {"id": "16:9", "label": "YouTube Wide (16:9)", "width": 1280, "height": 720},
        {"id": "9:16", "label": "Reels / Shorts (9:16)", "width": 720, "height": 1280},
        {"id": "1:1", "label": "Square Feed (1:1)", "width": 1080, "height": 1080},
    ],
    "tones": [
        {"id": "suspense", "label": "Suspense"},
        {"id": "dramatic", "label": "Dramatic"},
        {"id": "investigative", "label": "Investigative"},
        {"id": "mythological", "label": "Mythological"},
    ],
    "templates": [
        {
            "id": "golconda-tunnel",
            "title": "గోల్కొండ రహస్య సొరంగం",
            "subtitle": "Hidden underground passage beneath the ancient fort",
            "style": "dark",
            "duration": 60,
            "voice": "rahasya-deep",
            "aspect_ratio": "16:9",
            "language": "te",
            "script": (
                "రాత్రి పన్నెండు గంటల వేళ, గోల్కొండ కోట గోడల వెనుక ఒక వింత నిశ్శబ్దం ఆవరించింది. "
                "శతాబ్దాలుగా ఎవరూ తెరవని ఒక రాతి తలుపు ఆ చీకటిలో నెమ్మదిగా కదిలింది. "
                "ఆ సొరంగం లోపల నుండి చల్లని గాలి, పాతకాలపు గంటల శబ్దం వినిపించాయి. "
                "చరిత్రకారులు చెప్పుకునే ఆ రహస్య మార్గం నిజంగానే రాజుల ఖజానాకు దారితీస్తుందా? "
                "ఒక పరిశోధకుడి టార్చ్ వెలుగు గోడపై ఉన్న పాత తెలుగు శాసనాలపై పడింది. "
                "ఆ అక్షరాలు హెచ్చరించిన నిజం తెలిసిన క్షణమే, ఆ కోటలోని ప్రతి నీడ ఒక కథగా మారిపోయింది."
            ),
        },
        {
            "id": "midnight-bell",
            "title": "అర్ధరాత్రి మోగే ఆలయ గంట",
            "subtitle": "A deserted hilltop shrine whose bell still rings at 3 AM",
            "style": "cinematic",
            "duration": 60,
            "voice": "mystery-whisper",
            "aspect_ratio": "9:16",
            "language": "te",
            "script": (
                "ఆ కొండపై ఉన్న ఆలయానికి ఎవరూ వెళ్లడం మానేసి యాభై ఏళ్లు గడిచాయి. "
                "అయినా ప్రతి రాత్రి సరిగ్గా మూడు గంటలకు ఆ గర్భగుడిలోని గంట స్వయంగా మోగుతుంది. "
                "గ్రామస్తులు ఆ శబ్దాన్ని వినగానే తలుపులు మూసుకుని నిశ్శబ్దంగా ఉండిపోతారు. "
                "ఒక వర్షాకాలం రాత్రి, ఆ రహస్యాన్ని ఛేదించాలని ఒక యువకుడు మెట్లెక్కాడు. "
                "మెరుపు వెలుగులో ఆలయ ప్రాంగణం కనిపించినప్పుడు అతని గుండె ఒక్కసారిగా ఆగిపోయింది. "
                "ఆ గంట కింద ఎవరూ లేరు, కానీ దాని తాడు మాత్రం గాలిలో నెమ్మదిగా ఊగుతూనే ఉంది."
            ),
        },
        {
            "id": "forgotten-lighthouse",
            "title": "చీకటి తీరంలోని దీపస్తంభం",
            "subtitle": "An abandoned coastal beacon sending signals to nowhere",
            "style": "documentary",
            "duration": 90,
            "voice": "documentary-crisp",
            "aspect_ratio": "16:9",
            "language": "te",
            "script": (
                "బంగాళాఖాతం తీరంలో ఉన్న ఆ పాత దీపస్తంభం 1978లోనే మూసివేయబడింది. "
                "విద్యుత్ కనెక్షన్ కూడా లేని ఆ భవనం నుండి గడిచిన నెలలో మూడు సార్లు వెలుగు రేఖలు కనిపించాయి. "
                "మత్స్యకారులు ఆ సంకేతాన్ని గమనించి తీర రక్షక దళానికి సమాచారం అందించారు. "
                "రికార్డుల ప్రకారం ఆ రాత్రులలో అక్కడికి ఏ నౌకా ప్రయాణించలేదు. "
                "నిపుణుల బృందం లోపలికి వెళ్లినప్పుడు, పాత లెన్స్ చుట్టూ తాజాగా వేసిన నూనె జాడలు కనిపించాయి. "
                "ఆ పాత లాగ్‌బుక్ చివరి పేజీలో ఎవరో రాసిన ఒకే ఒక్క వాక్యం అందరినీ ఆలోచనలో పడేసింది."
            ),
        },
        {
            "id": "hidden-manuscript",
            "title": "అదృశ్య తాళపత్ర గ్రంథం",
            "subtitle": "The vanished palm-leaf manuscript predicting eclipse mysteries",
            "style": "animated",
            "duration": 60,
            "voice": "narrator-warm",
            "aspect_ratio": "1:1",
            "language": "te",
            "script": (
                "ఒక ప్రాచీన గ్రంథాలయపు చీకటి గదిలో వందల ఏళ్ల నాటి తాళపత్ర గ్రంథం దాగి ఉండేది. "
                "ఆకాశంలో సంపూర్ణ గ్రహణం ఏర్పడే ప్రతిసారీ ఆ పుటలలోని రేఖలు కొత్త అర్థాలను చూపేవని పెద్దలు చెప్పేవారు. "
                "ఒక రోజు ఉదయం ఆ పెట్టె తెరిచి చూసినప్పుడు గ్రంథం మాయమైపోయింది. "
                "కానీ దాని స్థానంలో నక్షత్రాల నమూనా గీసిన ఒక రాగి ఫలకం మాత్రమే మిగిలి ఉంది. "
                "ఆ గణిత రహస్యం ఒక పురాతన నక్షత్రశాల స్థానాన్ని సూచిస్తుందని శాస్త్రవేత్తలు గుర్తించారు. "
                "నేటికీ ఆ చివరి పేజీ ఎక్కడుందో ఎవరికీ తెలియని ఒక అద్భుత రహస్యంగా మిగిలిపోయింది."
            ),
        },
    ],
}

_MOOD_KEYWORDS: dict[str, tuple[str, ...]] = {
    "eerie": (
        "దెయ్యం", "నీడ", "చీకటి", "గంట", "అర్ధరాత్రి", "గాలి", "భయం",
        "shadow", "ghost", "midnight", "dark", "eerie", "haunt", "whisper", "fog",
    ),
    "tension": (
        "ఆగిపోయింది", "హెచ్చరిక", "సైరన్", "తప్పించు", "వెంటాడి", "వేగంగా", "అకస్మాత్తుగా",
        "danger", "warning", "escape", "run", "chase", "sudden", "alarm", "heartbeat",
    ),
    "reveal": (
        "నిజం", "గుర్తించారు", "బయటపడింది", "కనిపించింది", "అర్థం", "తాళపత్ర", "శాసనం",
        "truth", "reveal", "discovered", "found", "secret", "proof", "message", "clue",
    ),
    "dramatic": (
        "రాజు", "కోట", "యుద్ధం", "చరిత్ర", "తుఫాను", "మెరుపు", "ఖజానా",
        "king", "fort", "storm", "lightning", "history", "treasure", "power", "empire",
    ),
    "calm": (
        "ఆకాశం", "నక్షత్ర", "నది", "సముద్రం", "శాంతి", "సూర్య", "ప్రశాంత",
        "sky", "stars", "river", "ocean", "peace", "dawn", "calm", "quiet",
    ),
}

_STYLE_VISUAL_HINTS: dict[str, str] = {
    "cinematic": "35mm anamorphic lens, golden-amber rim light, volumetric haze, film grain",
    "documentary": "naturalistic archival lighting, clean composition, crisp texture, subtle vignette",
    "dark": "deep obsidian noir shadows, cold cyan moonlight, misty atmosphere, high contrast",
    "animated": "stylized painterly illustration, layered parallax silhouettes, rich twilight colors",
}

_CAMERA_MOTIONS_BY_MOOD: dict[str, list[str]] = {
    "mystery": ["slow-zoom-in", "ken-burns", "pan-right"],
    "eerie": ["slow-zoom-in", "tilt-up", "static-pulse"],
    "tension": ["pan-left", "slow-zoom-in", "static-pulse"],
    "reveal": ["slow-zoom-out", "ken-burns", "tilt-up"],
    "dramatic": ["ken-burns", "tilt-up", "pan-right"],
    "calm": ["slow-zoom-out", "pan-left", "pan-right"],
}

_SCENE_LABELS_TE = [
    "ప్రారంభ దృశ్యం",
    "రహస్య సంకేతం",
    "నీడల అన్వేషణ",
    "అనుమానపు క్షణం",
    "కీలక ఆధారం",
    "నిజం వెలుగులోకి",
    "ఉత్కంఠభరిత మలుపు",
    "తుది రహస్యం",
]

_SCENE_LABELS_EN = [
    "Opening Hook",
    "Strange Signal",
    "Into the Shadows",
    "Rising Doubt",
    "Hidden Clue",
    "The Reveal",
    "Final Twist",
    "Unresolved Echo",
]


def _contains_telugu(text: str) -> bool:
    return any("\u0C00" <= ch <= "\u0C7F" for ch in text)


def _split_into_sentences(script: str) -> list[str]:
    normalized = re.sub(r"\r\n?", "\n", script.strip())
    raw_parts = re.split(r"(?<=[.!?।])\s+|\n+", normalized)
    sentences = [part.strip() for part in raw_parts if part and part.strip()]

    if not sentences:
        return [normalized] if normalized else []

    # Merge tiny fragments into neighbors so every scene feels substantial.
    merged: list[str] = []
    for sentence in sentences:
        if merged and len(sentence) < 28:
            merged[-1] = f"{merged[-1]} {sentence}"
        else:
            merged.append(sentence)

    return merged


def _infer_mood(text: str, index: int, total: int) -> str:
    lowered = text.lower()
    scores: dict[str, int] = {}
    for mood, keywords in _MOOD_KEYWORDS.items():
        hits = sum(1 for kw in keywords if kw in lowered)
        if hits:
            scores[mood] = hits

    if scores:
        return max(scores.items(), key=lambda item: item[1])[0]

    if index == 0:
        return "mystery"
    if index == total - 1:
        return "reveal"
    cycle = ["mystery", "eerie", "tension", "dramatic", "reveal"]
    return cycle[index % len(cycle)]


# Rich Telugu -> English visual subject dictionary for context-accurate image prompts.
_TELUGU_VISUAL_TERMS: list[tuple[tuple[str, ...], str]] = [
    (("గోల్కొండ",), "historic Golconda Fort massive granite ramparts in Hyderabad"),
    (("కోట",), "ancient Indian stone fortress walls and watchtowers"),
    (("సొరంగం", "మార్గం"), "dark underground secret stone tunnel corridor receding into shadow"),
    (("రాతి తలుపు", "తలుపు"), "heavy ancient carved stone doorway slightly ajar revealing misty darkness"),
    (("ఖజానా",), "hidden royal underground treasure chamber with stone pillars and dust motes"),
    (("టార్చ్", "వెలుగు", "దీపం"), "warm beam of flickering flashlight and oil torch cutting through thick darkness"),
    (("శాసనం", "శాసనాల", "అక్షర"), "close-up of ancient carved Telugu stone inscriptions illuminated by warm lantern light"),
    (("పరిశోధకు",), "historian explorer seen from behind holding a flashlight in dark ruins"),
    (("ఆలయ", "గర్భగుడి"), "ancient South Indian stone temple sanctum silhouetted in misty night"),
    (("గంట",), "weathered antique brass temple bell hanging from wooden beam in fog"),
    (("తాడు",), "thick worn hemp rope swaying slowly in misty dim light"),
    (("దీపస్తంభం",), "abandoned weathered coastal lighthouse on rocky cliff under dark storm sky"),
    (("బంగాళాఖాతం", "సముద్ర", "తీర"), "dramatic dark ocean waves crashing against misty rocky shoreline at night"),
    (("నౌక",), "distant lone ship silhouette on foggy dark sea"),
    (("మత్స్యకారు",), "fishermen silhouettes standing on misty night beach looking at horizon"),
    (("లెన్స్", "నూనె"), "close-up of antique brass lighthouse fresnel glass lens with glistening oil"),
    (("లాగ్", "పుస్తక", "పేజీ"), "weathered old leather logbook opened on wooden desk under dim lamp"),
    (("తాళపత్ర", "గ్రంథం"), "ancient Indian palm-leaf manuscript inside an ornate dark wooden box"),
    (("గ్రంథాలయ",), "ancient dimly lit library filled with towering wooden shelves and dust"),
    (("రాగి ఫలకం",), "engraved antique copper plate showing intricate star constellations"),
    (("గ్రహణం",), "dramatic total solar eclipse corona glowing in dark twilight sky"),
    (("నక్షత్ర", "ఆకాశం"), "expansive starry night sky above ancient stone observatory ruins"),
    (("వర్ష", "మెరుపు"), "heavy monsoon rainstorm with bright lightning illuminating stone steps"),
    (("కొండ",), "steep misty rocky hilltop trail disappearing into low clouds at night"),
    (("గ్రామం", "గ్రామస్తు"), "quiet rural South Indian village lane with clay tile roofs in foggy midnight"),
    (("యువకుడు",), "lone young Indian man wearing a shawl climbing wet stone steps at night"),
    (("రాత్రి", "అర్ధరాత్రి", "పన్నెండు", "మూడు"), "midnight blue moonlight and drifting low fog"),
    (("నీడ", "చీకటి"), "long dramatic shadows stretching across ancient weathered stone floor"),
    (("గాలి",), "swirling mist and wind sweeping through ancient stone arches"),
    (("నిశ్శబ్దం",), "still eerie atmosphere with floating dust particles in dim shafts of light"),
]

_MOOD_CAMERA_ANGLES: dict[str, str] = {
    "mystery": "atmospheric wide establishing shot, deep volumetric fog, dramatic negative space",
    "eerie": "moody low-angle cinematic shot, dim cold moonlight, drifting mist, haunting silence",
    "tension": "tight suspenseful dynamic angle, sharp diagonal shadows, high contrast lighting",
    "reveal": "dramatic close-to-medium reveal shot, warm golden light shaft emerging from darkness",
    "dramatic": "sweeping epic composition, dramatic storm clouds, chiaroscuro rim lighting",
    "calm": "serene nocturnal wide shot, soft moonlight reflections, balanced composition",
}


def build_english_visual_prompt(narration: str, mood: str, style: str, index: int) -> str:
    """Convert Telugu or English narration into a clean, concrete English cinematic image prompt."""
    style_hint = _STYLE_VISUAL_HINTS.get(style, _STYLE_VISUAL_HINTS["cinematic"])
    angle_hint = _MOOD_CAMERA_ANGLES.get(mood, _MOOD_CAMERA_ANGLES["mystery"])
    lowered = narration.lower()

    matched_subjects: list[str] = []
    for keywords, description in _TELUGU_VISUAL_TERMS:
        if any(kw in lowered for kw in keywords):
            if description not in matched_subjects:
                matched_subjects.append(description)
        if len(matched_subjects) >= 3:
            break

    # If script is in English, keep a short cleaned slice directly.
    if not matched_subjects and not _contains_telugu(narration):
        clean_en = re.sub(r"[^a-zA-Z0-9 ,.'-]", " ", narration)
        clean_en = re.sub(r"\s+", " ", clean_en).strip()[:120]
        subject_text = clean_en or "ancient mysterious stone ruins at midnight"
    elif matched_subjects:
        subject_text = ", ".join(matched_subjects)
    else:
        fallback_subjects = [
            "ancient Indian stone ruins shrouded in midnight fog",
            "flickering lantern inside a secret historic corridor",
            "weathered carved stone archway illuminated by moonlight",
            "mysterious shadowy temple courtyard under cloudy night sky",
        ]
        subject_text = fallback_subjects[index % len(fallback_subjects)]

    medium = (
        "stylized painterly cinematic illustration, rich twilight colors, detailed environment art"
        if style == "animated"
        else "photorealistic cinematic film still, ultra detailed, shot on 35mm lens, shallow depth of field"
    )
    return (
        f"{medium}, {subject_text}, {angle_hint}, {style_hint}, "
        "no text, no words, no watermark, no subtitles, no border"
    )


def _build_visual_prompt(narration: str, mood: str, style: str, index: int) -> str:
    return build_english_visual_prompt(narration, mood, style, index)


def split_script_into_scenes(
    script: str,
    target_duration: int = 60,
    style: str = "cinematic",
) -> list[dict[str, Any]]:
    sentences = _split_into_sentences(script)
    if not sentences:
        return []

    max_scenes = max(3, min(10, round(target_duration / 8)))
    grouped: list[str] = []

    if len(sentences) <= max_scenes:
        grouped = sentences
    else:
        chunk_size = math.ceil(len(sentences) / max_scenes)
        for i in range(0, len(sentences), chunk_size):
            grouped.append(" ".join(sentences[i : i + chunk_size]))

    total_scenes = len(grouped)
    is_te = _contains_telugu(script)
    labels = _SCENE_LABELS_TE if is_te else _SCENE_LABELS_EN

    weights = [max(len(chunk), 25) for chunk in grouped]
    weight_sum = sum(weights)

    min_scene_dur = 4.0
    if min_scene_dur * total_scenes > target_duration:
        min_scene_dur = max(2.0, target_duration / total_scenes)

    raw_durations = [
        max(min_scene_dur, (w / weight_sum) * target_duration) for w in weights
    ]
    scale = target_duration / sum(raw_durations)
    durations = [round(d * scale, 1) for d in raw_durations]
    # Ensure exact sum matches target_duration.
    drift = round(target_duration - sum(durations), 1)
    if durations:
        durations[-1] = round(max(2.0, durations[-1] + drift), 1)

    scenes: list[dict[str, Any]] = []
    for idx, chunk in enumerate(grouped):
        mood = _infer_mood(chunk, idx, total_scenes)
        motions = _CAMERA_MOTIONS_BY_MOOD.get(mood, ["slow-zoom-in"])
        camera_motion = motions[idx % len(motions)]
        label = labels[idx] if idx < len(labels) else f"Scene {idx + 1}"

        scenes.append(
            {
                "scene_index": idx,
                "title": label,
                "narration": chunk,
                "visual_prompt": _build_visual_prompt(chunk, mood, style, idx),
                "camera_motion": camera_motion,
                "mood": mood,
                "duration": durations[idx],
            }
        )

    return scenes


def _format_srt_timestamp(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hours, remainder = divmod(ms_total, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def build_srt_captions(scenes: list[dict[str, Any]]) -> str:
    blocks: list[str] = []
    cursor = 0.0
    cue_num = 1

    for scene in scenes:
        duration = max(1.0, float(scene.get("duration", 6.0)))
        narration = str(scene.get("narration", "")).strip()
        if not narration:
            cursor += duration
            continue

        words = narration.split()
        max_words_per_cue = 10
        chunks = [
            " ".join(words[i : i + max_words_per_cue])
            for i in range(0, len(words), max_words_per_cue)
        ] or [narration]

        chunk_dur = duration / len(chunks)
        for chunk in chunks:
            start = cursor
            end = cursor + max(chunk_dur * 0.9, chunk_dur - 0.12)
            blocks.append(
                f"{cue_num}\n"
                f"{_format_srt_timestamp(start)} --> {_format_srt_timestamp(end)}\n"
                f"{chunk}\n"
            )
            cursor += chunk_dur
            cue_num += 1

    return "\n".join(blocks).strip() + ("\n" if blocks else "")


def _generate_local_script(
    topic: str,
    style: str,
    duration: int,
    tone: str,
    language: str,
) -> tuple[str, str]:
    clean_topic = topic.strip().rstrip(".")
    target_beats = max(4, min(8, round(duration / 12)))

    if language == "en":
        title = f"The Mystery of {clean_topic}"
        beats = [
            f"Deep into the night, a quiet whisper began surrounding {clean_topic}.",
            f"For decades, locals avoided speaking about what truly happened near {clean_topic}.",
            f"Old records reveal three unexplained signals recorded at exactly midnight.",
            f"When investigators finally stepped inside, the air turned bitterly cold.",
            f"Hidden beneath layers of dust lay a clue nobody expected to find.",
            f"Every shadow aligned to point toward one unforgettable truth.",
            f"A single line scratched into the stone changed the entire timeline.",
            f"Even today, the echo of {clean_topic} remains an unsolved mystery.",
        ]
        return title, " ".join(beats[:target_beats])

    tone_openers = {
        "suspense": f"రాత్రి చీకటి కమ్ముకున్న వేళ, {clean_topic} చుట్టూ ఒక అంతుచిక్కని నిశ్శబ్దం ఆవరించింది.",
        "dramatic": f"కాలగర్భంలో దాగిపోయిన {clean_topic} కథ ఈనాటికీ ప్రతి ఒక్కరినీ ఆశ్చర్యపరుస్తుంది.",
        "investigative": f"{clean_topic} వెనుక ఉన్న నిజాన్ని వెలికితీయడానికి పరిశోధకులు ఎన్నో ఏళ్లుగా ప్రయత్నించారు.",
        "mythological": f"పురాతన గాథలలో పేర్కొన్న {clean_topic} రహస్యం సాధారణ మానవ ఊహకు అందనిది.",
    }

    style_lines = {
        "cinematic": "వెన్నెల వెలుగులో ఆ ప్రదేశం ఒక సినిమా దృశ్యంలా మారిపోయి, ప్రతి నీడ ఒక కొత్త ప్రశ్నను రేకెత్తించింది.",
        "documentary": "పాత రికార్డులు, ప్రత్యక్ష సాక్షుల మాటలు గమనిస్తే ఇందులో ఏదో బలమైన ఆధారం ఉన్నట్టు స్పష్టంగా తెలుస్తోంది.",
        "dark": "చల్లని గాలి, దూరం నుండి వినిపించే వింత శబ్దాలు ఆ రాత్రిని మరింత భయానకంగా మార్చాయి.",
        "animated": "ఆ ప్రదేశంలో కనిపించే రంగుల వెలుగులు, పురాతన చిత్రాలు ఒక మాయా ప్రపంచాన్ని తలపించాయి.",
    }

    title = f"{clean_topic} రహస్యం"
    beats = [
        tone_openers.get(tone, tone_openers["suspense"]),
        style_lines.get(style, style_lines["cinematic"]),
        f"అక్కడ జరిగిన మూడు వింత సంఘటనలు గ్రామస్తులను తీవ్ర భయాందోళనకు గురిచేశాయి.",
        "లోపలికి అడుగుపెట్టిన వెంటనే, పాతకాలపు గోడలపై ఉన్న రహస్య సంకేతాలు వెలుగులో కనిపించాయి.",
        "ఆ సంకేతాలను ఒక్కొక్కటిగా జోడించినప్పుడు ఎవరూ ఊహించని ఒక భయంకర నిజం బయటపడింది.",
        "చివరికి ఆ ఆధారం చూపించిన మార్గం శతాబ్దాలుగా మూసిఉన్న మరొక రహస్య తలుపు దగ్గరకు తీసుకెళ్లింది.",
        "ఆ తలుపు వెనుక ఏముందో తెలుసుకునే లోపే, గాలి దీపాలన్నీ ఒక్కసారిగా ఆరిపోయాయి.",
        f"ఈనాటికీ {clean_topic} గురించి ఎవరు మాట్లాడినా, ఆ చివరి ప్రశ్నకు సమాధానం మాత్రం దొరకడం లేదు.",
    ]
    return title, " ".join(beats[:target_beats])


def _try_openai_script(
    topic: str, style: str, duration: int, tone: str, language: str
) -> tuple[str, str] | None:
    if not settings.openai_api_key:
        return None
    lang_label = "Telugu (తెలుగు script only)" if language == "te" else "English"
    prompt = (
        f"Write a short, compelling {tone} storytelling script in {lang_label} for a "
        f"{duration}-second {style} mystery video about: {topic}.\n"
        "Respond with line 1 as the title (plain text) and the remaining lines as narration sentences."
    )
    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.8,
                },
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"].strip()
            lines = [line.strip() for line in content.splitlines() if line.strip()]
            if len(lines) >= 2:
                title = lines[0].lstrip("#").strip()[:110]
                script = " ".join(lines[1:])
                return title, script
    except Exception:
        return None
    return None


def _try_gemini_script(
    topic: str, style: str, duration: int, tone: str, language: str
) -> tuple[str, str] | None:
    if not settings.gemini_api_key:
        return None
    lang_label = "Telugu (తెలుగు script only)" if language == "te" else "English"
    prompt = (
        f"Write a short, compelling {tone} storytelling script in {lang_label} for a "
        f"{duration}-second {style} mystery video about: {topic}.\n"
        "Line 1 must be the video title. Remaining lines must be narration sentences."
    )
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.0-flash:generateContent?key={settings.gemini_api_key}"
    )
    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}]},
            )
            resp.raise_for_status()
            content = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            lines = [line.strip() for line in content.splitlines() if line.strip()]
            if len(lines) >= 2:
                title = lines[0].lstrip("#").strip()[:110]
                script = " ".join(lines[1:])
                return title, script
    except Exception:
        return None
    return None


def generate_story_script(
    topic: str,
    style: str = "cinematic",
    duration: int = 60,
    tone: str = "suspense",
    language: str = "te",
) -> dict[str, Any]:
    provider = "local-telugu-engine"
    result = _try_openai_script(topic, style, duration, tone, language)
    if result is not None:
        provider = "openai"
    else:
        result = _try_gemini_script(topic, style, duration, tone, language)
        if result is not None:
            provider = "gemini"
        else:
            result = _generate_local_script(topic, style, duration, tone, language)

    title, script = result
    scenes = split_script_into_scenes(script, target_duration=duration, style=style)
    return {
        "title": title,
        "script": script,
        "style": style,
        "duration": duration,
        "language": language,
        "tone": tone,
        "provider": provider,
        "estimated_scenes": len(scenes),
        "word_count": len(script.split()),
    }
