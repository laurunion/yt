"""
Shared YouTube Data API logic, used by both the CLI (yt_tracker.py) and
the MCP server (youtube_mcp_server.py). Keeping this in one place means
every future tool in the pipeline (title generator, upload step, etc.)
can reuse the same search/stats/db functions instead of reimplementing
them.

API key resolution order:
1. YOUTUBE_API_KEY environment variable
2. A ".env" file in this same directory containing YOUTUBE_API_KEY=...

The key is never printed or logged by this module.
"""

import json
import os
import sqlite3
import urllib.parse
import urllib.request
from datetime import datetime, timezone

API_BASE = "https://www.googleapis.com/youtube/v3"
HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "yt_tracker.db")
ENV_PATH = os.path.join(HERE, ".env")


def load_api_key():
    key = os.environ.get("YOUTUBE_API_KEY")
    if key:
        return key
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH) as f:
            for line in f:
                line = line.strip()
                if line.startswith("YOUTUBE_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def api_get(endpoint, params):
    url = f"{API_BASE}/{endpoint}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url) as resp:
        return json.loads(resp.read().decode())


def search_video_ids(api_key, keyword, max_results=50, order="date", channel_id=None):
    video_ids = []
    page_token = None
    while len(video_ids) < max_results:
        params = {
            "part": "id",
            "q": keyword,
            "type": "video",
            "maxResults": min(50, max_results - len(video_ids)),
            "order": order,
            "key": api_key,
        }
        if channel_id:
            params["channelId"] = channel_id
        if page_token:
            params["pageToken"] = page_token
        data = api_get("search", params)
        video_ids += [item["id"]["videoId"] for item in data.get("items", [])]
        page_token = data.get("nextPageToken")
        if not page_token:
            break
    return video_ids


def get_video_stats(api_key, video_ids):
    videos = []
    for i in range(0, len(video_ids), 50):
        chunk = video_ids[i : i + 50]
        params = {"part": "snippet,statistics", "id": ",".join(chunk), "key": api_key}
        data = api_get("videos", params)
        videos += data.get("items", [])
    return videos


def compute_velocity(view_count, published_at):
    published = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
    days = max((datetime.now(timezone.utc) - published).total_seconds() / 86400, 0.5)
    return round(view_count / days, 1)


def ensure_db(conn):
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS videos (
            video_id TEXT,
            keyword TEXT,
            title TEXT,
            channel TEXT,
            published_at TEXT,
            view_count INTEGER,
            like_count INTEGER,
            comment_count INTEGER,
            velocity REAL,
            pulled_at TEXT,
            PRIMARY KEY (video_id, pulled_at)
        )
        """
    )
    conn.commit()


def rows_from_videos(videos, keyword, pulled_at):
    rows = []
    for v in videos:
        stats = v.get("statistics", {})
        snippet = v.get("snippet", {})
        view_count = int(stats.get("viewCount", 0))
        published_at = snippet.get("publishedAt")
        velocity = compute_velocity(view_count, published_at) if published_at else 0
        rows.append(
            {
                "video_id": v["id"],
                "keyword": keyword,
                "title": snippet.get("title"),
                "channel": snippet.get("channelTitle"),
                "published_at": published_at,
                "view_count": view_count,
                "like_count": int(stats["likeCount"]) if "likeCount" in stats else None,
                "comment_count": int(stats["commentCount"]) if "commentCount" in stats else None,
                "velocity": velocity,
                "pulled_at": pulled_at,
            }
        )
    return rows


def save_rows(rows):
    conn = sqlite3.connect(DB_PATH)
    ensure_db(conn)
    conn.executemany(
        """
        INSERT OR REPLACE INTO videos
        (video_id, keyword, title, channel, published_at, view_count, like_count, comment_count, velocity, pulled_at)
        VALUES (:video_id, :keyword, :title, :channel, :published_at, :view_count, :like_count, :comment_count, :velocity, :pulled_at)
        """,
        rows,
    )
    conn.commit()
    conn.close()


def query_history(keyword, limit=100):
    conn = sqlite3.connect(DB_PATH)
    ensure_db(conn)
    cur = conn.execute(
        "SELECT * FROM videos WHERE keyword = ? ORDER BY pulled_at DESC, velocity DESC LIMIT ?",
        (keyword, limit),
    )
    cols = [d[0] for d in cur.description]
    results = [dict(zip(cols, row)) for row in cur.fetchall()]
    conn.close()
    return results


def pull_by_keyword(keyword, max_results=50, order="date", channel_id=None):
    api_key = load_api_key()
    if not api_key:
        raise RuntimeError(
            "No YouTube API key found. Set YOUTUBE_API_KEY env var, or create a "
            f".env file at {ENV_PATH} containing YOUTUBE_API_KEY=your_key"
        )
    video_ids = search_video_ids(api_key, keyword, max_results, order, channel_id)
    videos = get_video_stats(api_key, video_ids)
    pulled_at = datetime.now(timezone.utc).isoformat()
    rows = rows_from_videos(videos, keyword, pulled_at)
    save_rows(rows)
    rows.sort(key=lambda r: r["velocity"], reverse=True)
    return rows
