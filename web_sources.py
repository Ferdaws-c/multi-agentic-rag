"""Fetch explicitly added public HTTPS pages, with bounded reads and provenance."""
from __future__ import annotations

from datetime import datetime, timezone
from html.parser import HTMLParser
import http.client
import ipaddress
import re
import socket
import ssl
from urllib.parse import urljoin, urlsplit, urlunsplit

import truststore

MAX_PAGE_BYTES = 1_500_000


def public_url(value: str) -> str:
    parts = urlsplit(str(value).strip())
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise ValueError("Use a public HTTPS page URL without a username or password.")
    if parts.port not in (None, 443):
        raise ValueError("Web pages must use the standard HTTPS port (443).")
    host = parts.hostname.encode("idna").decode("ascii").lower()
    if host == "localhost" or host.endswith((".local", ".localhost")):
        raise ValueError("Local and private network addresses cannot be added as web sources.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and not address.is_global:
        raise ValueError("Local and private network addresses cannot be added as web sources.")
    authority = f"[{host}]" if ":" in host else host
    return urlunsplit(("https", authority, parts.path or "/", parts.query, ""))


def _public_addresses(host: str) -> list[str]:
    addresses = list(dict.fromkeys(item[4][0] for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)))
    if not addresses or any(not ipaddress.ip_address(value).is_global for value in addresses):
        raise ValueError("This URL resolves to a local or private address and cannot be fetched.")
    return addresses


class _PinnedHTTPS(http.client.HTTPSConnection):
    """Connect to the validated IP, retaining the hostname for TLS verification."""
    def __init__(self, host: str, address: str):
        # Use the OS certificate store on macOS/Windows/Linux. A python.org Mac
        # install can have no bundled CA roots even when browsers trust the site.
        super().__init__(host, timeout=10, context=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT))
        self.address = address

    def connect(self):
        connection = socket.create_connection((self.address, 443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(connection, server_hostname=self.host)
        except Exception:
            connection.close()
            raise


class PageText(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "header", "aside", "iframe", "template", "button", "form"}
    BLOCKS = {"p", "div", "article", "section", "h1", "h2", "h3", "h4", "li", "tr", "br", "pre"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = []
        self.in_title = False
        self.title = []
        self.parts = []
        self.main_parts = []
        self.main_depth = 0

    def _append(self, text):
        self.parts.append(text)
        if self.main_depth:
            self.main_parts.append(text)

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.hidden.append(tag)
        if tag in {"main", "article"} and not self.hidden:
            self.main_depth += 1
        if tag == "title":
            self.in_title = True
        if tag in self.BLOCKS and not self.hidden:
            self._append("\n\n")

    def handle_endtag(self, tag):
        if self.hidden:
            if tag == self.hidden[-1]:
                self.hidden.pop()
            return
        if tag == "title":
            self.in_title = False
        if tag in self.BLOCKS:
            self._append("\n\n")
        if tag in {"main", "article"}:
            self.main_depth = max(0, self.main_depth - 1)

    def handle_data(self, data):
        if self.hidden:
            return
        if self.in_title:
            self.title.append(data)
        else:
            self._append(data)

    def result(self):
        main_text = "".join(self.main_parts)
        text = re.sub(r"[ \t\r\f\v]+", " ", main_text if len(main_text.strip()) >= 40 else "".join(self.parts))
        text = re.sub(r" *\n(?: *\n)+ *", "\n\n", text).strip()
        return " ".join(self.title).strip()[:200], text


def fetch_page(url: str) -> dict:
    """No cookies, credentials, scripts, proxies, or automatic link crawling."""
    original = current = public_url(url)
    for _ in range(4):
        parts = urlsplit(current)
        address = _public_addresses(parts.hostname)[0]
        connection = _PinnedHTTPS(parts.hostname, address)
        try:
            target = parts.path + ("?" + parts.query if parts.query else "")
            connection.request("GET", target, headers={"User-Agent": "SpaceResearch/1.0", "Accept": "text/html,text/plain", "Accept-Encoding": "identity"})
            response = connection.getresponse()
            if response.status in {301, 302, 303, 307, 308}:
                location = response.getheader("Location")
                if not location:
                    raise ValueError("The page redirected without a destination.")
                current = public_url(urljoin(current, location))
                continue
            if response.status != 200:
                raise ValueError(f"The website returned HTTP {response.status}. Try another public page.")
            content_type = response.getheader("Content-Type", "").lower()
            if not any(kind in content_type for kind in ("text/html", "text/plain", "application/xhtml+xml")):
                raise ValueError("Use a readable HTML or text page. Upload PDF files in Documents instead.")
            if response.getheader("Content-Encoding", "identity").lower() != "identity":
                raise ValueError("This website returned an unsupported compressed response.")
            raw = response.read(MAX_PAGE_BYTES + 1)
            if len(raw) > MAX_PAGE_BYTES:
                raise ValueError("This page is too large. Choose a page smaller than 1.5 MB.")
            charset = re.search(r"charset=([\w-]+)", content_type)
            try:
                body = raw.decode(charset[1] if charset else "utf-8", errors="replace")
            except LookupError:
                body = raw.decode("utf-8", errors="replace")
            if "text/plain" in content_type:
                title, text = parts.hostname, body.strip()
            else:
                parser = PageText()
                parser.feed(body)
                title, text = parser.result()
            if len(text.strip()) < 40:
                raise ValueError("This page has too little readable text. Pages requiring login or JavaScript may not be supported.")
            return {"url": original, "resolved_url": current, "name": title or parts.hostname,
                    "text": text[:180_000], "truncated": len(text) > 180_000,
                    "fetched_at": datetime.now(timezone.utc).isoformat()}
        finally:
            connection.close()
    raise ValueError("This page redirected too many times.")
