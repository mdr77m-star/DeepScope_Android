# -*- coding: utf-8 -*-
"""Scoped subdomain discovery and HTTPS/SNI diagnostics for authorized domains.

This module deliberately limits active checks to TCP/443 on hostnames that are
strictly inside the user-supplied root domain. It does not scan IP ranges,
probe proxy ports, or attempt VPN tunnels / filtering bypasses.
"""
from __future__ import annotations

import concurrent.futures
import csv
import json
import os
import re
import socket
import ssl
import time
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Set
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from io import StringIO
from urllib.request import Request, urlopen

try:
    import certifi
except Exception:
    certifi = None

APP_DIR = Path(__file__).resolve().parent
WORDLIST_FILE = APP_DIR / "data" / "subdomain_words.txt"
MAX_CANDIDATES = 220
DNS_TIMEOUT = 4.0
TLS_TIMEOUT = 4.0
CT_TIMEOUT = 14.0


class ScanError(ValueError):
    """Raised when input cannot be safely scoped to a root domain."""


def normalize_domain(value: str) -> str:
    """Normalize a root domain and reject URLs, IPs, ports and malformed names."""
    value = (value or "").strip().lower().rstrip(".")
    if not value:
        raise ScanError("أدخل اسم النطاق أولاً.")
    if any(token in value for token in ("://", "/", "\\", "@", "?", "#")):
        raise ScanError("اكتب النطاق فقط دون https:// أو مسارات أو منافذ.")
    if ":" in value:
        raise ScanError("لا تدخل عنوان IP أو منفذ؛ أدخل نطاقاً مثل example.com.")
    try:
        value = value.encode("idna").decode("ascii")
    except UnicodeError:
        raise ScanError("اسم النطاق غير صالح.")
    if len(value) > 253 or "." not in value:
        raise ScanError("أدخل نطاقاً كاملاً مثل example.com.")
    labels = value.split(".")
    label_re = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
    if any(not label_re.match(label) for label in labels):
        raise ScanError("صيغة النطاق غير صحيحة.")
    # Avoid accepting an IPv4 literal as a root domain.
    if all(label.isdigit() for label in labels):
        raise ScanError("عنوان IP ليس نطاقاً جذرياً صالحاً لهذه الأداة.")
    return value


def is_in_scope(host: str, root: str) -> bool:
    host = (host or "").strip().lower().rstrip(".")
    return host == root or host.endswith("." + root)


def _read_wordlist() -> List[str]:
    try:
        lines = WORDLIST_FILE.read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = ["www", "api", "cdn", "mail", "vpn", "edge", "gateway", "dev", "staging"]
    cleaned = []
    for line in lines:
        line = line.strip().lower().strip(".")
        if line and not line.startswith("#") and re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+){0,2}", line):
            cleaned.append(line)
    return cleaned


def _verified_ssl_context() -> ssl.SSLContext:
    """Use certifi's CA bundle when available (important on Android builds)."""
    if certifi is not None:
        try:
            return ssl.create_default_context(cafile=certifi.where())
        except (OSError, ssl.SSLError):
            pass
    return ssl.create_default_context()


def _ct_discover(root: str) -> List[str]:
    """Passive Certificate Transparency lookup. Returns only names in root scope."""
    query = quote("%." + root, safe=".")
    url = "https://crt.sh/?q=" + query + "&output=json"
    request = Request(url, headers={"User-Agent": "DeepScope/1.0 (authorized DNS inventory)", "Accept": "application/json"})
    try:
        with urlopen(request, timeout=CT_TIMEOUT, context=_verified_ssl_context()) as response:
            raw = response.read(4 * 1024 * 1024)
        rows = json.loads(raw.decode("utf-8", "replace"))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
        return []

    found: Set[str] = set()
    if not isinstance(rows, list):
        return []
    for row in rows:
        if not isinstance(row, dict):
            continue
        names = str(row.get("name_value", "")).splitlines()
        for name in names:
            name = name.strip().lower().rstrip(".")
            if name.startswith("*."):
                name = name[2:]
            try:
                name = name.encode("idna").decode("ascii")
            except UnicodeError:
                continue
            if is_in_scope(name, root) and "*" not in name:
                found.add(name)
            if len(found) >= 800:
                return sorted(found)
    return sorted(found)


def collect_candidates(root: str, depth: int = 2, extra_hosts: str = "", use_ct: bool = True) -> Dict[str, object]:
    """Build a bounded candidate list from CT, a local wordlist and user entries."""
    root = normalize_domain(root)
    depth = max(1, min(3, int(depth)))
    candidates: Set[str] = {root}
    ct_count = 0
    if use_ct:
        for host in _ct_discover(root):
            if is_in_scope(host, root):
                candidates.add(host)
        ct_count = len(candidates) - 1

    for item in _read_wordlist():
        parts = item.split(".")
        if len(parts) <= depth:
            host = item + "." + root
            if is_in_scope(host, root):
                candidates.add(host)
        if len(candidates) >= MAX_CANDIDATES:
            break

    for host in (extra_hosts or "").replace(",", "\n").splitlines():
        host = host.strip().lower().rstrip(".")
        if not host:
            continue
        try:
            host = host.encode("idna").decode("ascii")
        except UnicodeError:
            continue
        # Extra SNI names are accepted only when they are descendants of root.
        if is_in_scope(host, root) and "*" not in host and len(host) <= 253:
            candidates.add(host)

    ordered = sorted(candidates, key=lambda x: (x.count("."), x))[:MAX_CANDIDATES]
    return {"root": root, "candidates": ordered, "ct_count": ct_count, "depth": depth}


def _resolve(host: str) -> List[str]:
    """Resolve host to a bounded list of unique IP addresses."""
    try:
        rows = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except (socket.gaierror, OSError):
        return []
    ips: List[str] = []
    for row in rows:
        address = row[4][0]
        if address not in ips:
            ips.append(address)
        if len(ips) >= 4:
            break
    return ips


def probe_https_sni(host: str, root: str) -> Dict[str, object]:
    """Check DNS and a verified TLS/SNI handshake on port 443 only."""
    result: Dict[str, object] = {
        "host": host,
        "ips": [],
        "dns_ok": False,
        "tcp_443": False,
        "tls_ok": False,
        "cert_valid": False,
        "tls_version": "—",
        "alpn": "—",
        "http_status": "—",
        "score": 0,
        "tier": "LOW",
        "error": "",
    }
    if not is_in_scope(host, root):
        result["error"] = "خارج النطاق المصرّح"
        return result

    ips = _resolve(host)
    result["ips"] = ips
    result["dns_ok"] = bool(ips)
    if not ips:
        result["error"] = "لم يتم العثور على سجل DNS"
        return result

    context = _verified_ssl_context()
    try:
        context.set_alpn_protocols(["http/1.1"])
    except (AttributeError, NotImplementedError):
        pass

    raw = None
    tls_sock = None
    try:
        raw = socket.create_connection((host, 443), timeout=TLS_TIMEOUT)
        result["tcp_443"] = True
        raw.settimeout(TLS_TIMEOUT)
        # SNI is set to the exact in-scope hostname, with normal CA and hostname verification.
        tls_sock = context.wrap_socket(raw, server_hostname=host)
        result["tls_ok"] = True
        result["cert_valid"] = True
        result["tls_version"] = tls_sock.version() or "—"
        result["alpn"] = tls_sock.selected_alpn_protocol() or "—"
        try:
            request = (
                "HEAD / HTTP/1.1\r\n"
                "Host: " + host + "\r\n"
                "User-Agent: DeepScope/1.0\r\n"
                "Connection: close\r\n\r\n"
            ).encode("ascii", "strict")
            tls_sock.sendall(request)
            first_line = tls_sock.recv(512).split(b"\r\n", 1)[0].decode("latin-1", "replace")
            match = re.match(r"^HTTP/\d(?:\.\d)?\s+(\d{3})", first_line)
            if match:
                result["http_status"] = match.group(1)
        except (OSError, UnicodeError, ssl.SSLError):
            # Some valid TLS endpoints intentionally do not answer HEAD.
            pass
    except ssl.SSLCertVerificationError:
        result["error"] = "اتصال TCP متاح لكن الشهادة أو اسم المضيف لم يجتز التحقق"
    except ssl.SSLError as exc:
        result["error"] = "فشل تفاوض TLS: " + str(exc)[:100]
    except (OSError, TimeoutError) as exc:
        result["error"] = "تعذّر اتصال 443: " + str(exc)[:100]
    finally:
        try:
            if tls_sock:
                tls_sock.close()
            elif raw:
                raw.close()
        except OSError:
            pass

    # This is a technical HTTPS/SNI readiness score, never a VPN-success probability.
    score = 20 if result["dns_ok"] else 0
    score += 20 if result["tcp_443"] else 0
    score += 35 if result["tls_ok"] else 0
    score += 15 if result["cert_valid"] else 0
    if result["tls_version"] not in ("—", "TLSv1", "TLSv1.1"):
        score += 5
    if result["http_status"] != "—":
        score += 5
    result["score"] = min(100, score)
    result["tier"] = "HIGH" if score >= 80 else ("MEDIUM" if score >= 50 else "LOW")
    return result


def run_scan(
    domain: str,
    depth: int = 2,
    extra_hosts: str = "",
    use_ct: bool = True,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
) -> Dict[str, object]:
    """Run bounded in-scope discovery and concurrent HTTPS checks."""
    started = time.time()
    discovered = collect_candidates(domain, depth, extra_hosts, use_ct)
    root = str(discovered["root"])
    candidates = list(discovered["candidates"])
    results: List[Dict[str, object]] = []
    total = len(candidates)
    done = 0

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as executor:
        futures = {executor.submit(probe_https_sni, host, root): host for host in candidates}
        for future in concurrent.futures.as_completed(futures):
            host = futures[future]
            try:
                row = future.result()
            except Exception as exc:  # defensive: one host must not abort the inventory
                row = {
                    "host": host, "ips": [], "dns_ok": False, "tcp_443": False,
                    "tls_ok": False, "cert_valid": False, "tls_version": "—",
                    "alpn": "—", "http_status": "—", "score": 0,
                    "tier": "LOW", "error": str(exc)[:120],
                }
            results.append(row)
            done += 1
            if progress_callback:
                try:
                    progress_callback(done, total, host)
                except Exception:
                    pass

    results.sort(key=lambda item: (-int(item.get("score", 0)), str(item.get("host", ""))))
    return {
        "root": root,
        "depth": discovered["depth"],
        "ct_count": discovered["ct_count"],
        "candidate_count": total,
        "resolved_count": sum(1 for row in results if row.get("dns_ok")),
        "tls_count": sum(1 for row in results if row.get("tls_ok")),
        "results": results,
        "elapsed_seconds": round(time.time() - started, 2),
    }


def report_to_csv(report: Dict[str, object]) -> str:
    """Return the complete report as UTF-8 CSV text for mobile clipboard export."""
    fields = ["host", "ips", "dns_ok", "tcp_443", "tls_ok", "cert_valid", "tls_version", "alpn", "http_status", "score", "tier", "error"]
    buffer = StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in report.get("results", []):
        item = dict(row)
        item["ips"] = ", ".join(item.get("ips", []))
        writer.writerow(item)
    return buffer.getvalue()


def export_csv(report: Dict[str, object], output_path: str) -> str:
    """Export a report to CSV. Returns the destination path."""
    fields = ["host", "ips", "dns_ok", "tcp_443", "tls_ok", "cert_valid", "tls_version", "alpn", "http_status", "score", "tier", "error"]
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in report.get("results", []):
            item = dict(row)
            item["ips"] = ", ".join(item.get("ips", []))
            writer.writerow(item)
    return output_path
