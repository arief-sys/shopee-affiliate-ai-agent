"""On-screen dynamic caption builder & ASS subtitle writer (mobile-safe vertical format)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Set

from shopee_studio.models.audio import VoiceoverMetadata
from shopee_studio.models.production import CaptionCue, CaptionWord, OnScreenCaptionTrack
from shopee_studio.models.script import VideoScript

_HIGHLIGHT_KEYWORDS: Set[str] = {
    "waterproof",
    "taslan",
    "dakron",
    "hoodie",
    "gratis",
    "stainless",
    "vacuum",
    "insulated",
    "anti",
    "air",
    "angin",
    "cek",
    "link",
    "afiliasi",
    "shopee",
    "asahi",
    "furing",
    "outdoor",
}


def _should_highlight(word: str) -> bool:
    clean = re.sub(r"[^a-zA-Z0-9]", "", word).lower()
    if not clean:
        return False
    if clean in _HIGHLIGHT_KEYWORDS:
        return True
    if any(ch.isdigit() for ch in clean):
        return True
    return False


def _format_ass_time(seconds: float) -> str:
    sec = max(0.0, seconds)
    hours = int(sec // 3600)
    minutes = int((sec % 3600) // 60)
    secs = int(sec % 60)
    centis = int(round((sec - int(sec)) * 100))
    if centis >= 100:
        secs += 1
        centis -= 100
    if secs >= 60:
        minutes += 1
        secs -= 60
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"


def build_caption_track(
    voiceover: VoiceoverMetadata,
    script: VideoScript,
    *,
    words_per_cue: int = 5,
    mobile_safe_zone: str = "bottom_margin_22pct",
) -> OnScreenCaptionTrack:
    """Create word-timed mobile-safe cues aligned to real VoiceoverMetadata segment spans."""
    cues: List[CaptionCue] = []
    cue_id = 1

    for seg in voiceover.segments:
        raw_words = [w for w in seg.text.split() if w.strip()]
        if not raw_words:
            continue
        seg_dur = max(0.2, seg.end_sec - seg.start_sec)
        word_dur = seg_dur / len(raw_words)

        word_items: List[CaptionWord] = []
        for idx, token in enumerate(raw_words):
            w_start = round(seg.start_sec + idx * word_dur, 3)
            w_end = round(min(seg.end_sec, w_start + max(0.05, word_dur)), 3)
            if w_end <= w_start:
                w_end = round(w_start + 0.05, 3)
            word_items.append(
                CaptionWord(
                    word=token,
                    start_sec=w_start,
                    end_sec=w_end,
                    highlight=_should_highlight(token),
                )
            )

        for i in range(0, len(word_items), max(1, words_per_cue)):
            chunk = word_items[i : i + max(1, words_per_cue)]
            cues.append(
                CaptionCue(
                    cue_id=cue_id,
                    text=" ".join(w.word for w in chunk),
                    start_sec=chunk[0].start_sec,
                    end_sec=chunk[-1].end_sec,
                    words=chunk,
                )
            )
            cue_id += 1

    return OnScreenCaptionTrack(
        language=script.language,
        mobile_safe_zone=mobile_safe_zone,
        cues=cues,
    )


def write_ass_subtitles(
    track: OnScreenCaptionTrack,
    output_ass: Path,
    *,
    width: int = 1080,
    height: int = 1920,
    margin_v: int = 420,
    font_name: str = "Arial",
    font_size: int = 62,
) -> Path:
    """Write a high-contrast mobile-safe ASS v4+ subtitle file with gold keyword highlighting."""
    dst = Path(output_ass)
    dst.parent.mkdir(parents=True, exist_ok=True)

    header = "\n".join(
        [
            "[Script Info]",
            "Title: Shopee Affiliate AI Studio Captions",
            "ScriptType: v4.00+",
            f"PlayResX: {width}",
            f"PlayResY: {height}",
            "WrapStyle: 0",
            "ScaledBorderAndShadow: yes",
            "",
            "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
            f"Style: Default,{font_name},{font_size},&H00FFFFFF,&H0000D7FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,80,80,{margin_v},1",
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        ]
    )

    events: List[str] = []
    for cue in track.cues:
        start_str = _format_ass_time(cue.start_sec)
        end_str = _format_ass_time(cue.end_sec)
        if cue.words:
            rendered_tokens = []
            for w in cue.words:
                safe_w = w.word.replace("{", "(").replace("}", ")")
                if w.highlight:
                    rendered_tokens.append(rf"{{\c&H00D7FF&}}{safe_w}{{\r}}")
                else:
                    rendered_tokens.append(safe_w)
            text = " ".join(rendered_tokens)
        else:
            text = cue.text.replace("{", "(").replace("}", ")")
        events.append(f"Dialogue: 0,{start_str},{end_str},Default,,0,0,0,,{text}")

    dst.write_text(header + "\n" + "\n".join(events) + "\n", encoding="utf-8")
    return dst
