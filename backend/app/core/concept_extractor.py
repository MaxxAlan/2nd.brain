import json
import re
from typing import List, Dict, Any
from app.services.ollama_client import LLMService
from app.db.sqlite import SQLiteDB, get_db_connection
from app.core.logger import activity_logger


async def extract_concepts(text: str, filename: str) -> List[str]:
    """
    Extract 3-5 high-level concepts from file content.
    Concepts are ideas/patterns/architectures, not tags or keywords.
    Returns list of concept labels.
    """
    if not text.strip() or len(text) < 50:
        return []

    preview = text[:3000]

    prompt = (
        f"Analyze '{filename}' and extract 3-5 core CONCEPTS (ideas, patterns, architectures, "
        "techniques). NOT tags, NOT file types, NOT library names.\n"
        "Examples of good concepts: 'microservices', 'event-driven architecture', "
        "'dependency injection', 'rate limiting', 'circuit breaker', 'memoization'\n"
        "Examples of bad concepts: 'Python', 'README', 'config', 'API'\n\n"
        "Return ONLY a JSON array of strings. No explanation.\n"
        '["concept1", "concept2", "concept3"]\n\n'
        f"=== DOCUMENT PREVIEW ===\n{preview}"
    )

    system_prompt = (
        "You are a software architecture analyst. Extract conceptual ideas, not surface labels. "
        "Return ONLY a valid JSON array."
    )

    try:
        raw = await LLMService.generate_response(
            prompt=prompt,
            system_prompt=system_prompt,
            use_cloud=False,
        )

        cleaned = raw.strip()
        match = re.search(r"\[.*\]", cleaned, re.DOTALL)
        if match:
            concepts = json.loads(match.group(0))
            return [str(c).strip() for c in concepts if c][:5]
        return []
    except Exception as e:
        print(f"[CONCEPT] Extract error: {e}")
        return []


def _concept_id(label: str) -> str:
    return f"concept:{label.lower().replace(' ', '_').replace('/', '_')}"


def save_concepts(file_node_id: str, concepts: List[str]):
    """
    Save concept nodes to graph, link concepts→file, cross-link co-occurring concepts.
    """
    if not concepts:
        return

    concept_ids = []
    for label in concepts:
        cid = _concept_id(label)
        SQLiteDB.add_node(cid, "concept", label, weight=0.6)
        SQLiteDB.add_edge(file_node_id, cid, "discusses", weight=0.5)
        concept_ids.append(cid)

    # Cross-link concepts that appear in the same file
    for i in range(len(concept_ids)):
        for j in range(i + 1, len(concept_ids)):
            SQLiteDB.add_edge(concept_ids[i], concept_ids[j], "co_occurs", weight=0.3)


async def extract_and_save_concepts(file_id: int, file_node_id: str, text: str, filename: str):
    """Full pipeline: extract → save → cross-link."""
    concepts = await extract_concepts(text, filename)
    if concepts:
        save_concepts(file_node_id, concepts)
        activity_logger.info("concepts", f"Extracted {len(concepts)} concepts from {filename}",
                             {"concepts": concepts})
    return concepts


async def batch_extract_concepts():
    """
    Run concept extraction on all indexed files that don't have concept nodes yet.
    Returns stats.
    """
    conn = get_db_connection()

    # Find files without concept links
    files_with_concepts = conn.execute("""
        SELECT DISTINCT e.source FROM edges e
        WHERE e.type = 'discusses' AND e.source LIKE 'file:%'
    """).fetchall()
    done_nodes = {r[0] for r in files_with_concepts}

    all_files = conn.execute("SELECT id, path, filename FROM files").fetchall()
    pending = [f for f in all_files if f"file:{f['path']}" not in done_nodes]

    if not pending:
        return {"total": 0, "processed": 0, "concepts_found": 0}

    total_concepts = 0
    processed = 0

    for f in pending:
        try:
            file_node = f"file:{f['path']}"
            from pathlib import Path
            fp = Path(f["path"])
            if not fp.exists():
                continue

            from app.core.parser import DocumentParser
            parsed = DocumentParser.parse_file(fp)
            text = parsed["text"]
            if not text.strip():
                continue

            concepts = await extract_and_save_concepts(f["id"], file_node, text, f["filename"])
            total_concepts += len(concepts)
            processed += 1
        except Exception as e:
            print(f"[CONCEPT] Batch error on {f['filename']}: {e}")

        import asyncio
        await asyncio.sleep(0.1)

    return {"total": len(pending), "processed": processed, "concepts_found": total_concepts}
