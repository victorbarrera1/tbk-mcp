"""Static checks for common Webpay Plus integration mistakes.

Looks at source files of any language with plain text rules, so it works on
PHP, JavaScript, Python, Ruby, Java or C# projects without parsing them.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

from .config import ALL_INTEGRATION_CODES, INTEGRATION_API_KEY_SECRET, PRODUCTION_HOST

SOURCE_SUFFIXES = {
    ".php", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".py", ".rb", ".java", ".kt",
    ".cs", ".go", ".env", ".yml", ".yaml", ".json", ".toml", ".ini", ".properties", ".vue", ".svelte",
}  # fmt: skip
SKIP_DIRS = {".git", "node_modules", "vendor", ".venv", "venv", "dist", "build", "__pycache__", ".next"}
MAX_BYTES = 1_000_000


@dataclass(frozen=True)
class Issue:
    rule: str
    severity: str  # "error" or "warning"
    path: str
    line: int
    message: str

    def to_dict(self) -> dict:
        return self.__dict__.copy()


RULES = {
    "TBK001": "Production host used with integration credentials",
    "TBK002": "Return handler doesn't handle a cancelled payment (TBK_TOKEN)",
    "TBK003": "Transaction is created but never committed",
    "TBK004": "Old SOAP Webpay integration",
    "TBK005": "API version older than 1.2",
    "TBK006": "Amount with decimals",
    "TBK007": "Literal buy_order longer than 26 characters",
    "TBK008": "Secret key written in source code",
    "TBK009": "vci validated instead of response_code",
    "TBK010": "Plain http return_url",
}


def _iter_files(root: Path) -> Iterator[Path]:
    if root.is_file():
        yield root
        return
    for path in root.rglob("*"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.is_file() and (path.suffix.lower() in SOURCE_SUFFIXES or path.name.startswith(".env")):
            try:
                if path.stat().st_size <= MAX_BYTES:
                    yield path
            except OSError:
                continue


def _line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


_INTEGRATION_CODE_RE = re.compile(r"\b(" + "|".join(sorted(ALL_INTEGRATION_CODES)) + r")\b")
_HEX64_RE = re.compile(r"\b[0-9A-Fa-f]{64}\b")
_SECRET_CTX_RE = re.compile(r"(api[_-]?key|secret|llave|tbk)", re.I)
_TEST_PATH_RE = re.compile(r"(^|[/\\])(tests?|spec|__tests__|fixtures?)([/\\]|$)|\.(test|spec)\.", re.I)


def check_file(path: Path, display: str) -> list[Issue]:
    try:
        text = path.read_text("utf-8", errors="replace")
    except OSError:
        return []
    issues: list[Issue] = []

    def add(rule: str, severity: str, index: int, message: str) -> None:
        issues.append(Issue(rule, severity, display, _line_of(text, index), message))

    is_test = bool(_TEST_PATH_RE.search(display))
    prod = text.find("webpay3g.transbank.cl")
    code = _INTEGRATION_CODE_RE.search(text)
    if prod >= 0 and code and not is_test:
        add("TBK001", "error", prod,
            f"{PRODUCTION_HOST} appears together with integration commerce code {code.group(1)}; "
            "production rejects integration credentials")  # fmt: skip

    if re.search(r"\btoken_ws\b", text) and not re.search(r"\bTBK_TOKEN\b", text):
        add("TBK002", "warning", text.find("token_ws"),
            "reads token_ws but never TBK_TOKEN; a cancelled payment or a form error must not be "
            "committed or shown as paid")  # fmt: skip

    soap = re.search(r"WebpayNormal|wsdl|WSWebpayService|libwebpay|webpay\.transbank\.cl/WSWebpay", text)
    if soap:
        add("TBK004", "error", soap.start(),
            "SOAP Webpay (WebpayNormal / WSDL) was replaced by the REST API; migrate to Webpay Plus REST")  # fmt: skip

    old = re.search(r"api/webpay/v1\.[01]\b", text)
    if old:
        add("TBK005", "warning", old.start(), f"uses {old.group(0)}; the current version is v1.2")

    for m in re.finditer(r"[\"']?amount[\"']?\s*(?:=>|[:=])\s*[\"']?(\d+[.,]\d{1,2})\b", text):
        add("TBK006", "warning", m.start(),
            f"amount {m.group(1)} has decimals; CLP amounts are whole pesos")  # fmt: skip

    for m in re.finditer(r"[\"']?buy_?order[\"']?\s*(?:=>|[:=])\s*[\"']([^\"'\n]{27,})[\"']", text, re.I):
        add("TBK007", "error", m.start(),
            f"buy_order '{m.group(1)[:30]}...' is {len(m.group(1))} characters; the limit is 26")  # fmt: skip

    for m in _HEX64_RE.finditer(text):
        if m.group(0).upper() == INTEGRATION_API_KEY_SECRET or is_test:
            continue
        window = text[max(0, m.start() - 80) : m.start()]
        if _SECRET_CTX_RE.search(window) and not path.name.startswith(".env"):
            add("TBK008", "error", m.start(),
                "a 64-character secret key is hardcoded; load it from an environment variable "
                "and rotate it if this was ever committed")  # fmt: skip

    vci = re.search(r"\bvci\b\s*(==|===|!=|!==|\bin\b|\.equals)", text)
    if vci:
        add("TBK009", "warning", vci.start(),
            "compares vci; Transbank adds new vci values without notice. Check response_code == 0 "
            "and status == AUTHORIZED instead")  # fmt: skip

    for m in re.finditer(
        r"return_?url[\"']?\s*(?:=>|[:=])\s*[\"'](http://(?!localhost|127\.0\.0\.1)[^\"']+)", text, re.I
    ):
        add("TBK010", "warning", m.start(),
            f"return_url {m.group(1)} uses http; production should use https")  # fmt: skip
    return issues


_CREATE_RE = re.compile(r"\.create\s*\(|transactions\b.{0,40}\bPOST|Transaction\(\)\.create|->create\(", re.I | re.S)
_COMMIT_RE = re.compile(r"\.commit\s*\(|->commit\(|\bPUT\b.{0,80}transactions|commit_transaction", re.I | re.S)
_WEBPAY_HINT_RE = re.compile(r"webpay|transbank|tbk", re.I)


def check(paths: Iterable[str | Path]) -> list[Issue]:
    issues: list[Issue] = []
    creates: list[tuple[str, int]] = []
    any_commit = False
    for root in paths:
        root = Path(root)
        for f in _iter_files(root):
            display = str(f.relative_to(root)) if root.is_dir() else str(f)
            issues.extend(check_file(f, display))
            try:
                text = f.read_text("utf-8", errors="replace")
            except OSError:
                continue
            if not _WEBPAY_HINT_RE.search(text):
                continue
            c = _CREATE_RE.search(text)
            if c:
                creates.append((display, _line_of(text, c.start())))
            if _COMMIT_RE.search(text):
                any_commit = True
    if creates and not any_commit:
        path, line = creates[0]
        issues.append(
            Issue(
                "TBK003",
                "error",
                path,
                line,
                "creates a Webpay transaction but nothing calls commit; without commit the "
                "payment is never confirmed and the order can't be marked as paid",
            )  # fmt: skip
        )
    issues.sort(key=lambda i: (i.path, i.line, i.rule))
    return issues
