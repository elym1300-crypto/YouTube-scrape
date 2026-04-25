# youtube-scrape

A small Python tool for scraping comments off a YouTube video. Supports two
backends:

- **API mode** — uses the official YouTube Data API v3 (needs an API key, has
  daily quota, returns full structured data).
- **No-API mode** — uses
  [`youtube-comment-downloader`](https://github.com/egbertbouman/youtube-comment-downloader)
  to scrape the public web UI (no key required).

Output formats: JSON, JSONL (default), CSV.

## Install

```sh
pip install -r requirements.txt
# or, as a package:
pip install -e .
```

## Usage

```sh
# No-API mode (just give it a URL or video ID)
youtube-scrape "https://www.youtube.com/watch?v=dQw4w9WgXcQ" -o comments.jsonl

# Limit to 200 comments and skip replies
youtube-scrape dQw4w9WgXcQ -n 200 --no-replies -f csv -o comments.csv

# API mode (recommended for large pulls)
export YOUTUBE_API_KEY=AIza...
youtube-scrape dQw4w9WgXcQ --order relevance -f json -o comments.json
```

### CLI options

| Flag | Description |
| --- | --- |
| `video` | YouTube URL or 11-character video ID (required) |
| `-o, --output` | Output file path (default: stdout) |
| `-f, --format` | `json`, `jsonl` (default), or `csv` |
| `-n, --limit` | Maximum number of comments to fetch |
| `--order` | `time` (default) or `relevance` |
| `--no-replies` | Skip replies, only top-level comments |
| `--api-key` | YouTube Data API v3 key (or set `YOUTUBE_API_KEY`) |
| `-q, --quiet` | Suppress progress output |

### Comment schema

Each comment record has these fields:

```
comment_id, parent_id, author, author_channel_id, text,
like_count, published_at, updated_at, reply_count
```

`parent_id` is `null` for top-level comments and set to the parent's
`comment_id` for replies.

## Library use

```python
from youtube_scrape import scrape_comments

for c in scrape_comments("dQw4w9WgXcQ", limit=50):
    print(c.author, "-", c.text)
```

## Notes

- No-API mode pulls from the public UI and depends on YouTube's HTML/Innertube
  staying stable. If it breaks, upgrade `youtube-comment-downloader`.
- API mode is more reliable for large videos but has a quota cost (1 unit per
  `commentThreads.list` page of up to 100 threads).
- Be respectful: don't hammer videos you don't have permission to crawl, and
  follow YouTube's Terms of Service for the data you collect.
