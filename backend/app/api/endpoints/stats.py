from fastapi import APIRouter, Query, BackgroundTasks
import httpx
import json
import asyncio
from typing import Dict, Any
from app.db.sqlite import SQLiteDB, get_db_connection
from app.services.ollama_client import LLMService
from app.config import settings

router = APIRouter()

# Global dict to track model pull progress
pull_progress: Dict[str, Dict[str, Any]] = {}

async def pull_model_task(model_name: str):
    pull_progress[model_name] = {"status": "starting", "percentage": 0}
    url = f"{settings.OLLAMA_HOST}/api/pull"
    try:
        async with httpx.AsyncClient(timeout=600.0) as client:
            async with client.stream("POST", url, json={"name": model_name}) as response:
                if response.status_code == 200:
                    async for chunk in response.aiter_lines():
                        if not chunk:
                            continue
                        try:
                            data = json.loads(chunk)
                            status = data.get("status", "")
                            completed = data.get("completed", 0)
                            total = data.get("total", 0)
                            if total > 0:
                                percentage = int((completed / total) * 100)
                                pull_progress[model_name] = {
                                    "status": status,
                                    "completed": completed,
                                    "total": total,
                                    "percentage": percentage
                                }
                            else:
                                pull_progress[model_name] = {
                                    "status": status,
                                    "percentage": 0
                                }
                        except Exception:
                            pass
                    pull_progress[model_name] = {"status": "completed", "percentage": 100}
                else:
                    pull_progress[model_name] = {"status": "error", "error": f"Status {response.status_code}", "percentage": 0}
    except Exception as e:
        pull_progress[model_name] = {"status": "error", "error": str(e), "percentage": 0}

@router.get("/graph")
def get_knowledge_graph(
    node_type: str = Query(None, description="Filter by node type"),
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0)
):
    return SQLiteDB.get_graph(node_type=node_type, limit=limit, offset=offset)

@router.get("/timeline")
def get_timeline():
    conn = get_db_connection()
    # Sort files chronologically by modification time or indexing time
    rows = conn.execute("""
        SELECT id, path, filename, extension, size_bytes, last_modified, indexed_at 
        FROM files 
        ORDER BY last_modified DESC
        LIMIT 100
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]

@router.get("/ollama")
async def get_ollama_status():
    status = await LLMService.verify_ollama_status()
    status["pull_progress"] = pull_progress
    return status

@router.post("/ollama/pull")
async def start_pull_model(payload: Dict[str, str], background_tasks: BackgroundTasks):
    model_name = payload.get("model_name")
    if not model_name:
        return {"status": "error", "message": "model_name is required"}
    
    if model_name in pull_progress and pull_progress[model_name]["status"] in ("starting", "downloading"):
        return {"status": "already_running", "progress": pull_progress[model_name]}
    
    background_tasks.add_task(pull_model_task, model_name)
    return {"status": "started", "model": model_name}

@router.get("/dashboard")
async def get_dashboard_stats():
    conn = get_db_connection()
    
    # Counts
    files_count = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]
    chunks_count = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    
    # Unique extensions count
    ext_rows = conn.execute("SELECT extension, COUNT(*) as count FROM files GROUP BY extension").fetchall()
    extensions = {r["extension"]: r["count"] for r in ext_rows}
    
    # Count project nodes
    projects_count = conn.execute("SELECT COUNT(*) FROM nodes WHERE type = 'project'").fetchone()[0]
    
    conn.close()
    
    ollama = await LLMService.verify_ollama_status()
    ollama["pull_progress"] = pull_progress
    
    return {
        "files_count": files_count,
        "chunks_count": chunks_count,
        "projects_count": projects_count,
        "extensions": extensions,
        "ollama": ollama
    }


@router.get("/system-resources")
def get_system_resources():
    import psutil
    import subprocess
    import os

    # 1. CPU
    cpu_percent = psutil.cpu_percent(interval=None)
    cpu_count_logical = psutil.cpu_count(logical=True)
    cpu_count_physical = psutil.cpu_count(logical=False)
    
    # 2. RAM
    virtual_mem = psutil.virtual_memory()
    ram_total = virtual_mem.total
    ram_used = virtual_mem.used
    ram_free = virtual_mem.available
    ram_percent = virtual_mem.percent
    
    # 3. Disk (SSD)
    workspace_drive = os.path.splitdrive(os.getcwd())[0] or "C:"
    try:
        disk = psutil.disk_usage(workspace_drive)
        disk_total = disk.total
        disk_used = disk.used
        disk_free = disk.free
        disk_percent = disk.percent
    except Exception:
        disk = psutil.disk_usage("C:")
        disk_total = disk.total
        disk_used = disk.used
        disk_free = disk.free
        disk_percent = disk.percent
        workspace_drive = "C:"

    # 4. GPU (nvidia-smi)
    gpu_info = {"available": False}
    try:
        gpu_cmd = ["nvidia-smi", "--query-gpu=name,utilization.gpu,utilization.memory,memory.total,memory.used,memory.free,temperature.gpu", "--format=csv,noheader,nounits"]
        res = subprocess.run(gpu_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        out = res.stdout.strip()
        if out:
            parts = [p.strip() for p in out.split(",")]
            if len(parts) >= 7:
                gpu_info = {
                    "available": True,
                    "name": parts[0],
                    "gpu_util": float(parts[1]),
                    "mem_util": float(parts[2]),
                    "vram_total": float(parts[3]),
                    "vram_used": float(parts[4]),
                    "vram_free": float(parts[5]),
                    "temp": float(parts[6])
                }
    except Exception:
        pass

    # 5. Recommendation engine
    recommendations = []
    
    if cpu_percent > 80:
        recommendations.append("CPU đang quá tải (>80%). Ollama hoặc quá trình indexing có thể đang chạy nặng. Hãy cân nhắc tạm dừng indexing.")
    
    if ram_percent > 85:
        recommendations.append("RAM hệ thống sắp cạn (>85%). Hãy đóng bớt các ứng dụng không cần thiết để tránh tình trạng tràn bộ nhớ swap.")
        
    if disk_percent > 90:
        recommendations.append(f"Ổ đĩa {workspace_drive} gần đầy (>90%). Hãy dọn dẹp các files rác để tránh lỗi ghi dữ liệu của LanceDB.")
        
    if gpu_info["available"]:
        vram_used_pct = (gpu_info["vram_used"] / gpu_info["vram_total"]) * 100
        if vram_used_pct > 90:
            recommendations.append(
                f"VRAM GPU sắp hết ({vram_used_pct:.1f}%). Ollama có thể đang offload một phần model sang CPU làm chậm tốc độ phản hồi. "
                "Cân nhắc chạy model nhỏ hơn (như qwen2.5:1.5b) hoặc khởi động lại Ollama để giải phóng VRAM."
            )
        if gpu_info["temp"] > 80:
            recommendations.append(f"Nhiệt độ GPU cao ({gpu_info['temp']}°C). Cân nhắc giảm luồng tính toán hoặc tăng tốc quạt tản nhiệt.")
            
    if not recommendations:
        recommendations.append("Mọi thông số phần cứng đều ở trạng thái lý tưởng. Hệ thống hoạt động mượt mà.")

    return {
        "cpu": {
            "percent": cpu_percent,
            "logical": cpu_count_logical,
            "physical": cpu_count_physical
        },
        "ram": {
            "total": ram_total,
            "used": ram_used,
            "free": ram_free,
            "percent": ram_percent
        },
        "disk": {
            "drive": workspace_drive,
            "total": disk_total,
            "used": disk_used,
            "free": disk_free,
            "percent": disk_percent
        },
        "gpu": gpu_info,
        "recommendations": recommendations
    }


@router.post("/database/vacuum")
def db_vacuum():
    from fastapi import HTTPException
    try:
        conn = get_db_connection()
        conn.execute("VACUUM")
        conn.commit()
        conn.close()
        return {"status": "success", "message": "SQLite Database vacuumed successfully."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/database/size")
def db_size():
    import os
    from app.config import settings as app_settings
    
    sqlite_path = app_settings.SQLITE_PATH
    lancedb_dir = app_settings.LANCE_DB_PATH
    
    sqlite_size = 0
    if os.path.exists(sqlite_path):
        sqlite_size = os.path.getsize(sqlite_path)
        
    lancedb_size = 0
    if os.path.exists(lancedb_dir):
        for root, dirs, files in os.walk(lancedb_dir):
            for f in files:
                fp = os.path.join(root, f)
                try:
                    if os.path.exists(fp):
                        lancedb_size += os.path.getsize(fp)
                except Exception:
                    pass
                    
    return {
        "sqlite_bytes": sqlite_size,
        "lancedb_bytes": lancedb_size,
        "total_bytes": sqlite_size + lancedb_size
    }


