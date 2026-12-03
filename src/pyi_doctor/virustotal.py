"""VirusTotal lookup for built files: ``pyi-doctor scan``.

By default only the SHA-256 hash is sent (``GET /api/v3/files/{sha256}``); the
file itself leaves the machine only with ``upload=True``. An uploaded file is
shared by VirusTotal with its partners and may become downloadable by them, so
do not upload private or unreleased software you do not want shared.

The API key is read from ``VT_API_KEY`` or ``VIRUSTOTAL_API_KEY`` unless one is
passed. The public API allows 4 requests per minute; waiting for an upload's
analysis polls every 20 seconds.

Results come from third-party engines and can change at any time; a clean
result does not mean a file is safe or will not be flagged later. For each
engine that flags a file, :data:`FP_CONTACTS` gives a false-positive page when
one is known; otherwise VirusTotal's contact list is given. Submitting is up to
the user.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

API = "https://www.virustotal.com/api/v3"
GUI = "https://www.virustotal.com/gui/file/"
CONTACTS_PAGE = "https://docs.virustotal.com/docs/false-positive-contacts"
MAX_UPLOAD = 32 * 1024 * 1024  # /files limit; larger files need an upload URL
KEY_ENV = ("VT_API_KEY", "VIRUSTOTAL_API_KEY")

# engine name prefix (lower case) -> false-positive page, from VirusTotal's contact list
FP_CONTACTS = {
    "microsoft": "https://www.microsoft.com/en-us/wdsi/filesubmission",
    "avg": "http://www.avg.com/submit-sample",
    "eset": "https://support.eset.com/kb141/?page=content&id=SOLN141",
    "symantec": "https://symsubmit.symantec.com",
    "mcafee": "https://www.mcafee.com/support/s/article/000001921?language=en_US",
    "trendmicro": "https://www.trendmicro.com/en_us/about/legal/detection-reevaluation.html",
    "malwarebytes": "https://forums.malwarebytes.com/forum/122-false-positives/",
    "avira": "https://www.avira.com/en/analysis/submit-url",
    "fortinet": "https://www.fortiguard.com/faq/classificationdispute",
    "elastic": "https://discuss.elastic.co/t/submitting-false-positives/232322",
    "webroot": "https://support.threatintel.opentext.com/tools/change-request.php",
    "clamav": "http://www.clamav.net/reports/fp",
    "emsisoft": "https://www.emsisoft.com/en/support/contact/",
    "gdata": "https://www.gdata.de/help/en/general/GeneralInformation/submitFileAppURL/",
    "lionic": "https://www.lionic.com/supports/report-false-positive/",
    "vipre": "https://helpdesk.vipre.com/hc/en-us/requests/new",
    "secureage": "https://www.secureage.com/contact-us",
}

Opener = Callable[[urllib.request.Request, float], "object"]


@dataclass
class Detection:
    engine: str
    category: str  # malicious | suspicious
    result: str
    contact: str


@dataclass
class ScanResult:
    path: str
    sha256: str
    status: str  # found | not_found | uploaded | queued | no_key | error
    stats: Dict[str, int] = field(default_factory=dict)
    detections: List[Detection] = field(default_factory=list)
    link: str = ""
    message: str = ""

    @property
    def flagged(self) -> int:
        return int(self.stats.get("malicious", 0)) + int(self.stats.get("suspicious", 0))

    @property
    def engines(self) -> int:
        return sum(int(v) for k, v in self.stats.items() if k in ("malicious", "suspicious", "undetected", "harmless"))

    def to_dict(self) -> dict:
        d = asdict(self)
        d["flagged"] = self.flagged
        d["engines"] = self.engines
        return d

    def brief_dict(self) -> dict:
        d = {"file": Path(self.path).name, "status": self.status, "flagged": self.flagged, "engines": self.engines}
        if self.detections:
            d["detections"] = [f"{x.engine}: {x.result}" for x in self.detections]
        if self.link:
            d["link"] = self.link
        if self.message:
            d["message"] = self.message
        return d


def api_key(key: Optional[str] = None) -> Optional[str]:
    if key:
        return key
    for name in KEY_ENV:
        if os.environ.get(name):
            return os.environ[name].strip()
    return None


def contact_for(engine: str) -> str:
    e = engine.lower().replace(" ", "").replace("_", "")
    for prefix, url in FP_CONTACTS.items():
        if e.startswith(prefix):
            return url
    return CONTACTS_PAGE


def _default_open(req: urllib.request.Request, timeout: float):
    return urllib.request.urlopen(req, timeout=timeout)  # noqa: S310 - fixed https host


def _call(req: urllib.request.Request, opener: Optional[Opener], timeout: float) -> dict:
    with (opener or _default_open)(req, timeout) as resp:
        return json.loads(resp.read().decode("utf-8") or "{}")


def _detections(results: Dict[str, dict]) -> List[Detection]:
    out = []
    for name, r in sorted((results or {}).items()):
        cat = r.get("category")
        if cat in ("malicious", "suspicious"):
            engine = r.get("engine_name") or name
            out.append(Detection(engine, cat, str(r.get("result") or cat), contact_for(engine)))
    return out


def _multipart(path: Path) -> tuple:
    boundary = uuid.uuid4().hex
    head = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{path.name}\"\r\n"
            "Content-Type: application/octet-stream\r\n\r\n").encode()
    return boundary, head + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()


def scan(
    path,
    *,
    key: Optional[str] = None,
    upload: bool = False,
    wait: float = 300.0,
    timeout: float = 60.0,
    poll: float = 20.0,
    opener: Optional[Opener] = None,
    sleep: Callable[[float], None] = time.sleep,
) -> ScanResult:
    """Look up ``path`` on VirusTotal by hash; with ``upload=True`` send it when unknown.

    ``wait``: seconds to wait for an upload's analysis (0 = return right after
    the upload with status ``queued``). Network and API errors give status
    ``error`` instead of raising.
    """
    from .antivirus import sha256_file

    p = Path(path)
    digest = sha256_file(p)
    res = ScanResult(str(p), digest, "error", link=GUI + digest)
    k = api_key(key)
    if not k:
        res.status, res.link = "no_key", ""
        res.message = "set VT_API_KEY (free key: virustotal.com, account -> API key)"
        return res
    headers = {"x-apikey": k, "accept": "application/json"}
    try:
        try:
            data = _call(urllib.request.Request(f"{API}/files/{digest}", headers=headers), opener, timeout)
            attrs = data.get("data", {}).get("attributes", {})
            res.status = "found"
            res.stats = {k2: int(v) for k2, v in (attrs.get("last_analysis_stats") or {}).items()}
            res.detections = _detections(attrs.get("last_analysis_results") or {})
            return res
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise
        if not upload:
            res.status = "not_found"
            res.message = "hash not known to VirusTotal; --upload sends the file (shared with VirusTotal partners)"
            res.link = ""
            return res
        size = p.stat().st_size
        if size > MAX_UPLOAD:
            res.message = f"file is {size // (1024 * 1024)} MB; uploads over 32 MB are not supported, use the website"
            res.link = ""
            return res
        boundary, body = _multipart(p)
        req = urllib.request.Request(f"{API}/files", data=body, method="POST",
                                     headers={**headers, "content-type": f"multipart/form-data; boundary={boundary}"})
        analysis = _call(req, opener, timeout).get("data", {}).get("id")
        res.status = "queued"
        res.message = "uploaded; analysis not finished yet, run scan again later"
        if not analysis:
            return res
        deadline = time.monotonic() + wait
        while wait > 0 and time.monotonic() < deadline:
            sleep(poll)
            a = _call(urllib.request.Request(f"{API}/analyses/{analysis}", headers=headers), opener, timeout)
            attrs = a.get("data", {}).get("attributes", {})
            if attrs.get("status") == "completed":
                res.status, res.message = "uploaded", ""
                res.stats = {k2: int(v) for k2, v in (attrs.get("stats") or {}).items()}
                res.detections = _detections(attrs.get("results") or {})
                break
        return res
    except urllib.error.HTTPError as exc:
        res.link = ""
        res.message = {401: "API key rejected (401)", 429: "rate limit or quota reached (429); wait and retry"}.get(
            exc.code, f"VirusTotal API error {exc.code}")
        return res
    except (urllib.error.URLError, OSError, ValueError) as exc:
        res.link = ""
        res.message = f"request failed: {exc}"
        return res


def scan_lines(r: ScanResult, *, brief: bool = False) -> List[str]:
    name = Path(r.path).name
    if r.status in ("found", "uploaded"):
        head = f"{name}: {r.flagged}/{r.engines} engines flag it"
        lines = [head if brief else f"{head}  ({r.link})"]
        for d in r.detections:
            lines.append(f"  - {d.engine}: {d.result}" + ("" if brief else f"\n    false positive: {d.contact}"))
        if r.detections and not brief:
            lines.append("  (results are from third-party engines and can change; submitting is up to you)")
        return lines
    return [f"{name}: {r.status}" + (f" - {r.message}" if r.message else "")]


def notes_section(results: List[ScanResult]) -> str:
    """Lines for av-submission-notes.txt: detections and where to report them."""
    lines = ["", "VirusTotal results:"]
    for r in results:
        if r.status not in ("found", "uploaded"):
            continue
        lines.append(f"- {Path(r.path).name}: {r.flagged}/{r.engines} engines ({r.link})")
        for d in r.detections:
            lines.append(f"  {d.engine}: {d.result} -> {d.contact}")
    return "\n".join(lines) + "\n"
