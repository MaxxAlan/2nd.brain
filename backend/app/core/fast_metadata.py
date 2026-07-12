import os
import re
import ast
import hashlib
import time
from pathlib import Path
from typing import Dict, Any, List, Set

# Extension → language mapping
LANG_MAP = {
    ".py": "python", ".pyw": "python",
    ".js": "javascript", ".jsx": "javascript",
    ".ts": "typescript", ".tsx": "typescript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".cpp": "cpp", ".cxx": "cpp", ".cc": "cpp",
    ".c": "c", ".h": "c",
    ".cs": "csharp",
    ".php": "php",
    ".rb": "ruby",
    ".swift": "swift",
    ".kt": "kotlin", ".kts": "kotlin",
    ".r": "r", ".R": "r",
    ".scala": "scala",
    ".lua": "lua",
    ".sh": "shell", ".bash": "shell", ".zsh": "shell",
    ".ps1": "powershell", ".psm1": "powershell",
    ".bat": "batch", ".cmd": "batch",
    ".sql": "sql",
    ".html": "html", ".htm": "html",
    ".css": "css", ".scss": "scss", ".less": "less",
    ".json": "json", ".yaml": "yaml", ".yml": "yaml", ".toml": "toml",
    ".xml": "xml",
    ".md": "markdown", ".mdx": "markdown",
    ".tex": "latex",
    ".dart": "dart",
    ".vue": "vue",
    ".svelte": "svelte",
}

# File patterns that are "valuable" for AI summary (Tier 3)
VALUABLE_PATTERNS = re.compile(
    r"(readme|report|research|meeting|architecture|journal|design|proposal|spec|rfc|adr|changelog|release|notes|summary|overview|guide|tutorial|documentation|doc)",
    re.IGNORECASE
)
VALUABLE_EXTS = {".md", ".mdx", ".txt", ".rst", ".doc", ".docx", ".pdf", ".pptx", ".tex"}

# Code extensions (skip AI summary)
CODE_EXTS = {
    ".py", ".pyw", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".java",
    ".cpp", ".cxx", ".cc", ".c", ".h", ".cs", ".php", ".rb", ".swift",
    ".kt", ".kts", ".r", ".scala", ".lua", ".sh", ".bash", ".ps1",
    ".bat", ".sql", ".html", ".css", ".scss", ".less", ".json", ".yaml",
    ".yml", ".toml", ".xml", ".dart", ".vue", ".svelte", ".ipynb",
}


def get_file_hash(file_path: Path) -> str:
    sha256 = hashlib.sha256()
    try:
        with open(file_path, "rb") as f:
            while chunk := f.read(8192):
                sha256.update(chunk)
        return sha256.hexdigest()
    except Exception:
        return ""


def detect_language(file_path: Path) -> str:
    ext = file_path.suffix.lower()
    return LANG_MAP.get(ext, "unknown")


def extract_deps(file_path: Path, text: str) -> List[str]:
    """Extract import/dependency names from code. Fast regex/AST, no LLM."""
    ext = file_path.suffix.lower()
    deps = []

    if ext == ".py":
        try:
            tree = ast.parse(text[:50000])  # cap to avoid slow parses
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        deps.append(alias.name.split(".")[0])
                elif isinstance(node, ast.ImportFrom) and node.module:
                    deps.append(node.module.split(".")[0])
        except Exception:
            pass

    elif ext in (".js", ".ts", ".jsx", ".tsx"):
        deps = list(set(
            (m[0] or m[1]) for m in re.findall(
                r'(?:import\s+(?:[\w\s{},*]*\s+from\s+)?[\'"]([^\'"\s]+)[\'"])'
                r'|(?:require\([\'"]([^\'"]+)[\'"]\))',
                text[:50000]
            )
            if (m[0] or m[1]) and not (m[0] or m[1]).startswith(".")
        ))

    elif ext == ".go":
        deps = list(set(re.findall(r'import\s+[\'"]([^\'"]+)[\'"]', text[:50000])))

    elif ext == ".rs":
        deps = list(set(
            m.split("::")[0] for m in re.findall(r'use\s+([\w::]+)', text[:50000]) if m
        ))

    return deps[:30]  # cap


def extract_text_preview(file_path: Path, max_chars: int = 2000) -> str:
    """Read first N chars of text-based files. No parsing, no LLM."""
    ext = file_path.suffix.lower()
    text_exts = {".md", ".txt", ".py", ".js", ".ts", ".jsx", ".tsx", ".go", ".rs",
                 ".java", ".c", ".h", ".cpp", ".cs", ".php", ".rb", ".yaml", ".yml",
                 ".json", ".toml", ".xml", ".html", ".css", ".sh", ".sql", ".r",
                 ".dart", ".vue", ".svelte", ".latex", ".tex", ".ini", ".conf"}
    if ext not in text_exts:
        return ""
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read(max_chars)
    except Exception:
        return ""


def is_valuable_file(file_path: Path) -> bool:
    """Check if file deserves AI summary (Tier 3)."""
    ext = file_path.suffix.lower()
    name = file_path.stem.lower()
    if ext in VALUABLE_EXTS and VALUABLE_PATTERNS.search(name):
        return True
    # Markdown/text files with substantial content
    if ext in (".md", ".txt") and file_path.stat().st_size > 1024:
        return True
    return False


def extract_fast_metadata(file_path: Path) -> Dict[str, Any]:
    """
    Tier 1: Fast metadata extraction. No LLM, no embedding.
    Returns: hash, size, mtime, language, deps, text_preview, is_valuable.
    """
    stat = file_path.stat()
    ext = file_path.suffix.lower()
    
    # Skip actively-growing log files (re-indexing waste)
    is_active_log = False
    if ext == ".log" or "log" in file_path.stem.lower():
        # Check if file was modified in last 60 seconds
        if time.time() - stat.st_mtime < 60:
            is_active_log = True

    text_preview = extract_text_preview(file_path)

    return {
        "hash": get_file_hash(file_path),
        "size_bytes": stat.st_size,
        "last_modified": stat.st_mtime,
        "extension": ext,
        "language": detect_language(file_path),
        "dependencies": extract_deps(file_path, text_preview) if ext in CODE_EXTS else [],
        "text_preview": text_preview,
        "is_valuable": is_valuable_file(file_path),
        "is_active_log": is_active_log,
    }
