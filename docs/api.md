# API-like interface

`handle_request(platform, method, path, payload=None)` routes plain-dict
requests to the platform and always returns a plain dict:

```python
{"status": 200, "data": ...}        # success
{"status": 400, "error": "..."}     # validation or conflict
{"status": 404, "error": "..."}     # unknown route or record
```

Query strings are supported (`/episodes?status=published`).

## Routes

| Method | Path | Description |
| --- | --- | --- |
| GET | `/` | Service name and platform summary. |
| GET | `/shows` | List shows. Filters: `category`, `language`. |
| POST | `/shows` | Create a show. Body: `title`, `description`, `host`, optional `category`, `language`, `website_url`, `artwork_url`, `explicit`, `author_email`, `tags`. Returns 201. |
| GET | `/shows/{id}` | One show. |
| GET | `/shows/{id}/rss` | RSS feed: `{content_type, body}`. |
| GET | `/shows/{id}/feed.json` | JSON Feed document. |
| GET | `/shows/{id}/report` | Markdown show report. |
| GET | `/episodes` | List episodes. Filters: `show_id`, `status`. |
| POST | `/episodes` | Create an episode. Body requires `show_id` and `title`; optional `description`, `number`, `season`, `duration_seconds`, `audio_url`, `audio_format`, `publish_date`, `guest_ids`, `tags`, `explicit`. Returns 201. |
| GET | `/episodes/{id}` | One episode. |
| PATCH | `/episodes/{id}` | Update `title`, `description`, `duration_seconds`, `audio_url`, `audio_format`, `tags`, `transcript`, `rating`, `explicit`, `guest_ids`, `recorded_date`. |
| POST | `/episodes/{id}/publish` | Publish. Optional body: `publish_date`, `audio_url`. Fails without audio URL or duration. |
| GET | `/episodes/{id}/notes` | Markdown show notes plus a social post draft. |
| POST | `/episodes/{id}/transcript` | Body `{text}` in `[mm:ss] Speaker: line` format; stores it and returns transcript statistics. |
| GET | `/guests` | List guests. Filter: `status`. |
| POST | `/guests` | Create a guest: `name`, optional `email`, `bio`, `expertise`, `website_url`, `available_dates`, `notes`. Returns 201. |
| GET | `/analytics/summary` | Totals, completion, growth, top episodes, breakdowns. |
| POST | `/analytics/downloads` | Record downloads: `episode_id`, `day`, optional `count`, `country`, `platform`, `completed`. Returns 201. |
| GET | `/monetization/revenue` | Total revenue and per-sponsor breakdown. |
| GET | `/search?q=audio&limit=10` | TF-IDF ranked shows and episodes. |
| GET | `/report` | Markdown platform report. |

## Example session

```python
from podcast_platform import PodcastPlatform, handle_request

platform = PodcastPlatform()

show = handle_request(platform, "POST", "/shows", {
    "title": "Deep Dives",
    "description": "Long form interviews weekly.",
    "host": "Jordan Lee",
    "category": "education",
})["data"]

episode = handle_request(platform, "POST", "/episodes", {
    "show_id": show["id"],
    "title": "First Dive",
    "number": 1,
    "duration_seconds": 2400,
    "audio_url": "https://example.com/audio/first-dive.mp3",
})["data"]

handle_request(platform, "POST", f"/episodes/{episode['id']}/publish",
               {"publish_date": "2026-02-01"})

feed = handle_request(platform, "GET", f"/shows/{show['id']}/rss")
print(feed["data"]["body"])
```

## Direct service access

Everything the router does is also available as typed Python calls on the
facade: `platform.shows`, `platform.episodes`, `platform.guests`,
`platform.analytics`, `platform.monetization`, `platform.workflow`,
`platform.search_index`, plus helpers `platform.summary()`,
`platform.rss_feed(show_id)`, `platform.report_markdown()`,
`platform.seed_demo()`, `platform.save(path)` and
`PodcastPlatform.load(path)`.
