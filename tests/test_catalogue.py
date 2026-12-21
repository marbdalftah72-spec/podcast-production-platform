import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from podcast_platform.episodes import EpisodeService
from podcast_platform.guests import GuestService
from podcast_platform.shows import ShowService
from podcast_platform.validation import ConflictError, NotFoundError


def make_show(service=None):
    service = service or ShowService()
    return service, service.create_show(
        title="Signals and Stories",
        description="Weekly conversations about technology and design.",
        host="Alex Rivera", category="technology", tags=["tech", "interviews"])


class TestShows(unittest.TestCase):
    def test_create_and_get(self):
        service, show = make_show()
        self.assertEqual(show.slug, "signals-and-stories")
        self.assertEqual(service.get_show(show.id).title, "Signals and Stories")
        self.assertEqual(service.get_by_slug("signals-and-stories").id, show.id)
        self.assertEqual(service.count(), 1)

    def test_duplicate_slug_rejected(self):
        service, _ = make_show()
        with self.assertRaises(ConflictError):
            make_show(service)

    def test_update_search_delete(self):
        service, show = make_show()
        service.update_show(show.id, category="education")
        self.assertEqual(service.list_shows(category="education")[0].id, show.id)
        self.assertEqual(len(service.search_shows("alex")), 1)
        self.assertEqual(service.categories_summary(), {"education": 1})
        service.delete_show(show.id)
        with self.assertRaises(NotFoundError):
            service.get_show(show.id)


class TestEpisodes(unittest.TestCase):
    def setUp(self):
        _, self.show = make_show()
        self.episodes = EpisodeService()

    def create(self, number=1, **kwargs):
        defaults = dict(title=f"Episode {number}", description="About things.",
                        number=number, duration_seconds=1800,
                        audio_url="https://example.com/ep.mp3")
        defaults.update(kwargs)
        return self.episodes.create_episode(self.show.id, **defaults)

    def test_create_publish_archive(self):
        episode = self.create()
        self.assertEqual(episode.duration_label, "30:00")
        self.episodes.publish(episode.id, publish_date="2026-01-06")
        self.assertTrue(episode.is_published)
        self.assertEqual(len(self.episodes.published()), 1)
        self.episodes.archive(episode.id)
        self.assertEqual(episode.status, "archived")

    def test_duplicate_number_rejected(self):
        self.create(1)
        with self.assertRaises(ConflictError):
            self.create(1)

    def test_publish_requires_audio_and_duration(self):
        episode = self.create(audio_url="", duration_seconds=0)
        with self.assertRaises(ConflictError):
            self.episodes.publish(episode.id)

    def test_invalid_transition(self):
        episode = self.create()
        self.episodes.publish(episode.id)
        with self.assertRaises(ConflictError):
            self.episodes.transition(episode.id, "draft")

    def test_schedule_and_upcoming(self):
        episode = self.create()
        future = (date.today() + timedelta(days=7)).isoformat()
        self.episodes.schedule(episode.id, future)
        self.assertEqual(len(self.episodes.upcoming()), 1)
        with self.assertRaises(ConflictError):
            self.episodes.schedule(self.create(2).id, "2020-01-01")

    def test_segments_and_totals(self):
        episode = self.create()
        self.episodes.add_segment(episode.id, "Intro", 0, 120, "intro")
        self.episodes.add_segment(episode.id, "Main", 120, 1500)
        with self.assertRaises(ConflictError):
            self.episodes.add_segment(episode.id, "Too long", 1700, 500)
        self.create(2, duration_seconds=1200)
        self.assertEqual(self.episodes.total_duration_seconds(), 3000)
        self.assertEqual(self.episodes.next_episode_number(self.show.id), 3)
        self.assertEqual(len(self.episodes.search_episodes("episode 2")), 1)


class TestGuests(unittest.TestCase):
    def setUp(self):
        self.guests = GuestService()
        self.guest = self.guests.create_guest(
            "Priya Nair", email="priya@example.com", bio="Audio ML engineer.",
            expertise=["machine learning", "audio"], available_dates=["2026-01-15"])

    def test_invite_confirm_record(self):
        self.guests.invite(self.guest.id)
        self.assertEqual(self.guest.status, "invited")
        self.guests.confirm(self.guest.id, episode_id="episode-1")
        self.guests.mark_recorded(self.guest.id, rating=5)
        self.assertEqual(self.guest.episode_ids, ["episode-1"])
        self.assertEqual(self.guests.top_rated()[0].name, "Priya Nair")

    def test_search_and_availability(self):
        self.assertEqual(len(self.guests.search_by_expertise("audio")), 1)
        self.assertEqual(len(self.guests.available_on("2026-01-15")), 1)
        self.assertEqual(len(self.guests.available_on("2026-01-16")), 0)
        self.guests.add_availability(self.guest.id, ["2026-01-16"])
        self.assertEqual(len(self.guests.available_on("2026-01-16")), 1)

    def test_invitation_email_and_duplicate(self):
        email = self.guests.invitation_email(self.guest.id, "Signals", "2026-01-15")
        self.assertIn("Priya Nair", email["body"])
        self.assertEqual(email["to"], "priya@example.com")
        with self.assertRaises(ConflictError):
            self.guests.create_guest("Other", email="priya@example.com")


if __name__ == "__main__":
    unittest.main()
