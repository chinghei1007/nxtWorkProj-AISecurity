#!/usr/bin/env python3
"""
Create a first-pass security inventory for a repository.

The script is intentionally conservative: it prints file paths, line numbers,
and pattern names, but not line contents, so likely secrets are not exposed in
the terminal output. Use findings as leads for manual review, not conclusions.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable


DEFAULT_EXCLUDES = {
    ".git",
    ".hg",
    ".svn",
    ".idea",
    ".vscode",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "bower_components",
    "vendor",
    "dist",
    "build",
    "coverage",
    ".next",
    ".nuxt",
    "out",
    "target",
    "bin",
    "obj",
    ".terraform",
}

TEXT_EXTENSIONS = {
    ".c",
    ".cc",
    ".cfg",
    ".conf",
    ".config",
    ".cpp",
    ".cs",
    ".css",
    ".dart",
    ".env",
    ".go",
    ".gradle",
    ".graphql",
    ".h",
    ".hpp",
    ".htm",
    ".html",
    ".ini",
    ".java",
    ".js",
    ".json",
    ".jsx",
    ".kt",
    ".kts",
    ".lua",
    ".md",
    ".mjs",
    ".php",
    ".pl",
    ".properties",
    ".proto",
    ".ps1",
    ".py",
    ".rb",
    ".rs",
    ".scala",
    ".sh",
    ".sql",
    ".swift",
    ".tf",
    ".toml",
    ".ts",
    ".tsx",
    ".vue",
    ".xml",
    ".yaml",
    ".yml",
}

MANIFEST_NAMES = {
    "package.json",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "requirements.txt",
    "requirements-dev.txt",
    "pyproject.toml",
    "poetry.lock",
    "Pipfile",
    "Pipfile.lock",
    "go.mod",
    "go.sum",
    "Cargo.toml",
    "Cargo.lock",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "Gemfile",
    "Gemfile.lock",
    "composer.json",
    "composer.lock",
    "mix.exs",
    "rebar.config",
    "pubspec.yaml",
    "Podfile",
    "Package.swift",
    "Dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "terraform.tf",
    ".github",
}

PATTERNS = {
    "secret-indicator": [
        r"-----BEGIN (RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----",
        r"AKIA[0-9A-Z]{16}",
        r"ASIA[0-9A-Z]{16}",
        r"ghp_[A-Za-z0-9_]{30,}",
        r"github_pat_[A-Za-z0-9_]{50,}",
        r"xox[baprs]-[A-Za-z0-9-]{20,}",
        r"(?i)(api[_-]?key|secret|token|password|passwd|pwd)\s*[:=]\s*['\"][^'\"\s]{12,}",
    ],
    "auth-access-control": [
        r"(?i)\b(authenticate|authorize|permission|policy|role|tenant|organization|owner|admin|isAdmin|acl|rbac)\b",
    ],
    "command-exec": [
        r"\b(exec|spawn|execFile|fork)\s*\(",
        r"\bsubprocess\.(Popen|run|call|check_call|check_output)\s*\(",
        r"\bos\.system\s*\(",
        r"\beval\s*\(",
        r"\bRuntime\.getRuntime\(\)\.exec\s*\(",
        r"\bProcessBuilder\s*\(",
    ],
    "unsafe-deserialization": [
        r"\bpickle\.loads?\s*\(",
        r"\byaml\.load\s*\(",
        r"\bMarshal\.load\s*\(",
        r"\bObjectInputStream\b",
        r"\bunserialize\s*\(",
        r"\bJSON\.parse\s*\(",
    ],
    "sql-or-query-construction": [
        r"(?i)\b(select|insert|update|delete)\b.+(\+|\$\{|%s|format\(|f['\"])",
        r"\brawQuery\s*\(",
        r"\bcreateQuery\s*\(",
        r"\bsequelize\.query\s*\(",
        r"\bknex\.raw\s*\(",
        r"\bdb\.raw\s*\(",
    ],
    "ssrf-network": [
        r"\b(fetch|axios|request|got|urllib|requests\.|http\.Get|http\.Post|WebClient|RestTemplate)\b",
        r"(?i)\b(url|uri|callback|webhook|redirect|proxy|metadata)\b",
    ],
    "file-path-upload": [
        r"(?i)\b(upload|download|filename|filepath|path\.join|sendfile|readfile|writefile|extract|archive|zip|tar)\b",
    ],
    "crypto-random": [
        r"(?i)\b(md5|sha1|des|rc4|ecb|Math\.random|random\.random|srand|createCipher|crypto|encrypt|decrypt|sign|verify|jwt)\b",
    ],
    "cors-csrf-xss": [
        r"(?i)\b(cors|csrf|xsrf|origin|postMessage|innerHTML|dangerouslySetInnerHTML|bypassSecurityTrust|sanitizeHtml|Content-Security-Policy)\b",
    ],
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create a first-pass security inventory for a repository.")
    parser.add_argument("repo", nargs="?", default=".", help="Repository path to inspect.")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of text.")
    parser.add_argument("--max-findings", type=int, default=500, help="Maximum pattern hits to return.")
    parser.add_argument(
        "--include-hidden",
        action="store_true",
        help="Include hidden directories other than the hard-coded excludes.",
    )
    return parser.parse_args()


def should_skip_dir(path: Path, include_hidden: bool) -> bool:
    name = path.name
    if name in DEFAULT_EXCLUDES:
        return True
    return not include_hidden and name.startswith(".") and name not in {".github"}


def iter_files(root: Path, include_hidden: bool) -> Iterable[Path]:
    for current_root, dirs, files in os.walk(root):
        current = Path(current_root)
        dirs[:] = [d for d in dirs if not should_skip_dir(current / d, include_hidden)]
        for name in files:
            path = current / name
            if not include_hidden and any(part.startswith(".") and part != ".github" for part in path.relative_to(root).parts[:-1]):
                continue
            yield path


def is_probably_text(path: Path) -> bool:
    if path.name in MANIFEST_NAMES:
        return True
    if path.suffix.lower() in TEXT_EXTENSIONS:
        return True
    try:
        with path.open("rb") as handle:
            chunk = handle.read(2048)
        return b"\x00" not in chunk
    except OSError:
        return False


def safe_read_lines(path: Path) -> list[str]:
    try:
        return path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []


def rel(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def classify_file(path: Path) -> list[str]:
    lowered = path.as_posix().lower()
    labels = []
    if any(part in lowered for part in ["/test", "/tests", "/spec", "__tests__"]):
        labels.append("tests")
    if any(part in lowered for part in ["/controller", "/controllers", "/route", "/routes", "/resolver", "/api/"]):
        labels.append("entrypoints")
    if any(part in lowered for part in ["auth", "session", "permission", "policy", "tenant", "role", "admin"]):
        labels.append("security-critical")
    if any(part in lowered for part in [".github/workflows", "dockerfile", "docker-compose", "terraform", "/k8s", "/helm", ".tf"]):
        labels.append("deployment-ci-iac")
    return labels


def build_inventory(root: Path, max_findings: int, include_hidden: bool) -> dict:
    root = root.resolve()
    extension_counts: Counter[str] = Counter()
    manifests: list[str] = []
    classified: dict[str, list[str]] = defaultdict(list)
    pattern_hits: list[dict[str, object]] = []
    compiled = {
        category: [re.compile(pattern) for pattern in patterns]
        for category, patterns in PATTERNS.items()
    }

    total_files = 0
    text_files = 0

    for path in iter_files(root, include_hidden):
        total_files += 1
        extension_counts[path.suffix.lower() or "<none>"] += 1
        relative = rel(path, root)

        if path.name in MANIFEST_NAMES or relative in MANIFEST_NAMES or "/.github/workflows/" in f"/{relative}":
            manifests.append(relative)

        for label in classify_file(path):
            classified[label].append(relative)

        if len(pattern_hits) >= max_findings or not is_probably_text(path):
            continue

        text_files += 1
        for line_no, line in enumerate(safe_read_lines(path), start=1):
            for category, regexes in compiled.items():
                if any(regex.search(line) for regex in regexes):
                    pattern_hits.append(
                        {
                            "category": category,
                            "path": relative,
                            "line": line_no,
                        }
                    )
                    break
            if len(pattern_hits) >= max_findings:
                break

    return {
        "root": root.as_posix(),
        "total_files": total_files,
        "text_files_scanned": text_files,
        "top_extensions": extension_counts.most_common(25),
        "manifests": sorted(set(manifests)),
        "classified_files": {key: sorted(set(value))[:100] for key, value in sorted(classified.items())},
        "pattern_hits_truncated": len(pattern_hits) >= max_findings,
        "pattern_hits": pattern_hits,
    }


def emit_text(inventory: dict) -> None:
    print(f"Root: {inventory['root']}")
    print(f"Files: {inventory['total_files']} total, {inventory['text_files_scanned']} text scanned")
    print("")
    print("Top extensions:")
    for ext, count in inventory["top_extensions"]:
        print(f"  {ext}: {count}")
    print("")
    print("Dependency/build/deployment manifests:")
    if inventory["manifests"]:
        for item in inventory["manifests"]:
            print(f"  {item}")
    else:
        print("  none found")
    print("")
    print("Classified files:")
    if inventory["classified_files"]:
        for label, files in inventory["classified_files"].items():
            print(f"  {label}:")
            for item in files[:25]:
                print(f"    {item}")
            if len(files) > 25:
                print(f"    ... {len(files) - 25} more")
    else:
        print("  none found")
    print("")
    print("Pattern hits (line contents intentionally omitted):")
    if inventory["pattern_hits"]:
        for hit in inventory["pattern_hits"]:
            print(f"  {hit['category']}: {hit['path']}:{hit['line']}")
        if inventory["pattern_hits_truncated"]:
            print("  ... truncated; increase --max-findings for more")
    else:
        print("  none found")


def main() -> int:
    args = parse_args()
    root = Path(args.repo)
    if not root.exists():
        raise SystemExit(f"Repository path does not exist: {root}")
    inventory = build_inventory(root, args.max_findings, args.include_hidden)
    if args.json:
        print(json.dumps(inventory, indent=2, sort_keys=True))
    else:
        emit_text(inventory)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
