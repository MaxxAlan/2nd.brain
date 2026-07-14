import asyncio
import os
import sys
import time
from pathlib import Path
from typing import Dict, Any, Optional, Set

if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from app.core.fast_metadata import extract_fast_metadata, CODE_EXTS
from app.core.parser import DocumentParser
from app.core.chunker import Chunker
from app.db.sqlite import SQLiteDB
from app.db.vector import VectorDB
from app.services.ollama_client import LLMService
from app.core.logger import activity_logger
from app.config import settings

# T5 re-export for convenience
from app.core.tier5_topics import tier5_generate_topics

# Files currently being indexed — watcher skips these
_indexing_lock: Set[str] = set()

# Recently indexed files — cooldown to prevent re-index loops
_recently_indexed: Dict[str, float] = {}
_COOLDOWN_SECONDS = 300  # 5 minutes


async def tier1_metadata(file_path: Path) -> Dict[str, Any]:
    """Tier 1: Fast metadata. No LLM. Instant."""
    return extract_fast_metadata(file_path)


MAX_EMBED_CHUNKS = 50  # Cap embedding per file — prevents huge JSON/schema files from stalling


async def tier2_embedding(file_id: int, text: str) -> int:
    """Tier 2: Chunk + embed. Uses nomic-embed (fast)."""
    chunk_size = int(SQLiteDB.get_setting("chunk_size", "1000"))
    overlap = int(SQLiteDB.get_setting("chunk_overlap", "100"))
    chunks = Chunker.chunk_text(text, chunk_size=chunk_size, overlap=overlap)
    if not chunks:
        return 0

    # Cap: only embed first N chunks, save rest for FTS only
    embed_chunks = chunks[:MAX_EMBED_CHUNKS]
    skip_chunks = chunks[MAX_EMBED_CHUNKS:]

    vector_data = []
    for c in embed_chunks:
        # Truncate chunk to avoid Ollama context length error (max ~8192 tokens)
        content = c["content"][:8000]
        vector = await LLMService.get_embedding(content)
        SQLiteDB.insert_chunk(file_id, c["index"], content, c["hash"])
        if vector is not None:
            vector_data.append({
                "id": f"{file_id}::{c['index']}",
                "file_id": file_id,
                "chunk_index": c["index"],
                "content": content,
                "vector": vector
            })

    if vector_data:
        VectorDB.add_chunks(vector_data)

    # Save remaining chunks for FTS keyword search (no embedding)
    for c in skip_chunks:
        try:
            SQLiteDB.insert_chunk(file_id, c["index"], c["content"][:8000], c["hash"])
        except Exception:
            pass

    return len(chunks)


async def tier3_summary(text: str, filename: str) -> Dict[str, Any]:
    """Tier 3: AI summary. Only for valuable files. Uses LLM."""
    return await LLMService.analyze_document(text, filename)


async def auto_link_similar(file_id: int, file_node_id: str):
    """After T2 embedding, auto-create related_to edges to similar files."""
    try:
        similar = VectorDB.find_similar_files(
            file_id,
            limit=settings.SEMANTIC_LINK_MAX,
            min_score=settings.SEMANTIC_LINK_THRESHOLD,
        )
        for s in similar:
            related_path = SQLiteDB.get_file_by_id(s["file_id"])
            if not related_path:
                continue
            related_node = f"file:{related_path['path']}"
            SQLiteDB.add_edge(file_node_id, related_node, "related_to", weight=round(s["score"], 3))
        if similar:
            print(f"[LINK] {len(similar)} semantic links created")
    except Exception as e:
        print(f"[LINK] Error: {e}")


async def index_file_3tier(file_path: Path) -> Dict[str, Any]:
    """
    Full 3-tier indexing pipeline with auto-recovery on failure.
    """
    posix_path = str(file_path.resolve().as_posix())
    
    # Skip if already being indexed
    if posix_path in _indexing_lock:
        return {"status": "skipped", "reason": "already indexing", "file": file_path.name}
    _indexing_lock.add(posix_path)
    
    try:
        result = await _index_file_3tier_inner(file_path)
        
        # If indexing failed, attempt recovery
        if result.get("status") == "error":
            print(f"[RECOVERY] Retrying: {file_path.name}")
            try:
                # Clean up corrupted data
                SQLiteDB.delete_file_by_path(posix_path)
                # Retry once
                result = await _index_file_3tier_inner(file_path)
            except Exception as e2:
                print(f"[RECOVERY FAILED] {file_path.name}: {e2}")
                # Final cleanup
                try:
                    SQLiteDB.delete_file_by_path(posix_path)
                except Exception:
                    pass
        
        return result
    finally:
        _indexing_lock.discard(posix_path)


async def _index_file_3tier_inner(file_path: Path) -> Dict[str, Any]:
    start = time.time()
    posix_path = str(file_path.resolve().as_posix())
    filename = file_path.name

    try:
        return await _do_index(file_path, posix_path, filename, start)
    except Exception as e:
        print(f"[ERROR] {filename}: {e}")
        return {"status": "error", "file": filename, "error": str(e)}


async def _do_index(file_path: Path, posix_path: str, filename: str, start: float) -> Dict[str, Any]:
    # ── Fast skip: check mtime before any work ──
    existing = SQLiteDB.get_file_by_path(posix_path)
    if existing:
        try:
            current_mtime = file_path.stat().st_mtime
        except (OSError, PermissionError):
            return {"status": "skipped", "reason": "unreadable", "file": filename}
        
        if current_mtime <= existing["last_modified"]:
            return {"status": "skipped", "reason": "unchanged", "file": filename}
        
        last_indexed = _recently_indexed.get(posix_path, 0)
        if time.time() - last_indexed < _COOLDOWN_SECONDS:
            return {"status": "skipped", "reason": "cooldown", "file": filename}

    # ── Tier 1: Fast metadata ──
    meta = await tier1_metadata(file_path)

    # Skip actively-growing log files
    if meta.get("is_active_log"):
        return {"status": "skipped", "reason": "active_log", "file": filename}

    print(f"[T1] Metadata: {filename} ({meta['language']}, {meta['size_bytes']} bytes)")
    activity_logger.info("indexer", f"T1 metadata: {filename}",
                         {"lang": meta["language"], "size": meta["size_bytes"]})

    # Clean old data if re-indexing
    if existing:
        SQLiteDB.delete_file_by_path(posix_path)
        VectorDB.delete_chunks_by_file_id(existing["id"])

    # ── Parse full text (needed for T2 + T3) ──
    parsed = DocumentParser.parse_file(file_path)
    full_text = parsed["text"]

    # ── Check Ollama availability (skip T2/T3 if offline) ──
    ollama_online = False
    try:
        import httpx
        async with httpx.AsyncClient(timeout=2.0) as client:
            r = await client.get(f"{settings.OLLAMA_HOST}/api/tags")
            ollama_online = r.status_code == 200
    except Exception:
        pass

    # ── Tier 3: AI summary (selective, only if Ollama online) ──
    summary_data = {"summary": "", "tags": [], "keywords": []}
    if ollama_online and meta["is_valuable"] and full_text.strip():
        print(f"[T3] Summarizing: {filename}")
        activity_logger.info("indexer", f"T3 summarizing: {filename}")
        summary_data = await tier3_summary(full_text, filename)
    else:
        # Code files: generate short summary from filename + language
        if meta["extension"] in CODE_EXTS:
            summary_data["summary"] = f"{meta['language'].upper()} source code — {filename}"
        else:
            summary_data["summary"] = full_text[:200] + ("..." if len(full_text) > 200 else "")

    # ── Save file metadata ──
    file_id = SQLiteDB.insert_file(
        posix_path, filename, meta["extension"], meta["hash"],
        meta["size_bytes"], meta["last_modified"], summary_data["summary"]
    )

    # ── Knowledge Graph (Tree Structure) ──
    # Build hierarchy: root → project → file → concepts
    project_name = Path(posix_path).parent.name or "root"
    project_id = f"project:{project_name.lower().replace(' ', '_')}"
    
    # Ensure project node exists (child of root)
    SQLiteDB.add_node(project_id, "project", project_name, parent_id="root", weight=0.9)
    SQLiteDB.add_edge("root", project_id, "contains", weight=0.9)
    
    # File node (child of project)
    file_node_id = f"file:{posix_path}"
    SQLiteDB.add_node(file_node_id, "file", filename, parent_id=project_id, weight=0.8, properties={
        "path": posix_path, "extension": meta["extension"],
        "size_bytes": meta["size_bytes"], "language": meta["language"],
    })
    SQLiteDB.add_edge(project_id, file_node_id, "contains", weight=0.8)

    # Code structure nodes (child of file)
    for node in parsed["graph_nodes"]:
        parent = file_node_id
        if node["type"] in ("class", "function"):
            parent = file_node_id
        SQLiteDB.add_node(node["id"], node["type"], node["label"], 
                         parent_id=parent, properties=node.get("properties"))
        SQLiteDB.add_edge(parent, node["id"], "defines", weight=0.7)
    
    for edge in parsed["graph_edges"]:
        SQLiteDB.add_edge(edge["source"], edge["target"], edge["type"], weight=0.6)

    # Dependency edges (bidirectional strength)
    for dep in meta["dependencies"]:
        dep_id = f"library:{dep}"
        SQLiteDB.add_node(dep_id, "library", dep, weight=0.5)
        SQLiteDB.add_edge(file_node_id, dep_id, "imports", weight=0.7)

    # AI tags (weighted by relevance)
    shared_tag_ids = []
    for i, tag in enumerate(summary_data.get("tags", [])):
        t = tag.strip()
        if t:
            tag_id = f"tag:{t.lower().replace(' ', '_')}"
            weight = max(0.3, 1.0 - i * 0.15)  # first tag = strongest
            SQLiteDB.add_node(tag_id, "tag", t, weight=weight)
            SQLiteDB.add_edge(file_node_id, tag_id, "tagged", weight=weight)
            shared_tag_ids.append(tag_id)

    for i, kw in enumerate(summary_data.get("keywords", [])):
        k = kw.strip()
        if k:
            kw_id = f"keyword:{k.lower().replace(' ', '_')}"
            weight = max(0.2, 0.8 - i * 0.1)
            SQLiteDB.add_node(kw_id, "keyword", k, weight=weight)
            SQLiteDB.add_edge(file_node_id, kw_id, "has_keyword", weight=weight)

    # Concept extraction (async, non-blocking)
    if ollama_online and full_text.strip():
        try:
            from app.core.concept_extractor import extract_and_save_concepts
            await extract_and_save_concepts(file_id, file_node_id, full_text, filename)
        except Exception as e:
            print(f"[CONCEPT] Error: {e}")

    # Cross-file linking: files sharing tags get "related_to" edges
    if shared_tag_ids:
        from app.db.sqlite import get_db_connection
        conn = get_db_connection()
        placeholders = ",".join("?" for _ in shared_tag_ids)
        related_files = conn.execute(f"""
            SELECT DISTINCT target FROM edges 
            WHERE source IN ({placeholders}) AND type = 'tagged' AND target != ?
            LIMIT 10
        """, shared_tag_ids + [file_node_id]).fetchall()
        for row in related_files:
            related_id = row[0]
            if related_id.startswith("file:"):
                SQLiteDB.add_edge(file_node_id, related_id, "related_to", weight=0.4)

    # ── Tier 2: Embedding (only if Ollama online) ──
    chunk_count = 0
    if ollama_online and full_text.strip():
        print(f"[T2] Embedding: {filename}")
        chunk_count = await tier2_embedding(file_id, full_text)
        # Auto-link to semantically similar files
        await auto_link_similar(file_id, file_node_id)
    elif full_text.strip():
        # Still save chunks for keyword search (FTS), just skip vector embedding
        chunks = Chunker.chunk_text(full_text)
        for c in chunks:
            try:
                SQLiteDB.insert_chunk(file_id, c["index"], c["content"][:8000], c["hash"])
            except Exception:
                pass
        chunk_count = len(chunks)

    elapsed = round(time.time() - start, 2)
    tiers = "T1"
    if ollama_online and full_text.strip():
        tiers = "T1+T2"
    if meta["is_valuable"] and ollama_online:
        tiers = "T1+T2+T3"

    print(f"[DONE] {filename} — {tiers} — {chunk_count} chunks — {elapsed}s")
    activity_logger.info("indexer", f"Indexed: {filename}",
                         {"tiers": tiers, "chunks": chunk_count, "elapsed": elapsed})

    _recently_indexed[posix_path] = time.time()

    return {
        "status": "indexed",
        "file": filename,
        "tiers": tiers,
        "chunks": chunk_count,
        "elapsed": elapsed,
        "language": meta["language"],
        "is_valuable": meta["is_valuable"],
    }


def cleanup_stale_files() -> int:
    """Remove DB entries for files that no longer exist on disk. Returns count removed."""
    from app.db.connection import get_db_connection
    from app.db.vector import VectorDB
    conn = get_db_connection()
    rows = conn.execute("SELECT id, path FROM files").fetchall()
    removed = 0
    for row in rows:
        # Convert posix path back to Windows path for existence check
        try:
            disk_path = Path(row["path"].replace("/", "\\"))
            if not disk_path.exists():
                # Remove file + chunks + FTS + vectors + graph edges
                conn.execute("DELETE FROM chunks WHERE file_id = ?", (row["id"],))
                conn.execute("DELETE FROM chunks_fts WHERE chunk_id IN (SELECT id FROM chunks WHERE file_id = ?)", (row["id"],))
                conn.execute("DELETE FROM files WHERE id = ?", (row["id"],))
                node_id = f"file:{row['path']}"
                conn.execute("DELETE FROM edges WHERE source = ? OR target = ?", (node_id, node_id))
                conn.execute("DELETE FROM nodes WHERE id = ?", (node_id,))
                try:
                    VectorDB.delete_chunks_by_file_id(row["id"])
                except Exception:
                    pass
                removed += 1
        except Exception:
            pass
    if removed:
        conn.commit()
        print(f"[CLEANUP] Removed {removed} stale files from DB")
    return removed


class IndexingState:
    """Global state for indexing progress."""
    def __init__(self):
        self.running = False
        self.total = 0
        self.done = 0
        self.current_file = ""
        self.errors = 0
        self.started_at = 0.0

    def snapshot(self):
        return {
            "running": self.running,
            "total": self.total,
            "done": self.done,
            "current_file": self.current_file,
            "errors": self.errors,
            "elapsed": round(time.time() - self.started_at, 1) if self.started_at else 0,
        }

indexing_state = IndexingState()


async def index_all(paths: list[str] = None):
    """Index all files in monitored paths using 3-tier pipeline."""
    if indexing_state.running:
        return {"status": "already_running", **indexing_state.snapshot()}

    if paths is None:
        paths = SQLiteDB.get_monitored_paths()

    indexing_state.running = True
    indexing_state.done = 0
    indexing_state.errors = 0
    indexing_state.current_file = ""
    indexing_state.started_at = time.time()

    try:
        from app.core.watcher import should_ignore, EXCLUDE_DIRS, VIDEO_EXTS, DOCUMENT_EXTS, IMAGE_EXTS
        MAX_FILE_SIZE = 5 * 1024 * 1024
        MAX_DOC_SIZE = 50 * 1024 * 1024
        MAX_VIDEO_SIZE = 80 * 1024 * 1024 * 1024
        MAX_IMAGE_SIZE = 20 * 1024 * 1024

        # Collect all files
        all_files = []
        for path_str in paths:
            scan_path = Path(path_str)
            if not scan_path.exists():
                continue
            for root, dirs, files in os.walk(scan_path):
                dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
                for f in files:
                    fp = Path(root) / f
                    if not should_ignore(fp):
                        try:
                            ext = fp.suffix.lower()
                            if ext in VIDEO_EXTS:
                                max_size = MAX_VIDEO_SIZE
                            elif ext in DOCUMENT_EXTS:
                                max_size = MAX_DOC_SIZE
                            elif ext in IMAGE_EXTS:
                                max_size = MAX_IMAGE_SIZE
                            else:
                                max_size = MAX_FILE_SIZE
                            if fp.stat().st_size <= max_size:
                                all_files.append(fp)
                        except (OSError, PermissionError):
                            pass

        indexing_state.total = len(all_files)
        print(f"[INDEX-ALL] Found {len(all_files)} files across {len(paths)} paths")

        for i, fp in enumerate(all_files):
            indexing_state.current_file = fp.name
            indexing_state.done = i
            try:
                await index_file_3tier(fp)
            except Exception as e:
                indexing_state.errors += 1
                print(f"[INDEX-ALL] Error: {fp.name}: {e}")
            await asyncio.sleep(0)  # yield to event loop

        # Cleanup: remove DB entries for files no longer on disk
        stale_count = cleanup_stale_files()
        if stale_count:
            print(f"[CLEANUP] Removed {stale_count} stale DB entries")

        indexing_state.done = len(all_files)
    finally:
        indexing_state.running = False

    # Count total files in DB after indexing
    from app.db.connection import get_db_connection
    db_total = get_db_connection().execute("SELECT COUNT(*) FROM files").fetchone()[0]

    return {
        "status": "completed",
        "files_scanned": len(all_files),
        "files_in_db": db_total,
        "stale_removed": stale_count if 'stale_count' in dir() else 0,
        **indexing_state.snapshot()
    }


async def summarize_all():
    """Tier 4: AI Summarize All files. Manual trigger. Generates AI summary for all indexed files."""
    if indexing_state.running:
        return {"status": "already_running", **indexing_state.snapshot()}

    indexing_state.running = True
    indexing_state.done = 0
    indexing_state.errors = 0
    indexing_state.current_file = ""
    indexing_state.started_at = time.time()

    try:
        # Check Ollama availability
        ollama_online = False
        try:
            import httpx
            async with httpx.AsyncClient(timeout=2.0) as client:
                r = await client.get(f"{settings.OLLAMA_HOST}/api/tags")
                ollama_online = r.status_code == 200
        except Exception:
            pass

        if not ollama_online:
            raise Exception("Ollama is offline. Cannot perform AI summarization.")

        # Get all files from database
        from app.db.sqlite import get_db_connection
        conn = get_db_connection()
        files = conn.execute("SELECT id, path, filename FROM files").fetchall()
        conn.close()

        indexing_state.total = len(files)
        print(f"[SUMMARIZE-ALL] Starting AI summary for {len(files)} files...")

        for i, file in enumerate(files):
            if not indexing_state.running:
                break
            fp_path = Path(file["path"])
            indexing_state.current_file = file["filename"]
            indexing_state.done = i

            if not fp_path.exists():
                continue

            try:
                # Parse text
                parsed = DocumentParser.parse_file(fp_path)
                full_text = parsed["text"]
                if full_text.strip():
                    print(f"[T4] Summarizing: {file['filename']}")
                    activity_logger.info("indexer", f"T4 summarizing: {file['filename']}")
                    summary_data = await tier3_summary(full_text, file["filename"])
                    
                    # Update file summary in DB
                    conn = get_db_connection()
                    conn.execute("UPDATE files SET summary = ? WHERE id = ?", (summary_data["summary"], file["id"]))
                    conn.commit()
                    conn.close()
            except Exception as e:
                indexing_state.errors += 1
                print(f"[SUMMARIZE-ALL] Error summarizing {file['filename']}: {e}")
            await asyncio.sleep(0.1)  # yield to event loop & avoid CPU choke

        indexing_state.done = len(files)
    finally:
        indexing_state.running = False

    return {
        "status": "completed",
        **indexing_state.snapshot()
    }
