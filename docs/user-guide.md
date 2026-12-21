# User guide: producing an episode end to end

This walkthrough follows one episode from idea to published, promoted and
measured, using the Python API. Every step has a CLI equivalent (see
[cli.md](cli.md)).

## 1. Create the show

```python
from podcast_platform import PodcastPlatform

platform = PodcastPlatform({"base_url": "https://podcasts.example.com"})
show = platform.create_show(
    title="Signals and Stories",
    description="Weekly conversations about technology and design.",
    host="Alex Rivera", category="technology",
    author_email="hello@example.com", tags=["technology", "interviews"])
```

Titles must be unique by slug, categories and languages are validated, and
URLs must be real http(s) URLs.

## 2. Book a guest

```python
guest = platform.guests.create_guest(
    "Priya Nair", email="priya@example.com",
    bio="Machine learning engineer working on audio tools.",
    expertise=["machine-learning", "audio"],
    available_dates=["2026-01-15", "2026-01-16"])

platform.guests.invite(guest.id)
print(platform.guests.invitation_email(guest.id, show.title, "2026-01-15")["body"])
platform.guests.confirm(guest.id)
```

Find future guests by topic with `platform.guests.search_by_expertise("audio")`
and check who is free on a date with `platform.guests.available_on("2026-01-15")`.

## 3. Plan the episode and its workflow

```python
episode = platform.create_episode(
    show.id, title="How Audio Models Learn to Listen",
    description="Priya Nair explains modern audio models.",
    number=1, duration_seconds="45m",
    audio_url="https://podcasts.example.com/audio/ep1.mp3",
    guest_ids=[guest.id], tags=["audio", "machine-learning"])

platform.episodes.add_segment(episode.id, "Introduction", 0, 180, "intro")
platform.episodes.add_segment(episode.id, "Interview", 180, 2100, "interview")
platform.episodes.add_segment(episode.id, "Closing", 2280, 420, "outro")

tasks = platform.workflow.create_checklist(episode.id, assignee="Alex Rivera")
platform.workflow.complete_stage(episode.id, "idea")
print(platform.workflow.progress(episode.id))
```

Segments cannot run past the episode duration, and season/episode numbers are
unique per show.

## 4. Schedule the release

```python
from podcast_platform.scheduling import next_publish_dates, production_deadlines

dates = next_publish_dates("2026-01-05", "wednesday", count=4)
print([d.isoformat() for d in dates])
print(production_deadlines(dates[0]))   # record_by / edit_by / publish_on
```

## 5. Check the audio and attach a transcript

```python
from podcast_platform.audio import analyze_samples, normalize, read_wav_samples
from podcast_platform.transcripts import Transcript

samples, rate = read_wav_samples("episode1.wav")
print(analyze_samples(samples, rate))       # peak, RMS, dBFS, clipping, silence
mastered = normalize(samples, target_peak=0.89)

transcript = Transcript.parse_plain(
    "[00:00] Alex: Welcome to Signals and Stories.\n"
    "[00:20] Priya: Thanks for having me.")
print(transcript.summary())                  # speakers, words, speaking share
open("episode1.srt", "w").write(transcript.to_srt())
platform.episodes.update_episode(episode.id, transcript=transcript.to_plain())
```

## 6. Sell a sponsorship slot

```python
sponsor = platform.monetization.create_sponsor(
    "Northwind Audio", contact_email="ads@northwind.example.com",
    cpm_rate=25.0, budget=5000.0)
slot = platform.monetization.book_slot(episode.id, sponsor.id, "pre-roll", 30, 60)
platform.monetization.record_impressions(slot.id, 12000)   # revenue: 300.00
print(platform.monetization.invoice(sponsor.id, "INV-001"))
```

Slots cannot overlap inside an episode, and impressions that would exceed the
sponsor budget are rejected.

## 7. Publish and promote

```python
platform.publish_episode(episode.id, publish_date="2026-01-07")
print(platform.rss_feed(show.id))            # RSS 2.0 with iTunes tags
```

Publishing requires an audio URL and a non-zero duration, and refreshes the
search index. Show notes and a social post come from
`podcast_platform.publishing.episode_notes` and `social_post`, or the
`GET /episodes/{id}/notes` route.

## 8. Measure the audience

```python
platform.analytics.record(episode.id, "2026-01-07", 800,
                          country="US", platform="web", completed=520)
print(platform.analytics.summary())          # totals, completion, growth, top
print(platform.report_markdown())            # whole-platform report
print(platform.show_report(show.id))         # per-show report
```

## 9. Save everything

```python
platform.save("studio.json")
restored = PodcastPlatform.load("studio.json")
assert restored.summary() == platform.summary()
```

The whole catalogue — config, shows, episodes, guests, analytics events,
sponsors, slots and workflow tasks — lives in that one JSON file, written
atomically so an interrupted save cannot corrupt it.
