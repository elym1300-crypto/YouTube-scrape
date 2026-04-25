from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Iterator, Optional

from .video_id import extract_video_id


@dataclass
class Comment:
    comment_id: str
    parent_id: Optional[str]
    author: str
    author_channel_id: Optional[str]
    text: str
    like_count: int
    published_at: str
    updated_at: Optional[str]
    reply_count: int

    def to_dict(self) -> dict:
        return asdict(self)


def scrape_comments(
    video: str,
    *,
    api_key: Optional[str] = None,
    limit: Optional[int] = None,
    include_replies: bool = True,
    order: str = "time",
) -> Iterator[Comment]:
    """Yield comments for a YouTube video.

    If ``api_key`` is provided, uses the YouTube Data API v3. Otherwise falls
    back to ``youtube-comment-downloader`` which scrapes the public web UI.
    """
    video_id = extract_video_id(video)

    if api_key:
        source = _iter_api(video_id, api_key, include_replies, order)
    else:
        source = _iter_no_api(video_id, include_replies, order)

    for i, comment in enumerate(source):
        if limit is not None and i >= limit:
            return
        yield comment


def _iter_api(
    video_id: str, api_key: str, include_replies: bool, order: str
) -> Iterator[Comment]:
    try:
        from googleapiclient.discovery import build
        from googleapiclient.errors import HttpError
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "google-api-python-client is required for API mode. "
            "Install with: pip install google-api-python-client"
        ) from exc

    youtube = build("youtube", "v3", developerKey=api_key, cache_discovery=False)
    page_token: Optional[str] = None

    while True:
        try:
            response = (
                youtube.commentThreads()
                .list(
                    part="snippet,replies",
                    videoId=video_id,
                    maxResults=100,
                    order=order if order in {"time", "relevance"} else "time",
                    pageToken=page_token,
                    textFormat="plainText",
                )
                .execute()
            )
        except HttpError as exc:
            raise RuntimeError(f"YouTube API error: {exc}") from exc

        for item in response.get("items", []):
            top = item["snippet"]["topLevelComment"]
            yield _comment_from_api(top, parent_id=None, reply_count=item["snippet"].get("totalReplyCount", 0))

            if not include_replies:
                continue

            replies = item.get("replies", {}).get("comments", [])
            # The threads endpoint returns at most ~5 replies; fetch the full
            # set explicitly when there are more.
            total_replies = item["snippet"].get("totalReplyCount", 0)
            if total_replies > len(replies):
                yield from _iter_replies_api(youtube, top["id"])
            else:
                for reply in replies:
                    yield _comment_from_api(reply, parent_id=top["id"], reply_count=0)

        page_token = response.get("nextPageToken")
        if not page_token:
            return


def _iter_replies_api(youtube, parent_id: str) -> Iterator[Comment]:
    page_token: Optional[str] = None
    while True:
        response = (
            youtube.comments()
            .list(
                part="snippet",
                parentId=parent_id,
                maxResults=100,
                pageToken=page_token,
                textFormat="plainText",
            )
            .execute()
        )
        for reply in response.get("items", []):
            yield _comment_from_api(reply, parent_id=parent_id, reply_count=0)
        page_token = response.get("nextPageToken")
        if not page_token:
            return


def _comment_from_api(item: dict, *, parent_id: Optional[str], reply_count: int) -> Comment:
    snippet = item["snippet"]
    author_channel = snippet.get("authorChannelId") or {}
    return Comment(
        comment_id=item["id"],
        parent_id=parent_id,
        author=snippet.get("authorDisplayName", ""),
        author_channel_id=author_channel.get("value"),
        text=snippet.get("textDisplay", ""),
        like_count=int(snippet.get("likeCount", 0)),
        published_at=snippet.get("publishedAt", ""),
        updated_at=snippet.get("updatedAt"),
        reply_count=reply_count,
    )


def _iter_no_api(video_id: str, include_replies: bool, order: str) -> Iterator[Comment]:
    try:
        from youtube_comment_downloader import (
            YoutubeCommentDownloader,
            SORT_BY_POPULAR,
            SORT_BY_RECENT,
        )
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "youtube-comment-downloader is required for no-API mode. "
            "Install with: pip install youtube-comment-downloader"
        ) from exc

    sort = SORT_BY_RECENT if order == "time" else SORT_BY_POPULAR
    downloader = YoutubeCommentDownloader()
    url = f"https://www.youtube.com/watch?v={video_id}"

    for raw in downloader.get_comments_from_url(url, sort_by=sort):
        is_reply = bool(raw.get("reply"))
        if is_reply and not include_replies:
            continue
        yield Comment(
            comment_id=str(raw.get("cid", "")),
            parent_id=_parent_from_cid(raw.get("cid")) if is_reply else None,
            author=raw.get("author", ""),
            author_channel_id=raw.get("channel"),
            text=raw.get("text", ""),
            like_count=_parse_int(raw.get("votes", 0)),
            published_at=raw.get("time", ""),
            updated_at=None,
            reply_count=_parse_int(raw.get("replies", 0)),
        )


def _parent_from_cid(cid: Optional[str]) -> Optional[str]:
    if not cid or "." not in cid:
        return None
    return cid.split(".", 1)[0]


def _parse_int(value) -> int:
    if isinstance(value, int):
        return value
    if not value:
        return 0
    s = str(value).strip().upper().replace(",", "")
    multiplier = 1
    if s.endswith("K"):
        multiplier, s = 1_000, s[:-1]
    elif s.endswith("M"):
        multiplier, s = 1_000_000, s[:-1]
    elif s.endswith("B"):
        multiplier, s = 1_000_000_000, s[:-1]
    try:
        return int(float(s) * multiplier)
    except ValueError:
        return 0
