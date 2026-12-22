from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from app.config import get_settings
from app.core.security import validate_public_url

# Per-domain last fetch timestamp for polite rate limiting
_DOMAIN_LAST_FETCH: dict[str, float] = {}
_ROBOTS_CACHE: dict[str, tuple[float, RobotFileParser | None]] = {}
_ROBOTS_TTL_SECONDS = 3600.0


@dataclass
class FetchResult:
    ok: bool
    status_state: str  # fetched | not_modified | website_unavailable | unsupported_website | robots_disallowed | invalid_url
    url: str
    final_url: str
    http_status: int | None = None
    content_type: str = ""
    content_bytes: bytes = b""
    text: str = ""
    etag: str | None = None
    last_modified: str | None = None
    duration_ms: int = 0
    error_code: str | None = None
    error_message: str | None = None
    used_browser_render: bool = False


async def _respect_rate_limit(domain: str, min_interval: float) -> None:
    if min_interval <= 0:
        return
    now = time.monotonic()
    last = _DOMAIN_LAST_FETCH.get(domain, 0.0)
    wait = min_interval - (now - last)
    if wait > 0:
        await asyncio.sleep(min(wait, 5.0))
    _DOMAIN_LAST_FETCH[domain] = time.monotonic()


async def _is_allowed_by_robots(url: str, user_agent: str, timeout: int) -> bool:
    parsed = urlparse(url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    now = time.monotonic()
    cached = _ROBOTS_CACHE.get(origin)
    if cached and (now - cached[0]) < _ROBOTS_TTL_SECONDS:
        rp = cached[1]
        return True if rp is None else rp.can_fetch(user_agent, url)

    robots_url = f"{origin}/robots.txt"
    rp = RobotFileParser()
    try:
        async with httpx.AsyncClient(
            timeout=min(timeout, 8), follow_redirects=True, verify=True
        ) as client:
            resp = await client.get(robots_url, headers={"User-Agent": user_agent})
            if resp.status_code == 200:
                rp.parse(resp.text.splitlines())
                _ROBOTS_CACHE[origin] = (now, rp)
                return rp.can_fetch(user_agent, url)
    except Exception:
        pass

    _ROBOTS_CACHE[origin] = (now, None)
    return True


async def _render_with_playwright(url: str, timeout_seconds: int) -> tuple[str, str] | None:
    """Optional browser rendering for JS-heavy public pages when permitted and installed."""
    settings = get_settings()
    if not settings.enable_playwright_rendering:
        return None
    try:
        from playwright.async_api import async_playwright  # type: ignore
    except ImportError:
        return None

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            page = await browser.new_page(user_agent=settings.monitor_user_agent)
            await page.goto(url, wait_until="networkidle", timeout=timeout_seconds * 1000)
            html = await page.content()
            final_url = page.url
            return html, final_url
        finally:
            await browser.close()


async def fetch_public_url(
    url: str,
    *,
    etag: str | None = None,
    last_modified: str | None = None,
    requires_js: bool = False,
    allow_private: bool | None = None,
    respect_robots: bool | None = None,
    rate_limit_seconds: float | None = None,
    max_bytes: int = 8 * 1024 * 1024,
) -> FetchResult:
    """Politely fetch a public webpage, RSS feed, or PDF with accurate error states."""
    settings = get_settings()
    valid, err = validate_public_url(url, allow_private=allow_private)
    if not valid:
        return FetchResult(
            ok=False,
            status_state="unsupported_website",
            url=url,
            final_url=url,
            error_code="invalid_url",
            error_message=err,
        )

    parsed = urlparse(url)
    domain = parsed.netloc.lower()
    use_robots = settings.respect_robots_txt if respect_robots is None else respect_robots
    # Skip robots.txt check when allow_private is explicitly enabled for local test fixtures
    if use_robots and not allow_private:
        allowed = await _is_allowed_by_robots(
            url, settings.monitor_user_agent, settings.source_request_timeout_seconds
        )
        if not allowed:
            return FetchResult(
                ok=False,
                status_state="unsupported_website",
                url=url,
                final_url=url,
                error_code="robots_disallowed",
                error_message="This website's robots.txt does not permit automated monitoring.",
            )

    min_wait = settings.source_rate_limit_seconds if rate_limit_seconds is None else rate_limit_seconds
    await _respect_rate_limit(domain, min_wait)

    headers = {
        "User-Agent": settings.monitor_user_agent,
        "Accept": "text/html,application/xhtml+xml,application/xml,application/rss+xml,application/pdf;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-IN,hi-IN;q=0.9,en;q=0.8",
    }
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified

    start = time.monotonic()

    if requires_js and settings.enable_playwright_rendering:
        try:
            rendered = await _render_with_playwright(url, settings.source_request_timeout_seconds)
            if rendered is not None:
                html, final_url = rendered
                duration_ms = int((time.monotonic() - start) * 1000)
                return FetchResult(
                    ok=True,
                    status_state="fetched",
                    url=url,
                    final_url=final_url,
                    http_status=200,
                    content_type="text/html; charset=utf-8",
                    content_bytes=html.encode("utf-8", errors="ignore"),
                    text=html,
                    duration_ms=duration_ms,
                    used_browser_render=True,
                )
        except Exception as exc:
            duration_ms = int((time.monotonic() - start) * 1000)
            return FetchResult(
                ok=False,
                status_state="website_unavailable",
                url=url,
                final_url=url,
                duration_ms=duration_ms,
                error_code="browser_render_failed",
                error_message=f"Browser rendering failed: {exc}",
                used_browser_render=True,
            )

    try:
        async with httpx.AsyncClient(
            timeout=settings.source_request_timeout_seconds,
            follow_redirects=True,
            max_redirects=5,
            verify=True,
        ) as client:
            resp = await client.get(url, headers=headers)
            duration_ms = int((time.monotonic() - start) * 1000)

            if resp.status_code == 304:
                return FetchResult(
                    ok=True,
                    status_state="not_modified",
                    url=url,
                    final_url=str(resp.url),
                    http_status=304,
                    etag=resp.headers.get("etag", etag),
                    last_modified=resp.headers.get("last-modified", last_modified),
                    duration_ms=duration_ms,
                )

            if resp.status_code in {401, 403}:
                return FetchResult(
                    ok=False,
                    status_state="unsupported_website",
                    url=url,
                    final_url=str(resp.url),
                    http_status=resp.status_code,
                    duration_ms=duration_ms,
                    error_code=f"http_{resp.status_code}",
                    error_message=(
                        "This website blocks automated access or requires login "
                        f"(HTTP {resp.status_code})."
                    ),
                )

            if resp.status_code == 404:
                return FetchResult(
                    ok=False,
                    status_state="website_unavailable",
                    url=url,
                    final_url=str(resp.url),
                    http_status=404,
                    duration_ms=duration_ms,
                    error_code="http_404",
                    error_message="The notice page was not found (HTTP 404).",
                )

            if resp.status_code == 429 or resp.status_code >= 500:
                return FetchResult(
                    ok=False,
                    status_state="website_unavailable",
                    url=url,
                    final_url=str(resp.url),
                    http_status=resp.status_code,
                    duration_ms=duration_ms,
                    error_code=f"http_{resp.status_code}",
                    error_message=(
                        f"The website is temporarily unavailable or rate-limited (HTTP {resp.status_code}). "
                        "We will retry automatically."
                    ),
                )

            if resp.status_code >= 400:
                return FetchResult(
                    ok=False,
                    status_state="website_unavailable",
                    url=url,
                    final_url=str(resp.url),
                    http_status=resp.status_code,
                    duration_ms=duration_ms,
                    error_code=f"http_{resp.status_code}",
                    error_message=f"Unexpected HTTP response {resp.status_code}.",
                )

            content = resp.content[:max_bytes]
            content_type = resp.headers.get("content-type", "").lower()
            text = ""
            if "pdf" not in content_type and "image/" not in content_type:
                text = resp.text[:max_bytes]

            return FetchResult(
                ok=True,
                status_state="fetched",
                url=url,
                final_url=str(resp.url),
                http_status=resp.status_code,
                content_type=content_type,
                content_bytes=content,
                text=text,
                etag=resp.headers.get("etag"),
                last_modified=resp.headers.get("last-modified"),
                duration_ms=duration_ms,
            )

    except httpx.TimeoutException:
        duration_ms = int((time.monotonic() - start) * 1000)
        return FetchResult(
            ok=False,
            status_state="website_unavailable",
            url=url,
            final_url=url,
            duration_ms=duration_ms,
            error_code="timeout",
            error_message="The website took too long to respond. We will retry automatically.",
        )
    except httpx.RequestError as exc:
        duration_ms = int((time.monotonic() - start) * 1000)
        return FetchResult(
            ok=False,
            status_state="website_unavailable",
            url=url,
            final_url=url,
            duration_ms=duration_ms,
            error_code="network_error",
            error_message=f"Could not connect to the website: {exc.__class__.__name__}.",
        )
