from typing import List, Dict

class ConversationMemory:
    """
    In-memory buffer for short-term conversation context (Task M2).
    Keeps track of the last N Q&A turns in the current session.
    """
    _history: List[Dict[str, str]] = []
    MAX_TURNS = 10

    @classmethod
    def add_interaction(cls, question: str, answer: str):
        cls._history.append({"q": question, "a": answer})
        if len(cls._history) > cls.MAX_TURNS:
            cls._history.pop(0)

    @classmethod
    def get_context_string(cls) -> str:
        if not cls._history:
            return ""
        
        lines = []
        for idx, turn in enumerate(cls._history):
            lines.append(f"User: {turn['q']}")
            lines.append(f"AI: {turn['a']}")
        
        return "\n".join(lines)

    @classmethod
    def clear(cls):
        cls._history.clear()
