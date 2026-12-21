# Architecture

The platform is a layered, dependency-free Python package. Domain services
know nothing about files, terminals or HTTP; two thin interfaces (CLI and an
API-like router) sit on top of one composing facade.

## Layers

```text
CLI (cli.py) ──────────────┐
                           ├──> PodcastPlatform (api.py)
Router (handle_request) ───┘        │
                                    ├── ShowService        (shows.py)
                                    ├── EpisodeService     (episodes.py)
                                    ├── GuestService       (guests.py)
                                    ├── AnalyticsService   (analytics.py)
                                    ├── MonetizationService(monetization.py)
                                    ├── WorkflowService    (workflow.py)
                                    └── SearchIndex        (search.py)

Pure function modules: scheduling, transcripts, audio, publishing, reporting
Shared foundations:    models, validation, utils, config, storage
```

## Subsystems

| Module | Responsibility |
| --- | --- |
| `models.py` | Dataclasses (`Show`, `Episode`, `Segment`, `Guest`, `Sponsor`, `AdSlot`, `DownloadEvent`, `TranscriptLine`, `ProductionTask`) with `to_dict`/`from_dict` round-tripping. |
| `validation.py` | Every input rule in one place: email, URL, slug, category, language, rating, tags, audio format. Raises `ValidationError`, `NotFoundError`, `ConflictError`. |
| `shows.py` / `episodes.py` / `guests.py` | Catalogue services with in-memory stores, sequential IDs, uniqueness guards and lifecycle transitions. |
| `workflow.py` | Ten production stages, default checklists, task status, progress and workload. |
| `transcripts.py` | Plain/SRT/VTT parsing and export, speaker statistics, readability, chapters. |
| `audio.py` | Sample-level analysis (peak, RMS, dBFS, clipping, silence), gain/normalisation, waveform peaks, mixing, WAV I/O via `wave`. |
| `scheduling.py` | Recurring publish dates, business days, conflict detection, free-slot suggestions, deadlines, month calendar. |
| `publishing.py` | RSS 2.0 + iTunes tags, JSON Feed, sitemap, Markdown show notes, social posts. All XML is escaped and parseable. |
| `analytics.py` | Download events aggregated into totals, completion, breakdowns, series, growth and retention. |
| `monetization.py` | Sponsors and ad slots; overlap and budget guards; CPM revenue, invoices, forecasts. |
| `search.py` | TF-IDF inverted index over shows/episodes with suggestions and related items. |
| `reporting.py` | Markdown, HTML and CSV renderings of catalogue, audience and revenue data. |
| `storage.py` | Atomic JSON document store with backups; CSV writer helpers. |
| `config.py` | Validated `PlatformConfig` (base URL, language, bitrate, limits, currency, publish weekday). |
| `api.py` | `PodcastPlatform` facade composing all services, demo seeding, state export/import, and the `handle_request` router. |
| `cli.py` | argparse front end; loads/saves the JSON state file around mutating commands. |

## Data flow

1. A request arrives through the CLI or `handle_request(platform, method, path, payload)`.
2. The facade delegates to the owning service, which validates input through
   `validation.py` before mutating its in-memory store.
3. Publishing an episode rebuilds the search index so new content is findable.
4. Feeds, notes and reports are generated on demand from current state —
   nothing derived is stored.
5. `platform.save(path)` serialises config plus every service export into one
   JSON document (atomic replace); `PodcastPlatform.load(path)` restores it.

## Design choices

- **Standard library only.** `argparse`, `dataclasses`, `json`, `csv`,
  `wave`, `xml.sax.saxutils`, `email.utils`, `re`, `math`, `collections`.
  The project runs anywhere Python 3.10+ runs, with nothing to install.
- **Dicts at the boundary.** Services return dataclasses; `to_dict()` gives
  JSON-ready dicts. The router accepts and returns plain dicts, so mounting
  it behind a real HTTP server later is a thin adapter, not a rewrite.
- **Guarded lifecycles.** Episode status changes follow an explicit
  transition table; publishing requires audio URL and non-zero duration.
  Ad slots cannot overlap inside an episode or exceed a sponsor budget.
- **Deterministic IDs.** `show-1`, `episode-1`, `guest-1`, ... keep tests,
  demos and documentation stable.
- **Derived data is computed, not stored.** RSS feeds, analytics summaries,
  reports and search rankings are pure functions of stored records.
