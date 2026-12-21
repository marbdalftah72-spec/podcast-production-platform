"""Podcast Production Platform.

A standard-library-only toolkit for planning, producing, publishing and
measuring a podcast catalogue: shows, episodes, guests, transcripts, audio
analysis, scheduling, analytics, sponsorship, feeds, search, workflow and
reporting, behind both a CLI and an API-like router.
"""
from .api import PodcastPlatform, handle_request
from .config import PlatformConfig
from .models import Episode, EpisodeStatus, Guest, Segment, Show, Sponsor

__version__ = "1.0.0"
__all__ = [
    "PodcastPlatform", "handle_request", "PlatformConfig",
    "Show", "Episode", "EpisodeStatus", "Guest", "Segment", "Sponsor",
    "__version__",
]
