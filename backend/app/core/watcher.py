import os
import sys
import hashlib
import time
import asyncio
import threading
from pathlib import Path

if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
from typing import List, Set
from concurrent.futures import ThreadPoolExecutor
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

from app.db.sqlite import SQLiteDB
from app.db.vector import VectorDB
from app.core.parser import DocumentParser
from app.core.chunker import Chunker
from app.core.indexer import index_file_3tier, _indexing_lock
from app.services.ollama_client import LLMService
from app.core.logger import activity_logger

# Exclude list for scanning - comprehensive for full-system scanning
EXCLUDE_DIRS = {
    # Build/tool directories
    "node_modules", ".git", "venv", ".venv", "__pycache__",
    ".idea", ".vscode", "dist", "build", "data",
    ".next", ".nuxt", "target", "bin", "obj", ".gradle", ".m2",
    "vendor", ".cache", "tmp", "temp", ".tox", "htmlcov",
    ".pytest_cache", ".mypy_cache", ".ruff_cache", "__snapshots__",
    # Windows system
    "Windows", "Program Files", "Program Files (x86)", "ProgramData",
    "$Recycle.Bin", "System Volume Information", "Recovery", "PerfLogs",
    "MSOCache", "Documents and Settings", "Packages",
    # Dev tools
    "scoop", "Intel", "AMD", "NVIDIA", "Qualcomm", "Package Cache",
    # App caches
    "AppData", "Roaming", "Local", "LocalLow",
    # Large folders
    "Android", "flutter", "sdk", "nuget", ".nuget",
    "node_modules", ".pnpm", ".yarn",
    # AI tool caches (transcript logs, task logs)
    ".gemini", ".copilot", ".continue", ".codium",
}
EXCLUDE_EXTS = {
    ".exe", ".dll", ".so", ".dylib", ".bin", ".zip", ".tar",
    ".gz", ".rar", ".7z",
    ".mp3", ".wav", ".iso", ".sqlite",
    ".db", ".db-wal", ".db-shm", ".db-journal",
    ".pyc", ".pyd", ".class", ".o", ".obj",
    ".woff", ".woff2", ".ttf", ".eot", ".ico",
    ".wasm", ".dat", ".cache", ".lock",
}
DOCUMENT_EXTS = {".pdf", ".docx", ".xlsx", ".pptx", ".doc", ".ppt", ".xls"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tiff", ".tif"}
VIDEO_EXTS = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".wmv", ".m4v"}

MAX_INDEXABLE_SIZE = 20 * 1024 * 1024  # 20 MB — supports research papers, large docs

def get_file_hash(file_path: Path) -> str:
    """Computes SHA-256 hash of file content."""
    sha256 = hashlib.sha256()
    try:
        with open(file_path, "rb") as f:
            while chunk := f.read(8192):
                sha256.update(chunk)
        return sha256.hexdigest()
    except Exception:
        return ""

def should_ignore(path: Path) -> bool:
    """Returns True if the path should be skipped (common junk/build folders)."""
    for part in path.parts:
        if part in EXCLUDE_DIRS:
            return True
    if path.suffix.lower() in EXCLUDE_EXTS:
        return True
    name = path.name
    # Skip Ollama model blobs, manifests, and other known junk filenames
    if name.startswith("sha256-") or name in ("latest", "config.json", "modelfile"):
        return True
    # Skip Windows registry and system files
    if name.startswith("NTUSER") or name.startswith("ntuser") or name.endswith(".blf") or name.endswith(".dat") and any(x in str(path).lower() for x in ("appdata", "windows", "registry")):
        return True
    # Skip files over size limit (db-wal, large binaries, etc.)
    try:
        if path.stat().st_size > MAX_INDEXABLE_SIZE:
            return True
    except (OSError, PermissionError):
        return True
    return False

class FileIndexingHandler:
    @staticmethod
    async def index_file(file_path: Path):
        """Indexes a single file using the 3-tier pipeline."""
        if should_ignore(file_path) or not file_path.is_file():
            return None
        posix_path = str(file_path.resolve().as_posix())
        if posix_path in _indexing_lock:
            return None
        return await index_file_3tier(file_path)

    @staticmethod
    async def process_log_errors(file_path: Path):
        """Scans log file for error patterns and logs them as memories for the Dashboard."""
        import re
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
                
            lines = content.splitlines()
            error_patterns = [
                re.compile(r"(exception|error|failed|fatal|traceback|invalid)", re.IGNORECASE)
            ]
            
            detected_errors = []
            for i, line in enumerate(lines):
                if any(pat.search(line) for pat in error_patterns):
                    # Take this line and up to 3 next lines for context
                    context = "\n".join(lines[i : min(i+4, len(lines))])
                    detected_errors.append((line.strip(), context))
                    
            if not detected_errors:
                return
                
            # Process the latest error
            latest_error_line, latest_error_context = detected_errors[-1]
            
            # Prevent duplicate alerts by checking memories
            existing_memories = SQLiteDB.get_memories(limit=50)
            existing_keys = {m["key"] for m in existing_memories if m["type"] == "error_alert"}
            
            if latest_error_line in existing_keys:
                return # Already alerted
                
            print(f"Log error detected: {latest_error_line}")
            activity_logger.warn("error_detector", f"Log error detected: {latest_error_line[:100]}", {"file": str(file_path)})
            
            # Find similar errors or guides in local database
            from app.services.search import HybridSearch
            
            suggested_solution = "Chưa tìm thấy hướng dẫn sửa lỗi này trong tài liệu cục bộ của bạn. Hãy hỏi AI Assistant!"
            search_results = await HybridSearch.search(latest_error_line, limit=1)
            
            if search_results:
                best_match = search_results[0]
                suggested_solution = f"Tìm thấy gợi ý sửa lỗi dựa trên file '{best_match['filename']}':\n{best_match['content']}"
                
            # Log the error alert to memories
            SQLiteDB.add_memory_sync("error_alert", latest_error_line, suggested_solution)
            
        except Exception as e:
            print(f"Error scanning log file {file_path}: {str(e)}")
            activity_logger.error("error_detector", f"Error scanning log file: {str(e)}", {"file": str(file_path)})

    @staticmethod
    def remove_file(file_path: Path):
        """Removes all trace of a file from index."""
        posix_path = str(file_path.resolve().as_posix())
        existing = SQLiteDB.get_file_by_path(posix_path)
        if existing:
            print(f"Removing file from index: {posix_path}")
            activity_logger.info("indexer", f"Removing file from index: {Path(posix_path).name}", {"path": posix_path})
            SQLiteDB.delete_file_by_path(posix_path)
            VectorDB.delete_chunks_by_file_id(existing["id"])


class WatcherEventHandler(FileSystemEventHandler):
    def __init__(self, loop: asyncio.AbstractEventLoop):
        self.loop = loop
        self._pending = {}  # path -> timer for debounce
        
    def _debounce(self, file_path: Path, callback):
        """Debounce file events — wait 2s after last event before indexing."""
        path_str = str(file_path)
        # Cancel any existing timer for this path
        if path_str in self._pending:
            self._pending[path_str].cancel()
        # Set new timer
        timer = threading.Timer(2.0, callback)
        self._pending[path_str] = timer
        timer.start()
        
    def on_modified(self, event):
        if not event.is_directory:
            file_path = Path(event.src_path)
            def _do_index():
                self._pending.pop(str(file_path), None)
                asyncio.run_coroutine_threadsafe(
                    FileIndexingHandler.index_file(file_path), self.loop
                )
            self._debounce(file_path, _do_index)

    def on_created(self, event):
        if not event.is_directory:
            file_path = Path(event.src_path)
            def _do_index():
                self._pending.pop(str(file_path), None)
                asyncio.run_coroutine_threadsafe(
                    FileIndexingHandler.index_file(file_path), self.loop
                )
            self._debounce(file_path, _do_index)

    def on_deleted(self, event):
        if not event.is_directory:
            file_path = Path(event.src_path)
            FileIndexingHandler.remove_file(file_path)

    def on_moved(self, event):
        if not event.is_directory:
            src_path = Path(event.src_path)
            dest_path = Path(event.dest_path)
            FileIndexingHandler.remove_file(src_path)
            asyncio.run_coroutine_threadsafe(
                FileIndexingHandler.index_file(dest_path), self.loop
            )


class DirectoryWatcher:
    def __init__(self):
        self.observer = None
        self.event_handler = None
        self.loop = None
        self.thread_executor = ThreadPoolExecutor(max_workers=4)

    async def scan_git_history(self, repo_path: Path):
        """Scans recent git history of the directory and adds to Knowledge Graph."""
        git_dir = repo_path / ".git"
        if not git_dir.exists():
            return
            
        print(f"Scanning Git history for repo: {repo_path}")
        activity_logger.info("git", f"Scanning Git history: {repo_path.name}", {"path": str(repo_path)})
        try:
            import subprocess
            cmd = ["git", "log", "--name-only", "--pretty=format:%H|%an|%ad|%s", "-n", "30"]
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=str(repo_path)
            )
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                print(f"Git log failed: {stderr.decode('utf-8', errors='ignore')}")
                activity_logger.error("git", "Git log command failed", {"repo": str(repo_path)})
                return
                
            output = stdout.decode('utf-8', errors='ignore')
            commits_raw = output.split("\n\n")
            for block in commits_raw:
                if not block.strip():
                    continue
                lines = block.strip().split("\n")
                if not lines:
                    continue
                
                info_line = lines[0]
                modified_files = lines[1:]
                
                parts = info_line.split("|")
                if len(parts) < 4:
                    continue
                    
                c_hash = parts[0]
                author = parts[1]
                date_str = parts[2]
                message = parts[3]
                
                commit_node_id = f"commit:{c_hash}"
                author_node_id = f"author:{author.lower().replace(' ', '_')}"
                
                SQLiteDB.add_node(commit_node_id, "commit", message[:40] + "...", {
                    "hash": c_hash,
                    "message": message,
                    "date": date_str
                })
                SQLiteDB.add_node(author_node_id, "author", author, {
                    "name": author
                })
                
                SQLiteDB.add_edge(author_node_id, commit_node_id, "authored")
                
                for f in modified_files:
                    f = f.strip()
                    if f:
                        file_abs_path = (repo_path / f).resolve().as_posix()
                        file_node_id = f"file:{file_abs_path}"
                        if Path(file_abs_path).exists():
                            SQLiteDB.add_edge(commit_node_id, file_node_id, "modified")
                            
        except Exception as e:
            print(f"Failed scanning Git repository {repo_path}: {str(e)}")
            activity_logger.error("git", f"Failed scanning Git repo: {str(e)}", {"repo": str(repo_path)})

    def _enumerate_files_sync(self, scan_path: Path, max_files: int, max_file_size: int, max_doc_size: int, max_video_size: int) -> List[Path]:
        """Synchronous file enumeration — runs in a thread to avoid blocking the event loop."""
        files_to_index = []
        for root, dirs, files in os.walk(scan_path):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
            for file in files:
                if len(files_to_index) >= max_files:
                    break
                file_path = Path(root) / file
                if not should_ignore(file_path):
                    try:
                        ext = file_path.suffix.lower()
                        if ext in VIDEO_EXTS:
                            max_size = max_video_size
                        elif ext in DOCUMENT_EXTS:
                            max_size = max_doc_size
                        else:
                            max_size = max_file_size
                        if file_path.stat().st_size <= max_size:
                            files_to_index.append(file_path)
                    except (OSError, PermissionError):
                        pass
            if len(files_to_index) >= max_files:
                break
        return files_to_index

    async def scan_all(self):
        """Scans all monitored paths and processes new/changed files.
        File enumeration runs in a thread to avoid blocking the event loop.
        Limits: max 500 files per path, max 5MB per file for indexing.
        """
        paths = SQLiteDB.get_monitored_paths()
        print(f"Starting initial scan of {len(paths)} monitored paths")
        activity_logger.info("watcher", f"Starting scan of {len(paths)} monitored paths")
        
        MAX_FILES_PER_PATH = 10000
        MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB default
        MAX_DOC_SIZE = 50 * 1024 * 1024  # 50MB for documents (PDF, DOCX, etc.)
        MAX_VIDEO_SIZE = 80 * 1024 * 1024 * 1024  # 80GB for video files
        
        for path_str in paths:
            scan_path = Path(path_str)
            if not scan_path.exists():
                continue
                
            # Scan git log if it is a git repository
            await self.scan_git_history(scan_path)
            await asyncio.sleep(0)  # yield to event loop
            
            # Recursively find all files — run in thread to avoid blocking event loop
            loop = asyncio.get_event_loop()
            files_to_index = await loop.run_in_executor(
                self.thread_executor,
                self._enumerate_files_sync,
                scan_path, MAX_FILES_PER_PATH, MAX_FILE_SIZE, MAX_DOC_SIZE, MAX_VIDEO_SIZE
            )
            
            print(f"Found {len(files_to_index)} candidate files in {path_str}")
            activity_logger.info("scan", f"Found {len(files_to_index)} files in {Path(path_str).name}", {"path": path_str, "count": len(files_to_index)})
            
            # Index files sequentially, yield every file to keep event loop responsive
            indexed_count = 0
            skipped_count = 0
            failed_count = 0
            for i, fp in enumerate(files_to_index):
                try:
                    result = await FileIndexingHandler.index_file(fp)
                    if result and result.get("status") == "indexed":
                        indexed_count += 1
                    else:
                        skipped_count += 1
                    
                    if i % 50 == 0 and i > 0:
                        print(f"Scanning: checked {i}/{len(files_to_index)} files...")
                    await asyncio.sleep(0)  # yield to event loop every file
                except Exception as e:
                    failed_count += 1
                    print(f"Failed indexing file {fp}: {str(e)}")
                    activity_logger.error("indexer", f"Failed indexing: {fp.name}: {str(e)}", {"path": str(fp)})
            
            summary_str = f"Scan complete for {path_str}: Checked {len(files_to_index)} files. Updated {indexed_count} files, skipped {skipped_count} unchanged, errors: {failed_count}."
            print(summary_str)
            activity_logger.info("scan", f"Scan complete for {Path(path_str).name}: checked {len(files_to_index)} files, updated {indexed_count}, skipped {skipped_count}")

    def start(self, loop: asyncio.AbstractEventLoop):
        """Starts real-time watcher thread."""
        self.loop = loop
        paths = SQLiteDB.get_monitored_paths()
        
        if not paths:
            print("No paths configured to watch.")
            activity_logger.warn("watcher", "No paths configured to watch")
            return
            
        self.event_handler = WatcherEventHandler(loop)
        self.observer = Observer()
        
        for path_str in paths:
            path = Path(path_str)
            if path.exists() and path.is_dir():
                self.observer.schedule(self.event_handler, path=str(path), recursive=True)
                print(f"Watching directory: {path_str}")
                activity_logger.info("watcher", f"Watching: {path_str}")
                
        self.observer.start()

    def stop(self):
        """Stops the real-time watcher."""
        if self.observer:
            self.observer.stop()
            self.observer.join()
            print("Watcher observer stopped.")
            activity_logger.info("watcher", "Watcher observer stopped")
            self.observer = None
            
    def restart(self, loop: asyncio.AbstractEventLoop):
        """Restarts observer (used when user modifies monitored paths list)."""
        self.stop()
        self.start(loop)
