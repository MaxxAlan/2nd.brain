import json
import time
import re
from pathlib import Path
from typing import List, Dict, Any
from app.services.ollama_client import LLMService
from app.db.connection import get_db_connection
from app.core.logger import activity_logger
from app.config import settings

KB_DIR = settings.BASE_DIR / "data" / "subjectXknowledgeBase"


def _gather_all_indexed_files() -> List[Dict[str, Any]]:
    """Collect all indexed files with summaries, tags, keywords, and concepts."""
    conn = get_db_connection()
    
    files = conn.execute("""
        SELECT f.id, f.path, f.filename, f.extension, f.summary, f.size_bytes
        FROM files f
        ORDER BY f.filename
    """).fetchall()
    
    result = []
    for f in files:
        tags = [r[0] for r in conn.execute("""
            SELECT n.label FROM edges e JOIN nodes n ON e.target = n.id
            WHERE e.source = ? AND e.type = 'tagged'
            ORDER BY e.weight DESC
        """, (f"file:{f['path']}",)).fetchall()]
        
        keywords = [r[0] for r in conn.execute("""
            SELECT n.label FROM edges e JOIN nodes n ON e.target = n.id
            WHERE e.source = ? AND e.type = 'has_keyword'
            ORDER BY e.weight DESC
        """, (f"file:{f['path']}",)).fetchall()]
        
        concepts = [r[0] for r in conn.execute("""
            SELECT n.label FROM edges e JOIN nodes n ON e.target = n.id
            WHERE e.source = ? AND e.type = 'discusses'
            ORDER BY e.weight DESC
        """, (f"file:{f['path']}",)).fetchall()]
        
        result.append({
            "id": f["id"],
            "path": f["path"],
            "filename": f["filename"],
            "extension": f["extension"],
            "size_bytes": f["size_bytes"],
            "summary": f["summary"] or "",
            "tags": tags,
            "keywords": keywords,
            "concepts": concepts,
        })
    
    return result


def _build_file_catalog(files: List[Dict[str, Any]], max_chars: int = 40000) -> str:
    """Build a compact catalog string for LLM consumption."""
    lines = []
    total = 0
    for f in files:
        entry = (
            f"[{f['id']}] {f['filename']} ({f['extension']})\n"
            f"  Summary: {f['summary'][:200]}\n"
            f"  Tags: {', '.join(f['tags'][:5])}\n"
            f"  Keywords: {', '.join(f['keywords'][:5])}\n"
            f"  Concepts: {', '.join(f['concepts'][:5])}\n"
        )
        if total + len(entry) > max_chars:
            lines.append(f"... and {len(files) - len(lines)} more files (truncated)")
            break
        lines.append(entry)
        total += len(entry)
    
    return "\n".join(lines)


async def tier5_generate_topics(use_cloud: bool = False) -> Dict[str, Any]:
    """
    Tier 5: AI reads all indexed files and generates topic clusters.
    Saves result to data/subjectXknowledgeBase/ as JSON.
    Updates indexing_state for frontend progress tracking.
    """
    from app.core.indexer import indexing_state
    
    start = time.time()
    
    # Step 1: Gather files
    indexing_state.current_file = "Đang thu thập file đã index..."
    indexing_state.done = 0
    files = _gather_all_indexed_files()
    indexing_state.total = len(files)
    
    if not files:
        indexing_state.current_file = "Không tìm thấy file nào"
        return {"status": "empty", "message": "No indexed files found", "elapsed": 0}
    
    # Step 2: Build catalog
    indexing_state.current_file = f"Đang xây catalog ({len(files)} files)..."
    indexing_state.done = 1
    catalog = _build_file_catalog(files)
    
    # Step 3: LLM call (slow part)
    indexing_state.current_file = f"AI đang phân tích {len(files)} files..."
    indexing_state.done = 2
    
    prompt = (
        f"You have {len(files)} indexed files in a personal knowledge base.\n"
        "Your task: group them into TOPICS (subject clusters).\n\n"
        "RULES:\n"
        "- Create 5-15 topics based on natural groupings (language, domain, purpose)\n"
        "- Each topic gets: name, description (1 sentence), list of file IDs\n"
        "- A file can belong to multiple topics\n"
        "- Topics should be specific enough to be useful, general enough to group related files\n"
        "- Include a 'root' topic that is the top-level parent\n\n"
        "Respond ONLY in this JSON format:\n"
        "{\n"
        '  "topics": [\n'
        '    {"name": "Topic Name", "description": "Brief description", "file_ids": [1, 2, 3], "parent": null},\n'
        '    {"name": "Sub Topic", "description": "Brief description", "file_ids": [4, 5], "parent": "Topic Name"}\n'
        "  ]\n"
        "}\n\n"
        f"=== FILE CATALOG ===\n{catalog}"
    )
    
    system_prompt = (
        "You are a knowledge organization expert. "
        "Analyze the file catalog and create meaningful topic clusters. "
        "Return ONLY valid JSON."
    )
    
    try:
        raw = await LLMService.generate_response(
            prompt=prompt,
            system_prompt=system_prompt,
            use_cloud=use_cloud,
        )
        
        # Parse JSON response
        indexing_state.current_file = "Đang parse kết quả AI..."
        indexing_state.done = 3
        
        cleaned = raw.strip()
        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
        if match:
            cleaned = match.group(1)
        else:
            match_direct = re.search(r"(\{.*\})", cleaned, re.DOTALL)
            if match_direct:
                cleaned = match_direct.group(0)
        
        data = json.loads(cleaned)
        topics = data.get("topics", [])
        
        if not topics:
            indexing_state.current_file = "AI trả về rỗng"
            return {"status": "error", "message": "LLM returned empty topics", "elapsed": round(time.time() - start, 2)}
        
        # Step 4: Build output
        indexing_state.current_file = f"Đang xây {len(topics)} chủ đề..."
        indexing_state.done = 4
        
        output = {
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "file_count": len(files),
            "topic_count": len(topics),
            "topics": [],
        }
        
        name_to_id = {}
        for t in topics:
            tid = f"topic:{t['name'].lower().replace(' ', '_').replace('/', '_')}"
            name_to_id[t["name"]] = tid
        
        for t in topics:
            tid = name_to_id.get(t["name"], f"topic:{t['name'].lower().replace(' ', '_')}")
            parent_name = t.get("parent")
            parent_id = name_to_id.get(parent_name) if parent_name else None
            
            file_paths = []
            for fid in t.get("file_ids", []):
                match_file = next((f for f in files if f["id"] == fid), None)
                if match_file:
                    file_paths.append({
                        "id": fid,
                        "filename": match_file["filename"],
                        "path": match_file["path"],
                        "extension": match_file["extension"],
                    })
            
            output["topics"].append({
                "id": tid,
                "name": t["name"],
                "description": t.get("description", ""),
                "parent_id": parent_id,
                "file_ids": t.get("file_ids", []),
                "files": file_paths,
            })
        
        # Step 5: Save output
        indexing_state.current_file = "Đang lưu file output..."
        indexing_state.done = 5
        
        KB_DIR.mkdir(parents=True, exist_ok=True)
        output_path = KB_DIR / "topics.json"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(output, f, indent=2, ensure_ascii=False)
        
        md_lines = [f"# Knowledge Base Topics\n", f"Generated: {output['generated_at']}", f"Files: {output['file_count']}, Topics: {output['topic_count']}\n"]
        for t in output["topics"]:
            md_lines.append(f"## {t['name']}\n")
            md_lines.append(f"{t['description']}\n")
            if t["files"]:
                md_lines.append("Files:")
                for fp in t["files"]:
                    md_lines.append(f"  - `{fp['filename']}` ({fp['extension']})")
            md_lines.append("")
        
        md_path = KB_DIR / "topics.md"
        with open(md_path, "w", encoding="utf-8") as f:
            f.write("\n".join(md_lines))
        
        # Step 6: Save to DB (topics table + knowledge graph + file_topics)
        indexing_state.current_file = "Đang lưu vào database..."
        indexing_state.done = 6
        
        conn = get_db_connection()
        now = time.time()
        
        for t in output["topics"]:
            # Upsert topic
            conn.execute("""
                INSERT OR REPLACE INTO topics (id, name, description, parent_id, color, icon, sort_order, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (t["id"], t["name"], t["description"], t["parent_id"], "#6366f1", "📁", 0, now, now))
            
            # Knowledge graph node
            from app.db.repos.graph_repo import GraphRepo
            GraphRepo.add_node(t["id"], "topic", t["name"],
                               properties={"color": "#6366f1", "icon": "📁"},
                               parent_id=t["parent_id"])
            
            # Edge to parent topic
            if t["parent_id"]:
                GraphRepo.add_edge(t["parent_id"], t["id"], "contains", 1.0)
            
            # Assign files
            for fid in t.get("file_ids", []):
                file_row = conn.execute("SELECT id, path FROM files WHERE id = ?", (fid,)).fetchone()
                if file_row:
                    conn.execute(
                        "INSERT OR IGNORE INTO file_topics (file_id, topic_id, assigned_at) VALUES (?, ?, ?)",
                        (fid, t["id"], now)
                    )
                    file_node_id = f"file:{file_row['path']}"
                    GraphRepo.add_edge(file_node_id, t["id"], "belongs_to", 0.9)
        
        conn.commit()
        print(f"[T5] Saved {len(output['topics'])} topics to DB")
        
        elapsed = round(time.time() - start, 2)
        
        # Final progress
        indexing_state.current_file = f"Xong! {len(topics)} chủ đề, {len(files)} files ({elapsed}s)"
        indexing_state.done = len(files)
        
        print(f"[T5] Generated {len(topics)} topics from {len(files)} files → {output_path} ({elapsed}s)")
        activity_logger.info("tier5", f"Generated {len(topics)} topics from {len(files)} files",
                             {"topics": [t["name"] for t in output["topics"]], "elapsed": elapsed})
        
        return {
            "status": "completed",
            "topic_count": len(topics),
            "file_count": len(files),
            "output_path": str(output_path),
            "elapsed": elapsed,
            "topics": [{"name": t["name"], "description": t["description"], "file_count": len(t["files"])} for t in output["topics"]],
        }
    
    except json.JSONDecodeError as e:
        indexing_state.current_file = f"Lỗi JSON: {e}"
        print(f"[T5] JSON parse error: {e}")
        return {"status": "error", "message": f"LLM returned invalid JSON: {e}", "elapsed": round(time.time() - start, 2)}
    except Exception as e:
        indexing_state.current_file = f"Lỗi: {e}"
        print(f"[T5] Error: {e}")
        return {"status": "error", "message": str(e), "elapsed": round(time.time() - start, 2)}
