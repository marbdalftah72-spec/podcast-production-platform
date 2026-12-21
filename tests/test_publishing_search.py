import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from podcast_platform import PodcastPlatform
from podcast_platform.publishing import (episode_notes, generate_json_feed,
                                         generate_rss, generate_sitemap,
                                         social_post)
from podcast_platform.reporting import (episodes_csv, platform_report_markdown,
                                        report_html, revenue_report_markdown,
                                        show_report_markdown)
from podcast_platform.scheduling import (add_business_days, days_until,
                                         find_conflicts, month_calendar,
                                         next_publish_dates,
                                         production_deadlines,
                                         suggest_recording_slots,
                                         weekday_number)
from podcast_platform.search import SearchIndex, tokenize
from podcast_platform.workflow import STAGES, WorkflowService


class SeededCase(unittest.TestCase):
    def setUp(self):
        self.platform = PodcastPlatform()
        self.ids = self.platform.seed_demo()
        self.show = self.platform.shows.get_show(self.ids["show_id"])
        self.episodes = self.platform.episodes.list_episodes()


class TestPublishing(SeededCase):
    def test_rss_is_valid_xml_with_items(self):
        rss = generate_rss(self.show, self.episodes, self.platform.config)
        root = ET.fromstring(rss)
        items = root.findall("./channel/item")
        self.assertEqual(len(items), 2)
        self.assertIn("Signals and Stories", rss)
        self.assertIn("audio/mpeg", rss)

    def test_rss_excludes_drafts(self):
        draft = self.platform.create_episode(
            self.show.id, title="Unreleased Draft Episode", number=99,
            duration_seconds=600, audio_url="https://example.com/d.mp3")
        rss = self.platform.rss_feed(self.show.id)
        self.assertNotIn(draft.title, rss)

    def test_json_feed_and_sitemap(self):
        feed = generate_json_feed(self.show, self.episodes, self.platform.config)
        self.assertEqual(len(feed["items"]), 2)
        self.assertEqual(feed["items"][0]["attachments"][0]["mime_type"], "audio/mpeg")
        sitemap = generate_sitemap([self.show], self.episodes, self.platform.config)
        ET.fromstring(sitemap)
        self.assertIn("signals-and-stories", sitemap)

    def test_notes_and_social_post(self):
        episode = self.episodes[0]
        guests = [self.platform.guests.get_guest(g) for g in episode.guest_ids]
        notes = episode_notes(episode, self.show, guests)
        self.assertIn("## Chapters", notes)
        self.assertIn("Priya Nair", notes)
        post = social_post(episode, self.show)
        self.assertLessEqual(len(post), 280)
        self.assertIn("New episode", post)


class TestReporting(SeededCase):
    def test_show_and_platform_reports(self):
        report = show_report_markdown(self.show, self.episodes,
                                      self.platform.analytics.summary())
        self.assertIn("# Signals and Stories", report)
        self.assertIn("published", report)
        platform_report = platform_report_markdown(self.platform.summary())
        self.assertIn("Shows: 1", platform_report)

    def test_csv_html_revenue(self):
        csv_text = episodes_csv(self.episodes)
        self.assertIn("title", csv_text.splitlines()[0])
        self.assertEqual(len(csv_text.strip().splitlines()), 3)
        html = report_html("Report", "# Title\n\n- one item\n\nSome text.")
        self.assertIn("<h1>Title</h1>", html)
        revenue = revenue_report_markdown(self.platform.monetization.revenue_by_sponsor())
        self.assertIn("Northwind Audio", revenue)


class TestScheduling(unittest.TestCase):
    def test_next_publish_dates(self):
        dates = next_publish_dates("2026-01-05", "wednesday", count=3)  # a Monday
        self.assertEqual([d.isoformat() for d in dates],
                         ["2026-01-07", "2026-01-14", "2026-01-21"])
        self.assertEqual(weekday_number("fri"), 4)

    def test_business_days_and_deadlines(self):
        self.assertEqual(add_business_days("2026-01-02", 1).isoformat(), "2026-01-05")
        deadlines = production_deadlines("2026-01-14")
        self.assertEqual(deadlines["record_by"], "2026-01-07")
        self.assertEqual(days_until("2026-01-10", today="2026-01-01"), 9)

    def test_conflicts_and_slots(self):
        events = [{"title": "Record A", "start": "2026-01-05T10:00", "end": "2026-01-05T11:00"},
                  {"title": "Record B", "start": "2026-01-05T10:30", "end": "2026-01-05T11:30"},
                  {"title": "Edit", "start": "2026-01-05T13:00", "end": "2026-01-05T14:00"}]
        conflicts = find_conflicts(events)
        self.assertEqual(len(conflicts), 1)
        slots = suggest_recording_slots("2026-01-05", events[:1], slot_minutes=60)
        self.assertTrue(slots)
        self.assertNotIn("2026-01-05T10:00:00", [s["start"] for s in slots])

    def test_month_calendar(self):
        calendar_map = month_calendar(2026, 1, [
            {"title": "Launch", "publish_date": "2026-01-06"}])
        self.assertEqual(calendar_map["2026-01-06"], ["Launch"])
        self.assertEqual(len(calendar_map), 31)


class TestSearchAndWorkflow(SeededCase):
    def test_tokenize_and_search_ranking(self):
        self.assertNotIn("the", tokenize("the audio models"))
        results = self.platform.search("audio models")
        self.assertTrue(results)
        self.assertEqual(results[0]["kind"], "episode")

    def test_index_suggest_related_remove(self):
        index = SearchIndex()
        index.add_document("a", "Audio Models", "neural audio models listen", "episode")
        index.add_document("b", "Cooking Basics", "simple recipes for home", "episode")
        self.assertIn("audio", index.suggest("aud"))
        self.assertEqual(index.search("audio")[0]["id"], "a")
        self.assertTrue(index.remove_document("b"))
        self.assertEqual(index.document_count(), 1)

    def test_workflow_checklist_progress(self):
        workflow = WorkflowService()
        tasks = workflow.create_checklist("episode-9", assignee="Alex")
        self.assertGreater(len(tasks), len(STAGES))
        self.assertEqual(workflow.progress("episode-9")["percent"], 0.0)
        workflow.complete_stage("episode-9", "idea")
        progress = workflow.progress("episode-9")
        self.assertGreater(progress["percent"], 0)
        self.assertEqual(progress["current_stage"], "research")
        self.assertEqual(workflow.advance_stage("episode-9"), "script")

    def test_workflow_overdue_and_workload(self):
        workflow = WorkflowService()
        workflow.create_task("episode-1", "Edit audio", "edit",
                             assignee="Sam", due_date="2020-01-01")
        self.assertEqual(len(workflow.overdue_tasks(today="2026-01-01")), 1)
        self.assertEqual(workflow.workload_by_assignee()["Sam"]["open_tasks"], 1)


if __name__ == "__main__":
    unittest.main()
