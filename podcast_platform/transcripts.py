"""Transcript parsing, conversion (SRT/VTT/plain), search and statistics."""
from __future__ import annotations

import re
from collections import Counter

from .models import TranscriptLine
from .utils import format_duration, word_count
from .validation import ValidationError

_PLAIN = re.compile(r"^\[?(\d{1,2}:\d{2}(?::\d{2})?)\]?\s+([^:]{1,60}):\s*(.+)$")
_SRT_TIME = re.compile(
    r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})")


def _clock_to_seconds(clock: str) -> float:
    parts = [int(p) for p in clock.split(":")]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    return parts[0] * 3600 + parts[1] * 60 + parts[2]


def _srt_timestamp(seconds: float, separator: str = ",") -> str:
    total_ms = int(round(seconds * 1000))
    hours, remainder = divmod(total_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{separator}{millis:03d}"


class Transcript:
    def __init__(self, lines=None):
        self.lines: list[TranscriptLine] = list(lines or [])

    def __len__(self):
        return len(self.lines)

    @classmethod
    def parse_plain(cls, text: str) -> "Transcript":
        """Parse lines like '[01:23] Host: Welcome back' or '01:23 Host: ...'."""
        lines = []
        for raw in str(text).splitlines():
            raw = raw.strip()
            if not raw:
                continue
            match = _PLAIN.match(raw)
            if not match:
                raise ValidationError("transcript", f"cannot parse line: {raw!r}")
            start = _clock_to_seconds(match.group(1))
            lines.append(TranscriptLine(start, start, match.group(2).strip(),
                                        match.group(3).strip()))
        for index, line in enumerate(lines):
            if index + 1 < len(lines):
                line.end_seconds = lines[index + 1].start_seconds
            else:
                line.end_seconds = line.start_seconds + max(2.0, word_count(line.text) / 2.5)
        return cls(lines)

    @classmethod
    def parse_srt(cls, text: str, default_speaker: str = "Speaker") -> "Transcript":
        blocks = re.split(r"\n\s*\n", str(text).strip())
        lines = []
        for block in blocks:
            if not block.strip():
                continue
            match = _SRT_TIME.search(block)
            if not match:
                raise ValidationError("transcript", f"missing SRT timing in block: {block[:60]!r}")
            groups = [int(g) for g in match.groups()]
            start = groups[0] * 3600 + groups[1] * 60 + groups[2] + groups[3] / 1000
            end = groups[4] * 3600 + groups[5] * 60 + groups[6] + groups[7] / 1000
            body = block[match.end():].strip().replace("\n", " ")
            speaker, spoken = default_speaker, body
            if ":" in body[:60]:
                candidate, rest = body.split(":", 1)
                if len(candidate.split()) <= 4:
                    speaker, spoken = candidate.strip(), rest.strip()
            lines.append(TranscriptLine(start, end, speaker, spoken))
        return cls(lines)

    @classmethod
    def parse_vtt(cls, text: str, default_speaker: str = "Speaker") -> "Transcript":
        cleaned = re.sub(r"^WEBVTT.*$", "", str(text), flags=re.MULTILINE)
        cleaned = re.sub(r"<v\s+([^>]+)>", r"\1: ", cleaned)
        cleaned = re.sub(r"</?[^>]+>", "", cleaned)
        return cls.parse_srt(cleaned.replace(".", ",", 1000), default_speaker) \
            if "-->" in cleaned else cls([])

    def add_line(self, start_seconds, speaker, text, end_seconds=None) -> TranscriptLine:
        line = TranscriptLine(float(start_seconds),
                              float(end_seconds if end_seconds is not None
                                    else start_seconds + 5),
                              str(speaker).strip(), str(text).strip())
        if not line.speaker or not line.text:
            raise ValidationError("transcript", "speaker and text are required")
        self.lines.append(line)
        self.lines.sort(key=lambda item: item.start_seconds)
        return line

    def to_plain(self) -> str:
        return "\n".join(f"[{format_duration(line.start_seconds)}] {line.speaker}: {line.text}"
                         for line in self.lines)

    def to_srt(self) -> str:
        blocks = []
        for index, line in enumerate(self.lines, start=1):
            blocks.append(f"{index}\n{_srt_timestamp(line.start_seconds)} --> "
                          f"{_srt_timestamp(line.end_seconds)}\n{line.speaker}: {line.text}")
        return "\n\n".join(blocks) + ("\n" if blocks else "")

    def to_vtt(self) -> str:
        blocks = ["WEBVTT", ""]
        for line in self.lines:
            blocks.append(f"{_srt_timestamp(line.start_seconds, '.')} --> "
                          f"{_srt_timestamp(line.end_seconds, '.')}")
            blocks.append(f"<v {line.speaker}>{line.text}</v>")
            blocks.append("")
        return "\n".join(blocks)

    def speakers(self) -> list:
        return list(dict.fromkeys(line.speaker for line in self.lines))

    def full_text(self) -> str:
        return " ".join(line.text for line in self.lines)

    def total_words(self) -> int:
        return word_count(self.full_text())

    def duration_seconds(self) -> float:
        return max((line.end_seconds for line in self.lines), default=0.0)

    def speaking_time(self) -> dict:
        totals: dict[str, float] = {}
        for line in self.lines:
            totals[line.speaker] = round(totals.get(line.speaker, 0.0) + line.duration_seconds, 2)
        return totals

    def speaking_share(self) -> dict:
        totals = self.speaking_time()
        grand = sum(totals.values()) or 1.0
        return {speaker: round(seconds / grand * 100, 1) for speaker, seconds in totals.items()}

    def search(self, query: str) -> list:
        needle = str(query).strip().lower()
        if not needle:
            return []
        return [line.to_dict() for line in self.lines if needle in line.text.lower()]

    def word_frequency(self, limit: int = 20, min_length: int = 4) -> list:
        stop = {"that", "this", "with", "from", "have", "your", "about", "there",
                "would", "their", "what", "when", "were", "been", "they", "them"}
        words = [w.lower() for w in re.findall(r"[A-Za-z']+", self.full_text())
                 if len(w) >= min_length and w.lower() not in stop]
        return Counter(words).most_common(limit)

    def readability(self) -> dict:
        text = self.full_text()
        sentences = [s for s in re.split(r"[.!?]+", text) if s.strip()]
        words = self.total_words()
        average = round(words / len(sentences), 2) if sentences else 0.0
        label = "easy" if average <= 14 else "moderate" if average <= 20 else "dense"
        return {"words": words, "sentences": len(sentences),
                "average_sentence_words": average, "label": label}

    def chapters(self, every_seconds: int = 600) -> list:
        if every_seconds <= 0:
            raise ValidationError("every_seconds", "must be positive")
        chapters, next_mark = [], 0.0
        for line in self.lines:
            if line.start_seconds >= next_mark:
                chapters.append({"start_seconds": line.start_seconds,
                                 "start_label": format_duration(line.start_seconds),
                                 "title": " ".join(line.text.split()[:6])})
                next_mark = line.start_seconds + every_seconds
        return chapters

    def summary(self) -> dict:
        return {"lines": len(self.lines), "speakers": self.speakers(),
                "words": self.total_words(), "duration_seconds": self.duration_seconds(),
                "speaking_share": self.speaking_share(), "readability": self.readability()}
