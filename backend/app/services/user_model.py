import json
import time
import re
from typing import Dict, Any, List, Optional
from app.db.connection import get_db_connection
from app.db.repos.graph_repo import GraphRepo
from app.services.ollama_client import LLMService
from app.core.logger import activity_logger


class UserModel:
    """
    UserModel — Manages the user profile node and evolves interests
    directly within the Knowledge Graph (vector brain) of 2nd.brain.
    """

    USER_NODE_ID = "user:profile"

    @staticmethod
    def get_or_create_user_node() -> Dict[str, Any]:
        """Ensures the user profile node exists and returns its properties."""
        conn = get_db_connection()
        row = conn.execute(
            "SELECT properties FROM nodes WHERE id = ?", (UserModel.USER_NODE_ID,)
        ).fetchone()

        if not row:
            # Create default user profile node
            default_props = {
                "learning_style": "Chưa xác định. Vui lòng chat thêm để AI nhận diện phong cách.",
                "decision_patterns": "Chưa xác định. Vui lòng lưu các quyết định để AI nhận diện.",
                "last_updated": time.time()
            }
            GraphRepo.add_node(
                node_id=UserModel.USER_NODE_ID,
                node_type="user",
                label="User Profile",
                properties=default_props
            )
            return default_props

        return json.loads(row["properties"] or "{}")

    @staticmethod
    async def evolve_profile():
        """
        Analyzes recent chat history, clicks, and decisions to update user profile
        and associate topics/concepts in the neural/knowledge graph.
        """
        activity_logger.info("user_model", "Starting User Model Evolution cycle...")
        
        # 1. Ensure user node exists and get current profile
        current_profile = UserModel.get_or_create_user_node()
        conn = get_db_connection()

        # 2. Retrieve recent chat turns
        chat_rows = conn.execute("""
            SELECT id, key as question, value, timestamp 
            FROM memories 
            WHERE type = 'chat_turn' 
            ORDER BY timestamp DESC 
            LIMIT 50
        """).fetchall()

        if not chat_rows:
            activity_logger.info("user_model", "No chat history found. Evolution cycle skipped.")
            return

        chat_turns_data = []
        for r in chat_rows:
            try:
                val = json.loads(r["value"])
                chat_turns_data.append({
                    "id": r["id"],
                    "question": val.get("question", r["question"]),
                    "answer": val.get("answer", "")
                })
            except Exception:
                chat_turns_data.append({
                    "id": r["id"],
                    "question": r["question"],
                    "answer": r["value"]
                })

        # 3. Retrieve recently accessed files (most accessed first)
        file_rows = conn.execute("""
            SELECT filename, path, access_count, last_accessed 
            FROM files 
            WHERE access_count > 0 
            ORDER BY access_count DESC, last_accessed DESC 
            LIMIT 15
        """).fetchall()
        recent_files = [dict(f) for f in file_rows]

        # 4. Formulate LLM Prompt for qualitative profiling and topic modeling
        chat_history_str = ""
        for turn in reversed(chat_turns_data):
            # Truncate content to avoid overloading LLM context window
            q_trunc = turn["question"][:500]
            a_trunc = turn["answer"][:1000]
            chat_history_str += f"ID: {turn['id']}\nQ: {q_trunc}\nA: {a_trunc}\n---\n"

        files_str = "\n".join([
            f"- {f['filename']} (Path: {f['path']}, accessed {int(f['access_count'])} times)"
            for f in recent_files
        ])

        system_prompt = (
            "You are a cognitive analysis agent for a personal knowledge base.\n"
            "Your task is to analyze the user's chat history and document interactions to extract:\n"
            "1. User's Preferred Learning/Communication Style (concise/detailed, code-heavy, theoretical, etc.)\n"
            "2. User's Decision Patterns (e.g., YAGNI, clean architecture, performance-centric, etc.)\n"
            "3. Topics of Interest with a weight from 0.0 to 1.0 (indicating level of focus/importance)\n"
            "4. Match each chat turn ID with the specific topics/concepts discussed in that turn.\n\n"
            "You MUST respond ONLY with a valid JSON block of the format described below. "
            "Do not include any pre-text, post-text, or markdown fences outside the JSON. All JSON fields are mandatory.\n\n"
            "=== JSON SCHEMA ===\n"
            "{\n"
            '  "learning_style": "Mô tả phong cách học tập/làm việc bằng tiếng Việt...",\n'
            '  "decision_patterns": "Mô tả tiêu chí/khuôn mẫu ra quyết định bằng tiếng Việt...",\n'
            '  "topics_of_interest": {\n'
            '    "Topic Name 1": 0.85,\n'
            '    "Topic Name 2": 0.60\n'
            '  },\n'
            '  "chat_associations": [\n'
            '    {\n'
            '      "chat_turn_id": 12,\n'
            '      "concepts": ["Topic Name 1", "Topic Name 3"]\n'
            '    }\n'
            '  ]\n'
            "}"
        )

        user_prompt = (
            f"=== CURRENT PROFILE ===\n"
            f"Learning Style: {current_profile.get('learning_style', '')}\n"
            f"Decision Patterns: {current_profile.get('decision_patterns', '')}\n\n"
            f"=== RECENT INTERACTION LOGS ===\n{chat_history_str}\n"
            f"=== RECENT ACCESSED FILES ===\n{files_str}\n\n"
            f"Please update the profile based on the interaction logs. Return only the JSON block."
        )

        try:
            raw_response = await LLMService.generate_response(
                prompt=user_prompt,
                system_prompt=system_prompt,
                use_cloud=True
            )

            # Clean and parse JSON
            cleaned = raw_response.strip()
            first_brace = cleaned.find("{")
            last_brace = cleaned.rfind("}")
            if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
                cleaned = cleaned[first_brace:last_brace+1]

            try:
                data = json.loads(cleaned)
            except Exception as je:
                raise Exception(f"Failed to parse JSON. Raw response was: {raw_response[:1000]} | Error: {str(je)}")
            
            learning_style = data.get("learning_style", current_profile.get("learning_style", ""))
            decision_patterns = data.get("decision_patterns", current_profile.get("decision_patterns", ""))
            topics_of_interest = data.get("topics_of_interest", {})
            chat_associations = data.get("chat_associations", [])

            # 5. Save updated properties to User Profile Node
            GraphRepo.add_node(
                node_id=UserModel.USER_NODE_ID,
                node_type="user",
                label="User Profile",
                properties={
                    "learning_style": learning_style,
                    "decision_patterns": decision_patterns,
                    "last_updated": time.time()
                }
            )

            # 6. Save concepts and link to User Profile
            # Get existing edge connections to user:profile to see if we need to prune or update
            existing_edges = conn.execute("""
                SELECT target, weight FROM edges 
                WHERE source = ? AND type = 'interested_in'
            """, (UserModel.USER_NODE_ID,)).fetchall()
            existing_topics = {r["target"]: r["weight"] for r in existing_edges}

            for topic_name, weight in topics_of_interest.items():
                if not topic_name.strip():
                    continue
                concept_slug = topic_name.lower().strip().replace(" ", "_")
                concept_node_id = f"concept:{concept_slug}"

                # Ensure concept node exists
                GraphRepo.add_node(
                    node_id=concept_node_id,
                    node_type="concept",
                    label=topic_name
                )

                # Set edge weight directly (UPSERT)
                conn.execute("""
                    INSERT INTO edges (source, target, type, weight, activation, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(source, target, type) DO UPDATE SET weight = excluded.weight, created_at = excluded.created_at
                """, (UserModel.USER_NODE_ID, concept_node_id, "interested_in", float(weight), float(weight), time.time()))

            # Decay or remove topics that are no longer in topics_of_interest (concept decay)
            # For simplicity, if an old topic is not in the new list, we scale its weight down by 20%
            new_concept_ids = {f"concept:{name.lower().strip().replace(' ', '_')}" for name in topics_of_interest}
            for old_target, old_weight in existing_topics.items():
                if old_target not in new_concept_ids:
                    decayed_weight = max(0.05, float(old_weight) * 0.8)
                    if decayed_weight <= 0.05:
                        conn.execute("""
                            DELETE FROM edges 
                            WHERE source = ? AND target = ? AND type = 'interested_in'
                        """, (UserModel.USER_NODE_ID, old_target))
                    else:
                        conn.execute("""
                            UPDATE edges SET weight = ? 
                            WHERE source = ? AND target = ? AND type = 'interested_in'
                        """, (decayed_weight, UserModel.USER_NODE_ID, old_target))

            # 7. Map chat_turn nodes and link to user profile and discuss concepts
            for assoc in chat_associations:
                turn_id = assoc.get("chat_turn_id")
                concepts = assoc.get("concepts", [])
                if not turn_id:
                    continue

                # Find the chat turn in DB
                chat_turn = conn.execute(
                    "SELECT key, value FROM memories WHERE id = ?", (turn_id,)
                ).fetchone()

                if not chat_turn:
                    continue

                chat_node_id = f"chat_turn:{turn_id}"
                
                # Add chat turn node to graph
                try:
                    ans_data = json.loads(chat_turn["value"])
                    answer_text = ans_data.get("answer", "")
                except Exception:
                    answer_text = chat_turn["value"]

                GraphRepo.add_node(
                    node_id=chat_node_id,
                    node_type="chat_turn",
                    label=chat_turn["key"][:100],
                    properties={"answer": answer_text[:500]}
                )

                # Link chat turn to User Profile
                conn.execute("""
                    INSERT INTO edges (source, target, type, weight, activation, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(source, target, type) DO UPDATE SET weight = excluded.weight
                """, (chat_node_id, UserModel.USER_NODE_ID, "asked_by", 0.5, 0.5, time.time()))

                # Link chat turn to discussed concepts
                for concept_name in concepts:
                    c_slug = concept_name.lower().strip().replace(" ", "_")
                    c_node_id = f"concept:{c_slug}"

                    # Ensure concept exists
                    GraphRepo.add_node(node_id=c_node_id, node_type="concept", label=concept_name)

                    # Create edge: chat_turn discusses concept
                    conn.execute("""
                        INSERT INTO edges (source, target, type, weight, activation, created_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        ON CONFLICT(source, target, type) DO UPDATE SET weight = excluded.weight
                    """, (chat_node_id, c_node_id, "discusses", 0.8, 0.8, time.time()))

            conn.commit()
            activity_logger.info(
                "user_model", 
                f"User Model Evolution complete. Profile evolved with {len(topics_of_interest)} topic nodes."
            )

        except Exception as e:
            activity_logger.error("user_model", f"User Model Evolution failed: {str(e)}")
            if 'conn' in locals():
                conn.rollback()
