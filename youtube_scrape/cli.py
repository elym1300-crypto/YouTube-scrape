from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from typing import Optional, TextIO

from .scraper import scrape_comments
from .video_id import InvalidVideoError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="youtube-scrape",
        description="Scrape comments from a YouTube video.",
    )
    parser.add_argument("video", help="YouTube video URL or 11-character video ID")
    parser.add_argument(
        "-o", "--output", help="Output file path (default: stdout)", default=None
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=["json", "jsonl", "csv"],
        default="jsonl",
        help="Output format (default: jsonl)",
    )
    parser.add_argument(
        "-n", "--limit", type=int, default=None, help="Maximum number of comments"
    )
    parser.add_argument(
        "--order",
        choices=["time", "relevance"],
        default="time",
        help="Comment ordering",
    )
    parser.add_argument(
        "--no-replies", action="store_true", help="Skip replies, only top-level comments"
    )
    parser.add_argument(
        "--api-key",
        default=os.environ.get("YOUTUBE_API_KEY"),
        help="YouTube Data API v3 key (or set YOUTUBE_API_KEY). "
        "If omitted, falls back to public scraping.",
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="Suppress progress output on stderr"
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        comments = scrape_comments(
            args.video,
            api_key=args.api_key,
            limit=args.limit,
            include_replies=not args.no_replies,
            order=args.order,
        )
    except InvalidVideoError as exc:
        parser.error(str(exc))
        return 2

    out_fh: TextIO
    close_out = False
    if args.output and args.output != "-":
        out_fh = open(args.output, "w", encoding="utf-8", newline="")
        close_out = True
    else:
        out_fh = sys.stdout

    count = 0
    try:
        if args.format == "csv":
            count = _write_csv(out_fh, comments, args.quiet)
        elif args.format == "json":
            count = _write_json(out_fh, comments, args.quiet)
        else:
            count = _write_jsonl(out_fh, comments, args.quiet)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        return 130
    finally:
        if close_out:
            out_fh.close()

    if not args.quiet:
        print(f"\nDone. {count} comments written.", file=sys.stderr)
    return 0


def _progress(quiet: bool, count: int) -> None:
    if quiet:
        return
    if count % 50 == 0:
        print(f"\r{count} comments...", end="", file=sys.stderr, flush=True)


def _write_jsonl(fh: TextIO, comments, quiet: bool) -> int:
    count = 0
    for comment in comments:
        fh.write(json.dumps(comment.to_dict(), ensure_ascii=False))
        fh.write("\n")
        count += 1
        _progress(quiet, count)
    return count


def _write_json(fh: TextIO, comments, quiet: bool) -> int:
    count = 0
    fh.write("[")
    first = True
    for comment in comments:
        if not first:
            fh.write(",")
        fh.write("\n  ")
        fh.write(json.dumps(comment.to_dict(), ensure_ascii=False))
        first = False
        count += 1
        _progress(quiet, count)
    fh.write("\n]\n" if not first else "]\n")
    return count


def _write_csv(fh: TextIO, comments, quiet: bool) -> int:
    fields = [
        "comment_id",
        "parent_id",
        "author",
        "author_channel_id",
        "text",
        "like_count",
        "published_at",
        "updated_at",
        "reply_count",
    ]
    writer = csv.DictWriter(fh, fieldnames=fields)
    writer.writeheader()
    count = 0
    for comment in comments:
        writer.writerow(comment.to_dict())
        count += 1
        _progress(quiet, count)
    return count


if __name__ == "__main__":
    raise SystemExit(main())
