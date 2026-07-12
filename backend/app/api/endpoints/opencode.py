import asyncio
import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

router = APIRouter()

class OpenCodeRequest(BaseModel):
    prompt: str
    workdir: Optional[str] = None
    timeout: int = 300  # 5 min default
    auto: Optional[bool] = False

@router.post("/execute")
async def execute_opencode(req: OpenCodeRequest):
    """
    Runs: opencode run "<prompt>" --workdir <workdir>
    Non-interactive execution of opencode with a task description.
    """
    if not req.prompt.strip():
        raise HTTPException(status_code=400, detail="Prompt cannot be empty")

    import os
    import sys
    import shutil

    # Resolve opencode executable path
    opencode_exe = "opencode"
    path = shutil.which("opencode")
    if path:
        opencode_exe = path
    elif sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        if appdata:
            npm_path = os.path.join(appdata, "npm", "opencode.cmd")
            if os.path.exists(npm_path):
                opencode_exe = npm_path

    cmd_parts = [opencode_exe, "run", req.prompt]
    if req.auto:
        cmd_parts.append("--auto")
    if req.workdir:
        cmd_parts.extend(["--dir", req.workdir])
    else:
        from app.config import settings
        cmd_parts.extend(["--dir", str(settings.BASE_DIR)])

    try:
        if sys.platform == "win32":
            # On Windows, resolve .cmd/batch files via shell execution
            cmd_str = f'"{opencode_exe}" run "{req.prompt.replace(chr(34), chr(92)+chr(34))}"'
            if req.auto:
                cmd_str += ' --auto'
            if req.workdir:
                cmd_str += f' --dir "{req.workdir}"'
            else:
                from app.config import settings
                cmd_str += f' --dir "{settings.BASE_DIR}"'
                
            process = await asyncio.create_subprocess_shell(
                cmd_str,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        else:
            process = await asyncio.create_subprocess_exec(
                *cmd_parts,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            
        stdout, stderr = await asyncio.wait_for(
            process.communicate(),
            timeout=req.timeout,
        )

        stdout_text = stdout.decode("utf-8", errors="replace").strip()
        stderr_text = stderr.decode("utf-8", errors="replace").strip()

        # Check if command not recognized on Windows shell
        if sys.platform == "win32" and "not recognized as an internal or external command" in stderr_text:
            raise HTTPException(status_code=500, detail="opencode not found in PATH — install it first")

        return {
            "success": process.returncode == 0,
            "returncode": process.returncode,
            "output": stdout_text or stderr_text or "(no output)",
        }
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail=f"opencode timed out after {req.timeout}s")
    except FileNotFoundError:
        raise HTTPException(status_code=500, detail="opencode not found in PATH — install it first")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class ShellRequest(BaseModel):
    command: str
    workdir: Optional[str] = None
    timeout: int = 300  # 5 min default


@router.post("/shell")
async def execute_shell_command(req: ShellRequest):
    """
    Runs an arbitrary shell command (e.g. to open an app or read data).
    """
    if not req.command.strip():
        raise HTTPException(status_code=400, detail="Command cannot be empty")

    workdir = req.workdir
    if not workdir:
        import os
        from app.config import settings
        workdir = str(settings.BASE_DIR)

    try:
        # On Windows, we use shell=True implicitly via create_subprocess_shell
        process = await asyncio.create_subprocess_shell(
            req.command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=workdir
        )
        stdout, stderr = await asyncio.wait_for(
            process.communicate(),
            timeout=req.timeout,
        )

        stdout_text = stdout.decode("utf-8", errors="replace").strip()
        stderr_text = stderr.decode("utf-8", errors="replace").strip()

        return {
            "success": process.returncode == 0,
            "returncode": process.returncode,
            "output": stdout_text or stderr_text or f"(Command executed with exit code {process.returncode})",
        }
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail=f"Command timed out after {req.timeout}s")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
