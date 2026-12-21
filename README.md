# Podcast Production Platform

A runnable podcast production system written in **pure Python 3.10+
standard library** — no third-party dependencies. It covers the life of
a podcast catalogue: planning shows and episodes, booking guests, running a
production workflow, analysing audio and transcripts, scheduling releases,
publishing RSS/JSON feeds, measuring the audience, selling sponsorship, and
search and reporting.

## Features

- **Catalogue** — shows and episodes with validation, seasons, episode
  numbers, segments/chapters, tags, ratings and a guarded status lifecycle
  (`idea → draft → recording → editing → scheduled → published → archived`).
- **Guests** — prospect/invite/confirm/decline/recorded pipeline, expertise
  search, availability dates and generated invitation emails.
- **Production workflow** — ten stages (idea, research, script, record, edit,
  mix, master, review, publish, promote) with default checklists, progress
  percentages, overdue tasks and per-assignee workload.
- **Transcripts** — parse plain `[mm:ss] Speaker: text`, SRT and VTT; export
  SRT/VTT; speaker speaking-share, word frequency, readability and chapters.
- **Audio analysis** — peak/RMS/dBFS, clipping and silence detection,
  loudness normalisation, waveform peaks, fades, track mixing, tone
  generation and 16-bit WAV read/write.
- **Scheduling** — recurring publish dates, business-day arithmetic,
  recording-slot suggestions, conflict detection, production deadlines and a
  month calendar view.
- **Publishing** — RSS 2.0 feed with iTunes tags, JSON Feed, sitemap,
  Markdown show notes and length-limited social posts.
- **Analytics** — download events, completion rate, top episodes,
  platform/country breakdowns, daily/weekly series, growth and retention.
- **Monetization** — sponsors, pre/mid/post-roll ad slots with overlap and
  budget guards, CPM revenue, invoices and revenue forecasts.
- **Search** — in-memory TF-IDF full-text index over shows and episodes with
  prefix suggestions and related-item lookup.
- **Reporting** — Markdown, HTML and CSV reports for a show, the whole
  platform and sponsorship revenue.
- **Persistence** — whole-platform state saved to one JSON file with atomic
  writes and backups; export/import round-trips losslessly.
- **Interfaces** — an argparse CLI and an API-like method/path router that
  returns plain dicts, ready to mount behind any HTTP framework.

## Quick start

```bash
# Seed demo data and print a report + summary
python -m podcast_platform demo

# Inspect the seeded catalogue
python -m podcast_platform list-shows
python -m podcast_platform list-episodes
python -m podcast_platform rss show-1
python -m podcast_platform analytics
python -m podcast_platform search audio
python -m podcast_platform report
```

State is stored in `podcast_platform_data.json` by default; override it with
`--db path/to/state.json`.

## CLI examples

```bash
python -m podcast_platform create-show \
  --title "Deep Dives" \
  --description "Long form interviews with builders and researchers." \
  --host "Jordan Lee" --category education --tags interviews,research

python -m podcast_platform create-episode \
  --show-id show-1 --title "First Dive" --number 1 --duration 42m \
  --audio-url https://example.com/audio/first-dive.mp3

python -m podcast_platform publish episode-1 --date 2026-02-01
python -m podcast_platform notes episode-1
python -m podcast_platform schedule --weekday wednesday --count 6
python -m podcast_platform audio-check --frequency 440 --seconds 1
python -m podcast_platform export backup.json
```

## Python API

```python
from podcast_platform import PodcastPlatform, handle_request

platform = PodcastPlatform()
platform.seed_demo()
print(platform.summary())
print(platform.rss_feed("show-1"))

response = handle_request(platform, "GET", "/search?q=audio")
print(response["status"], response["data"])

created = handle_request(platform, "POST", "/shows", {
    "title": "Deep Dives",
    "description": "Long form interviews weekly.",
    "host": "Jordan Lee",
    "category": "education",
})
```

See [docs/api.md](docs/api.md) for every route and
[examples/demo.py](examples/demo.py) for a longer runnable tour.

## Project layout

```text
podcast_platform/
  __init__.py      public exports
  __main__.py      python -m podcast_platform
  api.py           PodcastPlatform facade + method/path router
  cli.py           argparse command line interface
  config.py        validated platform configuration
  models.py        Show, Episode, Guest, Sponsor, AdSlot, tasks, ...
  validation.py    shared input validation and error types
  utils.py         slugs, durations, dates, text helpers
  storage.py       JSON repository, backups, CSV export
  shows.py         show catalogue service
  episodes.py      episode lifecycle service
  guests.py        guest booking service
  scheduling.py    publish calendar and conflict detection
  transcripts.py   transcript parsing/conversion/statistics
  audio.py         sample-level audio analysis and WAV I/O
  analytics.py     audience measurement
  monetization.py  sponsors, ad slots, CPM revenue, invoices
  publishing.py    RSS, JSON Feed, sitemap, show notes
  search.py        TF-IDF full-text search index
  reporting.py     Markdown / HTML / CSV reports
  workflow.py      production stages, checklists, tasks
tests/             unittest suite (50+ tests)
docs/              architecture, API, CLI and user guide
examples/          runnable demo script
```

## Running the tests

```bash
python -m unittest discover -s tests -v
```

## Documentation

- [docs/architecture.md](docs/architecture.md) — subsystems and data flow
- [docs/api.md](docs/api.md) — router routes and payloads
- [docs/cli.md](docs/cli.md) — every CLI command
- [docs/user-guide.md](docs/user-guide.md) — end-to-end production walkthrough

## License

MIT — see [LICENSE](LICENSE).


---

## 🖼️ Project Snapshot

![Podcast Production Platform cover](https://capsule-render.vercel.app/api?type=waving&color=0:0f2027,50:203a43,100:2c5364&height=160&section=header&text=Podcast%20Production&fontSize=38&fontColor=ffffff&animation=fadeIn)

![Podcast Production Platform repository card](https://github-readme-stats.vercel.app/api/pin/?username=marbdalftah72-spec&repo=podcast-production-platform&theme=tokyonight&hide_border=true)

[🌐 Portfolio](https://marbdalftah72-spec.github.io/portfolio/) · [💼 LinkedIn](https://www.linkedin.com/in/ammar-abdelfttah-4279b0325/) · [🐙 GitHub Profile](https://github.com/marbdalftah72-spec)
