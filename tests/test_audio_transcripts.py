import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from podcast_platform.audio import (analyze_samples, apply_gain,
                                    clipping_count, detect_silence_ranges,
                                    fade_envelope, mix_tracks, normalize,
                                    peak_level, read_wav_samples, rms_level,
                                    silence_ratio, sine_tone, trim_silence,
                                    waveform_peaks, write_wav_samples)
from podcast_platform.transcripts import Transcript

PLAIN = """[00:00] Alex: Welcome to the show about audio models.
[00:10] Priya: Thanks Alex, audio models learn from sound.
[00:25] Alex: Let us start with the basics today."""


class TestTranscripts(unittest.TestCase):
    def setUp(self):
        self.transcript = Transcript.parse_plain(PLAIN)

    def test_parse_plain(self):
        self.assertEqual(len(self.transcript), 3)
        self.assertEqual(self.transcript.speakers(), ["Alex", "Priya"])
        self.assertGreater(self.transcript.total_words(), 15)
        self.assertGreater(self.transcript.duration_seconds(), 25)

    def test_speaking_share_and_search(self):
        share = self.transcript.speaking_share()
        self.assertAlmostEqual(sum(share.values()), 100.0, delta=1.0)
        self.assertEqual(len(self.transcript.search("audio models")), 2)
        self.assertEqual(self.transcript.search(""), [])

    def test_srt_round_trip(self):
        srt = self.transcript.to_srt()
        self.assertIn("-->", srt)
        parsed = Transcript.parse_srt(srt)
        self.assertEqual(len(parsed), 3)
        self.assertEqual(parsed.speakers(), ["Alex", "Priya"])

    def test_vtt_output(self):
        vtt = self.transcript.to_vtt()
        self.assertTrue(vtt.startswith("WEBVTT"))
        self.assertIn("<v Alex>", vtt)

    def test_readability_frequency_chapters(self):
        info = self.transcript.readability()
        self.assertIn(info["label"], {"easy", "moderate", "dense"})
        words = dict(self.transcript.word_frequency())
        self.assertIn("audio", words)
        chapters = self.transcript.chapters(every_seconds=10)
        self.assertGreaterEqual(len(chapters), 2)


class TestAudio(unittest.TestCase):
    def test_tone_analysis(self):
        samples = sine_tone(440, 0.5, amplitude=0.5)
        info = analyze_samples(samples)
        self.assertAlmostEqual(info["duration_seconds"], 0.5, places=2)
        self.assertAlmostEqual(info["peak"], 0.5, delta=0.01)
        self.assertEqual(info["clipping_samples"], 0)
        self.assertIn(info["quality"], {"good", "quiet"})

    def test_levels_and_gain(self):
        samples = [0.0, 0.5, -0.5, 1.0]
        self.assertEqual(peak_level(samples), 1.0)
        self.assertGreater(rms_level(samples), 0.5)
        self.assertEqual(clipping_count(samples), 1)
        louder = apply_gain([0.25], 6.0)
        self.assertAlmostEqual(louder[0], 0.5, delta=0.02)
        normalized = normalize([0.1, -0.2], target_peak=0.8)
        self.assertAlmostEqual(peak_level(normalized), 0.8, places=3)

    def test_silence_handling(self):
        samples = [0.0] * 100 + [0.5] * 100 + [0.0] * 100
        self.assertAlmostEqual(silence_ratio(samples), 2 / 3, delta=0.01)
        self.assertEqual(len(trim_silence(samples)), 100)
        ranges = detect_silence_ranges(samples, sample_rate=100, min_seconds=0.5)
        self.assertEqual(len(ranges), 2)

    def test_waveform_fade_mix(self):
        peaks = waveform_peaks(sine_tone(220, 0.2, amplitude=0.8), buckets=10)
        self.assertLessEqual(len(peaks), 10)
        self.assertTrue(all(0 <= p <= 0.81 for p in peaks))
        envelope = fade_envelope(10, 5, 5)
        self.assertEqual(envelope[0], 0.0)
        self.assertGreater(envelope[5], 0.5)
        mixed = mix_tracks([[0.5, 0.5], [0.5, -0.5]])
        self.assertEqual(mixed, [1.0, 0.0])

    def test_wav_round_trip(self):
        samples = sine_tone(330, 0.1, amplitude=0.4)
        with tempfile.TemporaryDirectory() as folder:
            path = write_wav_samples(Path(folder) / "tone.wav", samples)
            loaded, rate = read_wav_samples(path)
        self.assertEqual(rate, 44100)
        self.assertEqual(len(loaded), len(samples))
        self.assertAlmostEqual(peak_level(loaded), 0.4, delta=0.01)


if __name__ == "__main__":
    unittest.main()
