#!/usr/bin/env python3
"""
Reusable MCP server exposing YouTube research tools, meant to be the
first piece of the content pipeline (image -> animate -> sound ->
title -> upload). Register this once and it's available in any future
chat, not just this session.

Reads YOUTUBE_API_KEY from the environment or a local .env file next
to this script (see youtube_lib.py). Never hardcode the key in this
file.

Run directly for a local stdio MCP server:
    python youtube_mcp_server.py

To register in Claude Desktop, add to claude_desktop_config.json:
    "youtube-tracker": {
        "command": "python3",
        "args": ["/absolute/path/to/youtube_mcp_server.py"]
    }
"""

from typing import Optional

from mcp.server.fastmcp import FastMCP

from youtube_lib import pull_by_keyword, query_history

mcp = FastMCP("youtube-tracker")


@mcp.tool()
def search_videos(keyword: str, max_results: int = 50, order: str = "date") -> list[dict]:
    """
    Search YouTube for a keyword/topic and return videos ranked by
    velocity (views per day since published) -- a proxy for what's
    currently driving clicks, not just old viral outliers.

    order: "date" (recent uploads, best for current-click signal),
    "relevance", "viewCount", or "rating".
    """
    rows = pull_by_keyword(keyword, max_results=max_results, order=order)
    return rows


@mcp.tool()
def top_by_velocity(keyword: str, limit: int = 10) -> list[dict]:
    """Return the top N highest-velocity videos for a keyword from a fresh pull."""
    rows = pull_by_keyword(keyword, max_results=50, order="date")
    return rows[:limit]


@mcp.tool()
def channel_recent_videos(keyword: str, channel_id: str, max_results: int = 25) -> list[dict]:
    """Pull recent videos + stats for a specific channel ID, tagged under the given keyword/label."""
    rows = pull_by_keyword(keyword, max_results=max_results, order="date", channel_id=channel_id)
    return rows


@mcp.tool()
def get_history(keyword: str, limit: int = 100) -> list[dict]:
    """Query previously saved pulls for a keyword from the local database (build trend history over time)."""
    return query_history(keyword, limit=limit)


if __name__ == "__main__":
    mcp.run()
