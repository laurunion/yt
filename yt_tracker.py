#!/usr/bin/env python3
"""
CLI for one-off manual pulls. For repeated/automated use, use
youtube_mcp_server.py instead (exposes the same logic as MCP tools).

Usage:
    python yt_tracker.py "ai video generation" --results 50 --order date
"""

import argparse

from youtube_lib import pull_by_keyword


def main():
    parser = argparse.ArgumentParser(description="Track YouTube videos by click-worthiness (view velocity).")
    parser.add_argument("keyword", help="Search keyword/topic")
    parser.add_argument("--results", type=int, default=50, help="Max videos to pull (default 50)")
    parser.add_argument("--order", default="date", choices=["date", "relevance", "viewCount", "rating"])
    args = parser.parse_args()

    rows = pull_by_keyword(args.keyword, args.results, args.order)

    print(f"\nTop videos by velocity (views/day) for '{args.keyword}':\n")
    print(f"{'VIEWS/DAY':>10}  {'VIEWS':>10}  {'CHANNEL':<25}  TITLE")
    for r in rows[:20]:
        print(f"{r['velocity']:>10,.0f}  {r['view_count']:>10,}  {(r['channel'] or '')[:25]:<25}  {r['title']}")

    print(f"\nSaved {len(rows)} rows to yt_tracker.db")


if __name__ == "__main__":
    main()
