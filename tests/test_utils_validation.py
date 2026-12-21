import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from podcast_platform.config import PlatformConfig
from podcast_platform.utils import (add_days, chunked, days_between,
                                    estimate_file_size_mb, extract_hashtags,
                                    format_duration, parse_duration,
                                    percentage_change, reading_time_minutes,
                                    slugify, truncate, word_count)
from podcast_platform.validation import (ValidationError, validate_category,
                                         validate_email, validate_language,
                                         validate_rating, validate_slug,
                                         validate_tags, validate_url)


class TestUtils(unittest.TestCase):
    def test_slugify(self):
        self.assertEqual(slugify("Signals & Stories!"), "signals-stories")
        self.assertEqual(slugify("  Hello   World  "), "hello-world")
        self.assertEqual(slugify("!!!"), "untitled")

    def test_format_duration(self):
        self.assertEqual(format_duration(0), "00:00")
        self.assertEqual(format_duration(65), "01:05")
        self.assertEqual(format_duration(3723), "1:02:03")
        with self.assertRaises(ValueError):
            format_duration(-1)

    def test_parse_duration(self):
        self.assertEqual(parse_duration(90), 90)
        self.assertEqual(parse_duration("01:30"), 90)
        self.assertEqual(parse_duration("1:02:03"), 3723)
        self.assertEqual(parse_duration("45m"), 2700)
        self.assertEqual(parse_duration("1h30m"), 5400)
        with self.assertRaises(ValueError):
            parse_duration("soon")

    def test_text_helpers(self):
        self.assertEqual(word_count("one two three"), 3)
        self.assertEqual(truncate("hello world", 8), "hello...")
        self.assertEqual(truncate("short", 20), "short")
        self.assertGreater(reading_time_minutes("word " * 180), 0.9)

    def test_dates_and_numbers(self):
        self.assertEqual(add_days("2026-01-01", 7).isoformat(), "2026-01-08")
        self.assertEqual(days_between("2026-01-01", "2026-01-11"), 10)
        self.assertEqual(percentage_change(100, 150), 50.0)
        self.assertEqual(percentage_change(0, 5), 100.0)
        self.assertEqual(chunked([1, 2, 3, 4, 5], 2), [[1, 2], [3, 4], [5]])

    def test_hashtags_and_file_size(self):
        self.assertEqual(extract_hashtags("Hi #Audio #audio #Tech"), ["audio", "tech"])
        self.assertAlmostEqual(estimate_file_size_mb(3600, 128), 57.6, places=1)


class TestValidation(unittest.TestCase):
    def test_email(self):
        self.assertEqual(validate_email("Host@Example.COM"), "host@example.com")
        with self.assertRaises(ValidationError):
            validate_email("not-an-email")

    def test_url(self):
        self.assertTrue(validate_url("https://example.com/feed.xml"))
        self.assertEqual(validate_url("", allow_empty=True), "")
        with self.assertRaises(ValidationError):
            validate_url("example.com/no-scheme")

    def test_category_language_slug(self):
        self.assertEqual(validate_category("True Crime"), "true-crime")
        self.assertEqual(validate_language("EN-us"), "en")
        self.assertEqual(validate_slug("my-show-2"), "my-show-2")
        with self.assertRaises(ValidationError):
            validate_category("astrology")
        with self.assertRaises(ValidationError):
            validate_slug("Not A Slug")

    def test_rating_and_tags(self):
        self.assertEqual(validate_rating(4.5), 4.5)
        with self.assertRaises(ValidationError):
            validate_rating(9)
        self.assertEqual(validate_tags("Audio, tech, audio"), ["audio", "tech"])
        self.assertEqual(validate_tags(None), [])


class TestConfig(unittest.TestCase):
    def test_defaults_and_urls(self):
        config = PlatformConfig.from_dict({"base_url": "https://example.com/"})
        self.assertEqual(config.base_url, "https://example.com")
        self.assertEqual(config.feed_url("my-show"),
                         "https://example.com/shows/my-show/feed.xml")
        self.assertIn("/episodes/ep-1", config.episode_url("my-show", "ep-1"))

    def test_invalid_config(self):
        with self.assertRaises(ValidationError):
            PlatformConfig.from_dict({"publish_weekday": 9})
        with self.assertRaises(ValidationError):
            PlatformConfig.from_dict({"currency": "DOLLARS"})


if __name__ == "__main__":
    unittest.main()
