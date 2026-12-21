"""Runnable tour of the Podcast Production Platform.

Usage:  python examples/demo.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from podcast_platform import PodcastPlatform, handle_request
from podcast_platform.audio import analyze_samples, sine_tone
from podcast_platform.scheduling import next_publish_dates
from podcast_platform.transcripts import Transcript


def main() -> None:
    platform = PodcastPlatform()
    ids = platform.seed_demo()

    print("=== Platform report ===")
    print(platform.report_markdown())

    print("=== Summary ===")
    print(platform.summary())

    print("\n=== Search: 'audio models' ===")
    for result in platform.search("audio models"):
        print(f"- {result['title']} ({result['kind']}, score {result['score']})")

    print("\n=== API router: GET /analytics/summary ===")
    response = handle_request(platform, "GET", "/analytics/summary")
    print("status:", response["status"])
    print("total downloads:", response["data"]["total_downloads"])
    print("completion rate:", response["data"]["completion_rate"], "%")

    print("\n=== RSS feed (first 12 lines) ===")
    print("\n".join(platform.rss_feed(ids["show_id"]).splitlines()[:12]))

    print("\n=== Transcript statistics ===")
    transcript = Transcript.parse_plain(
        "[00:00] Alex: Welcome to Signals and Stories.\n"
        "[00:20] Priya: Thanks Alex, audio models learn patterns from sound.\n"
        "[00:45] Alex: Where should a beginner start today?")
    print(transcript.summary())

    print("\n=== Audio check (440 Hz test tone) ===")
    print(analyze_samples(sine_tone(440, 0.5, amplitude=0.5)))

    print("\n=== Next Wednesday publish dates ===")
    for day in next_publish_dates("2026-01-05", "wednesday", count=4):
        print("-", day.isoformat())

    print("\n=== Workflow progress ===")
    episode_id = ids["episode_ids"][0]
    print(platform.workflow.progress(episode_id))


if __name__ == "__main__":
    main()
