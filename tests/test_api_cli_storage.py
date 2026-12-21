import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from podcast_platform import PodcastPlatform, handle_request
from podcast_platform.cli import main
from podcast_platform.storage import JsonRepository, rows_to_csv


class TestApiRouter(unittest.TestCase):
    def setUp(self):
        self.platform = PodcastPlatform()

    def test_create_show_and_episode_flow(self):
        created = handle_request(self.platform, "POST", "/shows", {
            "title": "Deep Dives", "description": "Long form interviews weekly.",
            "host": "Jordan Lee", "category": "education"})
        self.assertEqual(created["status"], 201)
        show_id = created["data"]["id"]
        episode = handle_request(self.platform, "POST", "/episodes", {
            "show_id": show_id, "title": "First Dive", "number": 1,
            "duration_seconds": 2400, "audio_url": "https://example.com/1.mp3"})
        self.assertEqual(episode["status"], 201)
        published = handle_request(
            self.platform, "POST", f"/episodes/{episode['data']['id']}/publish",
            {"publish_date": "2026-02-01"})
        self.assertEqual(published["data"]["status"], "published")
        listing = handle_request(self.platform, "GET", "/episodes?status=published")
        self.assertEqual(len(listing["data"]), 1)

    def test_rss_search_analytics_routes(self):
        self.platform.seed_demo()
        show_id = self.platform.shows.list_shows()[0].id
        rss = handle_request(self.platform, "GET", f"/shows/{show_id}/rss")
        self.assertEqual(rss["status"], 200)
        self.assertIn("<rss", rss["data"]["body"])
        results = handle_request(self.platform, "GET", "/search?q=audio")
        self.assertTrue(results["data"])
        analytics = handle_request(self.platform, "GET", "/analytics/summary")
        self.assertGreater(analytics["data"]["total_downloads"], 0)
        revenue = handle_request(self.platform, "GET", "/monetization/revenue")
        self.assertGreater(revenue["data"]["total_revenue"], 0)

    def test_error_routes(self):
        self.assertEqual(handle_request(self.platform, "GET", "/nope")["status"], 404)
        self.assertEqual(handle_request(self.platform, "GET", "/shows/missing")["status"], 404)
        bad = handle_request(self.platform, "POST", "/shows", {"title": "x"})
        self.assertEqual(bad["status"], 400)
        self.assertIn("error", bad)

    def test_transcript_route(self):
        self.platform.seed_demo()
        episode_id = self.platform.episodes.list_episodes()[0].id
        response = handle_request(
            self.platform, "POST", f"/episodes/{episode_id}/transcript",
            {"text": "[00:00] Alex: Hello and welcome.\n[00:05] Priya: Great to be here."})
        self.assertEqual(response["status"], 200)
        self.assertEqual(response["data"]["speakers"], ["Alex", "Priya"])


class TestPersistence(unittest.TestCase):
    def test_save_and_load_round_trip(self):
        platform = PodcastPlatform()
        platform.seed_demo()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.json"
            platform.save(path)
            loaded = PodcastPlatform.load(path)
        self.assertEqual(loaded.summary()["shows"], 1)
        self.assertEqual(loaded.summary()["episodes"], 2)
        self.assertGreater(loaded.summary()["total_revenue"], 0)
        self.assertTrue(loaded.search("audio"))

    def test_repository_backup_and_csv(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = JsonRepository(Path(folder) / "data.json")
            repo.save_collection("shows", [{"id": "show-1"}])
            self.assertEqual(repo.load_collection("shows"), [{"id": "show-1"}])
            backup = repo.backup()
            self.assertTrue(backup.exists())
            self.assertGreater(repo.size_bytes(), 0)
        csv_text = rows_to_csv([{"a": 1, "b": ["x", "y"]}])
        self.assertIn("x, y", csv_text)


class TestCli(unittest.TestCase):
    def run_cli(self, args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(args)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_demo_and_summary(self):
        with tempfile.TemporaryDirectory() as folder:
            db = str(Path(folder) / "db.json")
            code, out, _ = self.run_cli(["--db", db, "demo"])
            self.assertEqual(code, 0)
            self.assertIn("Podcast Production Platform Report", out)
            code, out, _ = self.run_cli(["--db", db, "summary"])
            self.assertEqual(json.loads(out)["episodes"], 2)
            code, out, _ = self.run_cli(["--db", db, "rss", "show-1"])
            self.assertIn("<rss", out)

    def test_create_flow_via_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            db = str(Path(folder) / "db.json")
            code, out, _ = self.run_cli([
                "--db", db, "create-show", "--title", "CLI Show",
                "--description", "A show created from the command line.",
                "--host", "Sam Ortiz"])
            self.assertEqual(code, 0)
            show_id = json.loads(out)["id"]
            code, out, _ = self.run_cli([
                "--db", db, "create-episode", "--show-id", show_id,
                "--title", "CLI Episode", "--duration", "30m",
                "--audio-url", "https://example.com/cli.mp3"])
            self.assertEqual(code, 0)
            episode_id = json.loads(out)["id"]
            code, out, _ = self.run_cli(["--db", db, "publish", episode_id])
            self.assertEqual(json.loads(out)["status"], "published")
            code, out, _ = self.run_cli(["--db", db, "search", "CLI"])
            self.assertTrue(json.loads(out))

    def test_schedule_audio_and_errors(self):
        code, out, _ = self.run_cli(["schedule", "--weekday", "monday",
                                     "--from", "2026-01-05", "--count", "2"])
        self.assertEqual(out.strip().splitlines(), ["2026-01-05", "2026-01-12"])
        code, out, _ = self.run_cli(["audio-check", "--seconds", "0.2"])
        self.assertEqual(json.loads(out)["quality"] in {"good", "quiet"}, True)
        with tempfile.TemporaryDirectory() as folder:
            db = str(Path(folder) / "db.json")
            code, _, err = self.run_cli(["--db", db, "rss", "missing"])
            self.assertEqual(code, 1)
            self.assertIn("error", err)


if __name__ == "__main__":
    unittest.main()
