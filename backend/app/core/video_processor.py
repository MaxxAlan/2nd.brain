import os
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Dict, Any, Optional

# Lazy import whisper — heavy library, only load when needed
_whisper_model = None

def _get_whisper_model():
    global _whisper_model
    if _whisper_model is None:
        import whisper
        _whisper_model = whisper.load_model("base")
    return _whisper_model

def _probe_video(video_path: Path) -> Dict[str, Any]:
    """Get video metadata via ffprobe."""
    cmd = [
        "ffprobe", "-v", "quiet",
        "-print_format", "json",
        "-show_format", "-show_streams",
        str(video_path)
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        import json
        data = json.loads(result.stdout)
        
        fmt = data.get("format", {})
        duration = float(fmt.get("duration", 0))
        
        # Find video stream for resolution
        width, height = 0, 0
        for stream in data.get("streams", []):
            if stream.get("codec_type") == "video":
                width = int(stream.get("width", 0))
                height = int(stream.get("height", 0))
                break
        
        return {
            "duration_seconds": round(duration, 2),
            "width": width,
            "height": height,
            "format_name": fmt.get("format_name", ""),
            "size_bytes": int(fmt.get("size", 0)),
        }
    except Exception:
        return {"duration_seconds": 0, "width": 0, "height": 0}

def _extract_audio(video_path: Path, output_path: Path) -> bool:
    """Extract audio track from video using ffmpeg."""
    cmd = [
        "ffmpeg", "-y", "-i", str(video_path),
        "-vn", "-acodec", "pcm_s16le",
        "-ar", "16000", "-ac", "1",
        str(output_path)
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        return result.returncode == 0 and output_path.exists()
    except Exception:
        return False

def process_video(file_path: Path) -> Dict[str, Any]:
    """
    Full video processing pipeline:
    1. Probe metadata (duration, resolution)
    2. Extract audio via ffmpeg
    3. Transcribe via Whisper
    4. Return text + metadata for indexing
    """
    metadata = _probe_video(file_path)
    
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    
    try:
        # Extract audio
        if not _extract_audio(file_path, tmp_path):
            return {
                "text": f"[Video: {file_path.name}] Duration: {metadata.get('duration_seconds', 0)}s",
                "metadata": metadata
            }
        
        # Transcribe
        model = _get_whisper_model()
        result = model.transcribe(str(tmp_path), fp16=False)
        transcript = result.get("text", "").strip()
        
        if not transcript:
            transcript = f"[Video: {file_path.name}] No speech detected. Duration: {metadata.get('duration_seconds', 0)}s"
        
        # Build rich text with metadata header
        header = f"[Video: {file_path.name}]\n"
        if metadata.get("duration_seconds"):
            header += f"Duration: {metadata['duration_seconds']}s\n"
        if metadata.get("width") and metadata.get("height"):
            header += f"Resolution: {metadata['width']}x{metadata['height']}\n"
        
        full_text = header + "\n## Transcript\n\n" + transcript
        
        return {
            "text": full_text,
            "metadata": metadata
        }
    finally:
        # Cleanup temp audio
        try:
            tmp_path.unlink()
        except Exception:
            pass
