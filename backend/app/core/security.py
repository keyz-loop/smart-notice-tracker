from __future__ import annotations

import hashlib
import hmac
import ipaddress
import secrets
import socket
from urllib.parse import urlparse, urlunparse

from app.config import get_settings


def hash_token(token: str) -> str:
    """Hash installation tokens and recovery codes with SHA-256 + server secret salt."""
    settings = get_settings()
    return hmac.new(
        settings.secret_key.encode("utf-8"),
        token.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def generate_install_token() -> str:
    return f"snt_{secrets.token_urlsafe(32)}"


def generate_recovery_code() -> str:
    """Human-friendly recovery code (e.g. SNT-ABCD-EFGH-JKLM)."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    parts = ["".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(3)]
    return f"SNT-{'-'.join(parts)}"


def generate_share_code() -> str:
    return secrets.token_urlsafe(9).replace("-", "").replace("_", "")[:12].upper()


def canonicalize_url(raw_url: str) -> str:
    """Normalize a public HTTP/HTTPS URL for deduplication."""
    parsed = urlparse(raw_url.strip())
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    if (scheme == "http" and netloc.endswith(":80")) or (
        scheme == "https" and netloc.endswith(":443")
    ):
        netloc = netloc.rsplit(":", 1)[0]
    path = parsed.path or "/"
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")
    return urlunparse((scheme, netloc, path, "", parsed.query, ""))


def url_hash(url: str) -> str:
    return hashlib.sha256(canonicalize_url(url).encode("utf-8")).hexdigest()


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8", errors="ignore")).hexdigest()


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def validate_public_url(url: str, *, allow_private: bool | None = None) -> tuple[bool, str | None]:
    """Validate URL scheme, host, and SSRF protection."""
    settings = get_settings()
    if allow_private is None:
        allow_private = settings.allow_private_network_fetch

    if not url or len(url) > 1024:
        return False, "URL is empty or exceeds maximum allowed length."

    try:
        parsed = urlparse(url.strip())
    except Exception:
        return False, "Malformed URL."

    if parsed.scheme.lower() not in {"http", "https"}:
        return False, "Only public http:// and https:// website links are supported."

    if not parsed.hostname:
        return False, "URL must include a valid website domain."

    if parsed.username or parsed.password:
        return False, "URLs containing embedded credentials are not allowed."

    hostname = parsed.hostname.lower()
    if not allow_private:
        if hostname in {"localhost", "0.0.0.0"} or hostname.endswith(".local"):
            return False, "Local and private network addresses cannot be monitored."
        try:
            addr_infos = socket.getaddrinfo(hostname, None)
            nat64_net = ipaddress.IPv6Network("64:ff9b::/96")
            for info in addr_infos:
                ip_str = info[4][0]
                ip_obj = ipaddress.ip_address(ip_str)
                # Unwrap RFC 6052 NAT64 addresses on IPv6-only/DNS64 networks
                # so legitimate public hosts are allowed while private targets stay blocked.
                if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj in nat64_net:
                    ip_obj = ipaddress.IPv4Address(int(ip_obj) & 0xFFFFFFFF)
                if (
                    ip_obj.is_private
                    or ip_obj.is_loopback
                    or ip_obj.is_link_local
                    or ip_obj.is_multicast
                    or ip_obj.is_reserved
                ):
                    return False, "Private or internal IP addresses cannot be monitored."
        except socket.gaierror:
            # Allow DNS check to fail later during actual fetch with accurate status
            pass

    return True, None


def verify_admin_key(provided_key: str | None) -> bool:
    if not provided_key:
        return False
    settings = get_settings()
    return hmac.compare_digest(provided_key.strip(), settings.admin_api_key.strip())
