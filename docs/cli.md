# Command line interface

Run with `python -m podcast_platform ...` (or the installed
`podcast-platform` script). Global option:

```text
--db PATH   JSON state file (default: podcast_platform_data.json)
```

Mutating commands (`demo`, `create-show`, `create-episode`, `publish`) save
state back to the `--db` file automatically. Errors print to stderr and exit
with status 1.

## Commands

| Command | Description |
| --- | --- |
| `demo` | Seed the demo catalogue (once) and print the platform report and summary JSON. |
| `summary` | Platform summary as JSON. |
| `report` | Platform report in Markdown. |
| `list-shows` | All shows as JSON. |
| `list-episodes` | All episodes as JSON. |
| `list-guests` | All guests as JSON. |
| `analytics` | Audience analytics summary as JSON. |
| `create-show` | Create a show (see options below). |
| `create-episode` | Create an episode in a show. |
| `publish EPISODE_ID [--date YYYY-MM-DD] [--audio-url URL]` | Publish an episode. |
| `rss SHOW_ID` | Print the show RSS feed. |
| `notes EPISODE_ID` | Print Markdown show notes. |
| `search QUERY [--limit N]` | Ranked full-text search results as JSON. |
| `schedule [--weekday NAME] [--count N] [--from YYYY-MM-DD]` | Upcoming publish dates, one per line. |
| `audio-check [--frequency HZ] [--seconds S] [--amplitude A]` | Analyse a generated test tone and print levels as JSON. |
| `export PATH` | Write the full platform state to a JSON file. |

### create-show options

```text
--title TEXT          required
--description TEXT    required, at least 10 characters
--host TEXT           required
--category NAME       arts, business, comedy, education, fiction, history,
                      health, music, news, science, society, sports,
                      technology, true-crime, other (default: technology)
--language CODE       en, ar, es, fr, de, ... (default: en)
--website-url URL     optional http(s) URL
--tags a,b,c          comma-separated tags
```

### create-episode options

```text
--show-id ID          required, must exist
--title TEXT          required
--description TEXT    optional
--number N            episode number within the season (default 1)
--season N            season number (default 1)
--duration VALUE      seconds, MM:SS, H:MM:SS, 45m or 1h30m (default 0)
--audio-url URL       optional until publishing
--tags a,b,c          comma-separated tags
```

## Full session

```bash
python -m podcast_platform --db studio.json create-show \
  --title "Deep Dives" \
  --description "Long form interviews with builders and researchers." \
  --host "Jordan Lee" --category education --tags interviews,research

python -m podcast_platform --db studio.json create-episode \
  --show-id show-1 --title "First Dive" --number 1 --duration 42m \
  --audio-url https://example.com/audio/first-dive.mp3

python -m podcast_platform --db studio.json publish episode-1 --date 2026-02-01
python -m podcast_platform --db studio.json rss show-1 > feed.xml
python -m podcast_platform --db studio.json notes episode-1
python -m podcast_platform --db studio.json search interviews
python -m podcast_platform schedule --weekday wednesday --count 6
```
