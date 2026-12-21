"""Human-readable reports in Markdown, HTML and CSV."""
from __future__ import annotations

from html import escape

from .storage import rows_to_csv
from .utils import format_duration


def _dict(record) -> dict:
    return record.to_dict() if hasattr(record, "to_dict") else dict(record)


def show_report_markdown(show, episodes: list, analytics_summary: dict | None = None) -> str:
    show = _dict(show)
    rows = [_dict(e) for e in episodes]
    published = [e for e in rows if e.get("status") == "published"]
    total_seconds = sum(e.get("duration_seconds", 0) for e in rows)
    lines = [
        f"# {show['title']}", "",
        show.get("description", ""), "",
        f"- **Host:** {show.get('host', '')}",
        f"- **Category:** {show.get('category', '')}",
        f"- **Language:** {show.get('language', '')}",
        f"- **Episodes:** {len(rows)} ({len(published)} published)",
        f"- **Total runtime:** {format_duration(total_seconds)}",
        f"- **Total downloads:** {sum(e.get('downloads', 0) for e in rows)}",
        "",
        "## Episodes", "",
        "| # | Title | Status | Duration | Downloads |",
        "|---|-------|--------|----------|-----------|",
    ]
    for episode in sorted(rows, key=lambda e: (e.get("season", 1), e.get("number", 0))):
        lines.append(
            f"| S{episode.get('season', 1)}E{episode.get('number', 0)} "
            f"| {episode.get('title', '')} | {episode.get('status', '')} "
            f"| {format_duration(episode.get('duration_seconds', 0))} "
            f"| {episode.get('downloads', 0)} |")
    if analytics_summary:
        lines += ["", "## Audience", "",
                  f"- Downloads tracked: {analytics_summary.get('total_downloads', 0)}",
                  f"- Completion rate: {analytics_summary.get('completion_rate', 0)}%",
                  f"- Average daily downloads: "
                  f"{analytics_summary.get('average_daily_downloads', 0)}"]
    return "\n".join(lines) + "\n"


def platform_report_markdown(summary: dict) -> str:
    lines = ["# Podcast Production Platform Report", "",
             f"- Shows: {summary.get('shows', 0)}",
             f"- Episodes: {summary.get('episodes', 0)} "
             f"({summary.get('published_episodes', 0)} published)",
             f"- Guests: {summary.get('guests', 0)}",
             f"- Total runtime: {format_duration(summary.get('total_duration_seconds', 0))}",
             f"- Downloads: {summary.get('total_downloads', 0)}",
             f"- Completion rate: {summary.get('completion_rate', 0)}%",
             f"- Revenue: {summary.get('currency', 'USD')} {summary.get('total_revenue', 0)}",
             ""]
    if summary.get("top_episodes"):
        lines += ["## Top episodes", ""]
        for row in summary["top_episodes"]:
            lines.append(f"- {row.get('episode_id')}: {row.get('downloads')} downloads")
        lines.append("")
    return "\n".join(lines)


def episodes_csv(episodes: list) -> str:
    rows = [{"id": e.get("id"), "show_id": e.get("show_id"), "season": e.get("season"),
             "number": e.get("number"), "title": e.get("title"),
             "status": e.get("status"), "duration": format_duration(e.get("duration_seconds", 0)),
             "publish_date": e.get("publish_date"), "downloads": e.get("downloads"),
             "tags": e.get("tags", [])} for e in (_dict(e) for e in episodes)]
    return rows_to_csv(rows)


def report_html(title: str, markdown_text: str) -> str:
    """Wrap a report in a small standalone HTML page (text is escaped)."""
    paragraphs = []
    for block in markdown_text.split("\n"):
        block = block.strip()
        if not block:
            continue
        if block.startswith("# "):
            paragraphs.append(f"<h1>{escape(block[2:])}</h1>")
        elif block.startswith("## "):
            paragraphs.append(f"<h2>{escape(block[3:])}</h2>")
        elif block.startswith("- "):
            paragraphs.append(f"<li>{escape(block[2:].replace('**', ''))}</li>")
        elif block.startswith("|"):
            paragraphs.append(f"<pre>{escape(block)}</pre>")
        else:
            paragraphs.append(f"<p>{escape(block.replace('**', ''))}</p>")
    body = "\n".join(paragraphs)
    return ("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            f"<title>{escape(title)}</title>\n"
            "<style>body{font-family:system-ui,sans-serif;max-width:860px;"
            "margin:2rem auto;padding:0 1rem;line-height:1.55}</style>\n"
            f"</head>\n<body>\n{body}\n</body>\n</html>\n")


def revenue_report_markdown(revenue_by_sponsor: dict, currency: str = "USD") -> str:
    lines = ["# Sponsorship Revenue", "",
             "| Sponsor | Slots | Impressions | Revenue | Remaining budget |",
             "|---------|-------|-------------|---------|------------------|"]
    total = 0.0
    for name, row in revenue_by_sponsor.items():
        total += row.get("revenue", 0)
        lines.append(f"| {name} | {row.get('slots', 0)} | {row.get('impressions', 0)} "
                     f"| {currency} {row.get('revenue', 0):.2f} "
                     f"| {currency} {row.get('remaining_budget', 0):.2f} |")
    lines += ["", f"**Total revenue: {currency} {total:.2f}**", ""]
    return "\n".join(lines)
