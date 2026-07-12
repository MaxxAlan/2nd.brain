import os
import string
from pathlib import Path
from typing import List, Set
from app.db.sqlite import SQLiteDB

# System/OS folders to never scan
SYSTEM_DIRS = {
    "$Recycle.Bin", "System Volume Information", "ProgramData",
    "Windows", "Program Files", "Program Files (x86)",
    "Recovery", "PerfLogs", "MSOCache", "Intel",
    "AMD", "NVIDIA", "Qualcomm", "Package Cache",
    "scoop", "Packages", "Documents and Settings",
    "ProgramData", "hiberfil.sys", "pagefile.sys", "swapfile.sys"
}

# Build/tool folders to skip
BUILD_DIRS = {
    "node_modules", ".git", "venv", ".venv", "__pycache__",
    ".idea", ".vscode", "dist", "build", ".next", ".nuxt",
    "target", "bin", "obj", ".gradle", ".m2", "vendor",
    ".cache", "tmp", "temp", ".tox", "htmlcov", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", "__snapshots__"
}

# Binary/media extensions to skip
SKIP_EXTS = {
    ".exe", ".dll", ".so", ".dylib", ".bin", ".zip", ".tar",
    ".gz", ".rar", ".7z", ".png", ".jpg", ".jpeg", ".gif",
    ".mp4", ".mp3", ".wav", ".avi", ".mov", ".iso", ".sqlite",
    ".db", ".pyc", ".pyd", ".class", ".o", ".obj",
    ".woff", ".woff2", ".ttf", ".eot", ".ico", ".bmp",
}

# Project indicator files - if found in a directory, it's worth scanning
PROJECT_INDICATORS = {
    "package.json", "requirements.txt", "pyproject.toml", "setup.py", "setup.cfg",
    "Cargo.toml", "go.mod", "pom.xml", "build.gradle", "build.sbt",
    "Gemfile", "composer.json", "Makefile", "CMakeLists.txt",
    "Dockerfile", "docker-compose.yml", "docker-compose.yaml",
    ".gitignore", "README.md", "README.rst",
    "tsconfig.json", "vite.config.ts", "vite.config.js",
    "next.config.js", "next.config.mjs", "nuxt.config.js",
    "angular.json", "svelte.config.js",
    "src", "lib", "app", "pages", "components"
}


def get_fixed_drives() -> List[str]:
    """Discovers only fixed drives (HDD/SSD) on Windows to avoid hangs on empty/slow drives."""
    import ctypes
    drives = []
    try:
        bitmask = ctypes.windll.kernel32.GetLogicalDrives()
        for letter in string.ascii_uppercase:
            if bitmask & 1:
                drive_path = f"{letter}:\\"
                # GetDriveTypeW: 3 means DRIVE_FIXED
                drive_type = ctypes.windll.kernel32.GetDriveTypeW(drive_path)
                if drive_type == 3:  # DRIVE_FIXED
                    drives.append(drive_path)
            bitmask >>= 1
    except Exception:
        # Fallback to standard check
        for letter in string.ascii_uppercase:
            drive_path = f"{letter}:\\"
            if os.path.exists(drive_path):
                drives.append(drive_path)
    return drives


def discover_drives() -> List[str]:
    """Discovers all available fixed drives on Windows."""
    return get_fixed_drives()


def find_user_home() -> str:
    """Returns the current user's home directory."""
    return str(Path.home())


def scan_for_projects(root_path: str, max_depth: int = 3, 
                      found: Set[str] = None, limit: int = 200) -> List[str]:
    """
    Recursively scans a path looking for project directories.
    A directory is considered a project if it contains project indicator files.
    """
    if found is None:
        found = set()
    
    if len(found) >= limit:
        return list(found)
    
    try:
        root = Path(root_path)
        if not root.exists() or not root.is_dir():
            return list(found)
        
        for item in root.iterdir():
            if len(found) >= limit:
                break
            
            if not item.is_dir():
                continue
            
            name = item.name
            
            # Skip system and build directories
            if name in SYSTEM_DIRS or name in BUILD_DIRS:
                continue
            
            # Skip hidden directories
            if name.startswith(".") and name not in {".github", ".gitlab", ".vscode", ".idea"}:
                continue
            
            # Check if this directory is a project
            try:
                entries = {e.name for e in item.iterdir() if e.is_file()}
                subdirs = {e.name for e in item.iterdir() if e.is_dir()}
                
                is_project = bool(entries & PROJECT_INDICATORS)
                has_code_subdirs = bool(subdirs & {"src", "lib", "app", "pages", "components", "tests", "test"})
                
                if is_project or has_code_subdirs:
                    found.add(str(item.resolve().as_posix()))
                    continue  # Don't recurse deeper into project dirs
            except PermissionError:
                continue
            
            # Recurse deeper if not a project
            if max_depth > 0:
                scan_for_projects(str(item), max_depth - 1, found, limit)
    
    except PermissionError:
        pass
    
    return list(found)


def cleanup_monitored_paths():
    """Cleans up bad, redundant, or excessively large system paths from monitored_paths in SQLite DB."""
    import json
    from app.db.sqlite import get_db_connection
    try:
        existing = SQLiteDB.get_monitored_paths()
        if not existing:
            return
            
        home_dir = str(Path.home().resolve().as_posix())
        cleaned = []
        for path_str in existing:
            try:
                p = Path(path_str).resolve()
                posix_path = str(p.as_posix())
                
                # Skip if path does not exist
                if not p.exists():
                    continue
                    
                # NEVER monitor the home directory itself (causes massive traversal)
                if posix_path == home_dir:
                    continue
                    
                # NEVER monitor root of drives (e.g. C:/ or D:/)
                if p.parent == p:
                    continue
                    
                # Skip common giant system directories
                if any(part in SYSTEM_DIRS for part in p.parts):
                    continue
                    
                cleaned.append(posix_path)
            except Exception:
                continue
                
        # Remove redundant child paths if parent path is also monitored
        final_paths = []
        # Sort by path length so parent paths come first
        cleaned.sort(key=len)
        for p in cleaned:
            is_subpath = False
            for parent in final_paths:
                if p.startswith(parent + "/"):
                    is_subpath = True
                    break
            if not is_subpath:
                final_paths.append(p)
                
        # Save clean list back to settings table
        conn = get_db_connection()
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                     ("monitored_paths", json.dumps(final_paths)))
        conn.commit()
    except Exception as e:
        print(f"Error cleaning monitored paths: {str(e)}")


def auto_discover_paths() -> List[str]:
    """
    Smart auto-discovery:
    1. Always monitors the project root (D:\2nd.brain)
    2. Disabled automatic scanning of system folders (Desktop, Documents, Downloads)
       and other drives by default to prevent overloading Ollama and locking SQLite.
    """
    # First, run cleanup on existing paths
    cleanup_monitored_paths()
    
    existing = SQLiteDB.get_monitored_paths()
    existing_set = {str(Path(p).resolve().as_posix()) for p in existing}
    new_paths = []
    
    def add_path(p: str):
        posix = str(Path(p).resolve().as_posix())
        if posix not in existing_set:
            SQLiteDB.add_monitored_path(posix)
            new_paths.append(posix)
            existing_set.add(posix)
            
    # 1. Always monitor the current project root directory
    from app.config import settings
    base_dir = str(settings.BASE_DIR.resolve().as_posix())
    add_path(base_dir)
    
    # 2. Disabled automatic system folder scanning to prevent overloading and locking issues.
    # Users can manually add other directories via the files tab in the UI.
    
    return new_paths
