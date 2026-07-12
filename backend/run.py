import uvicorn
import sys
from app.core.logger import activity_logger

if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

if __name__ == "__main__":
    activity_logger.info("system", "2nd.brain Backend starting on port 8000")
    # Host on localhost to serve API
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=False)
