import os
import json
import time
import threading
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime

LOG_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data" / "logs"
os.makedirs(LOG_DIR, exist_ok=True)

class ActivityLogger:
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._logs = []
                cls._instance._max_logs = 5000
                cls._instance._file_path = LOG_DIR / "activity.jsonl"
                cls._instance._load_existing()
            return cls._instance
    
    def _load_existing(self):
        if self._file_path.exists():
            try:
                with open(self._file_path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line:
                            try:
                                entry = json.loads(line)
                                self._logs.append(entry)
                            except json.JSONDecodeError:
                                pass
                self._logs = self._logs[-self._max_logs:]
            except Exception:
                pass
    
    def _persist(self, entry: Dict[str, Any]):
        try:
            with open(self._file_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception:
            pass
    
    def log(self, level: str, category: str, message: str, details: Optional[Dict] = None):
        entry = {
            "id": len(self._logs) + 1,
            "timestamp": time.time(),
            "time_str": datetime.now().strftime("%H:%M:%S"),
            "date_str": datetime.now().strftime("%Y-%m-%d"),
            "level": level,
            "category": category,
            "message": message,
            "details": details or {}
        }
        
        with self._lock:
            self._logs.append(entry)
            if len(self._logs) > self._max_logs:
                self._logs = self._logs[-self._max_logs:]
        
        self._persist(entry)
        return entry
    
    def info(self, category: str, message: str, details: Optional[Dict] = None):
        return self.log("info", category, message, details)
    
    def warn(self, category: str, message: str, details: Optional[Dict] = None):
        return self.log("warn", category, message, details)
    
    def error(self, category: str, message: str, details: Optional[Dict] = None):
        return self.log("error", category, message, details)
    
    def debug(self, category: str, message: str, details: Optional[Dict] = None):
        return self.log("debug", category, message, details)
    
    def get_logs(self, limit: int = 200, level: Optional[str] = None, 
                 category: Optional[str] = None, since: Optional[float] = None) -> List[Dict]:
        with self._lock:
            logs = list(self._logs)
        
        if level:
            logs = [l for l in logs if l["level"] == level]
        if category:
            logs = [l for l in logs if l["category"] == category]
        if since:
            logs = [l for l in logs if l["timestamp"] >= since]
        
        return logs[-limit:]
    
    def clear(self):
        with self._lock:
            self._logs.clear()
        if self._file_path.exists():
            self._file_path.unlink()
    
    def get_stats(self) -> Dict[str, Any]:
        with self._lock:
            logs = list(self._logs)
        
        now = time.time()
        last_hour = [l for l in logs if now - l["timestamp"] < 3600]
        last_24h = [l for l in logs if now - l["timestamp"] < 86400]
        
        return {
            "total": len(logs),
            "last_hour": len(last_hour),
            "last_24h": len(last_24h),
            "errors_today": len([l for l in last_24h if l["level"] == "error"]),
            "warns_today": len([l for l in last_24h if l["level"] == "warn"]),
            "categories": list(set(l["category"] for l in logs))
        }

# Global singleton
activity_logger = ActivityLogger()
