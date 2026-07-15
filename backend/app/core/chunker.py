import hashlib
import re
from typing import List, Dict, Any

class Chunker:
    @staticmethod
    def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 100) -> List[Dict[str, Any]]:
        if not text or not text.strip():
            return []
        
        text = text.replace('\r\n', '\n').replace('\r', '\n')
        paragraphs = re.split(r'\n\s*\n', text)
        
        chunks = []
        current_chunk = ""
        current_headings = []
        chunk_idx = 0
        
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            
            heading_match = re.match(r'^(#{1,6})\s+(.+)', para)
            if heading_match:
                level = len(heading_match.group(1))
                heading_text = heading_match.group(2)
                current_headings = [h for h in current_headings if h['level'] < level]
                current_headings.append({'level': level, 'text': heading_text})
            
            # Hard cap: single paragraph > chunk_size → split by sentences
            if len(para) > chunk_size:
                if current_chunk:
                    chunks.append(Chunker._make_chunk(current_chunk, current_headings, chunk_idx))
                    chunk_idx += 1
                    current_chunk = ""
                # Split long paragraph into sentence-sized pieces
                sentences = re.split(r'(?<=[.!?])\s+', para)
                for sent in sentences:
                    if len(sent) > chunk_size:
                        # Last resort: hard split by chars
                        for i in range(0, len(sent), chunk_size):
                            chunks.append(Chunker._make_chunk(sent[i:i+chunk_size], current_headings, chunk_idx))
                            chunk_idx += 1
                    elif len(current_chunk) + len(sent) + 1 > chunk_size and current_chunk:
                        chunks.append(Chunker._make_chunk(current_chunk, current_headings, chunk_idx))
                        chunk_idx += 1
                        current_chunk = sent
                    else:
                        current_chunk = (current_chunk + " " + sent).strip() if current_chunk else sent
                continue
            
            test_chunk = (current_chunk + "\n\n" + para).strip() if current_chunk else para
            if len(test_chunk) > chunk_size and current_chunk:
                chunks.append(Chunker._make_chunk(current_chunk, current_headings, chunk_idx))
                chunk_idx += 1
                if overlap > 0 and len(current_chunk) > overlap:
                    current_chunk = current_chunk[-overlap:]
                else:
                    current_chunk = ""
            
            current_chunk = (current_chunk + "\n\n" + para).strip() if current_chunk else para
        
        if current_chunk:
            chunks.append(Chunker._make_chunk(current_chunk, current_headings, chunk_idx))
        
        return chunks
    
    @staticmethod
    def _make_chunk(content: str, headings: List[Dict], index: int) -> Dict[str, Any]:
        """Create a chunk with heading context prefix for better retrieval."""
        # Build heading context (e.g., "## Section > ### Subsection")
        if headings:
            context = " > ".join(h['text'] for h in headings[-3:])  # Last 3 heading levels
            full_content = f"[Context: {context}]\n\n{content}"
        else:
            full_content = content
        
        chunk_hash = hashlib.sha256(full_content.encode("utf-8")).hexdigest()
        return {
            "content": full_content,
            "index": index,
            "hash": chunk_hash
        }

    @staticmethod
    def chunk_code(text: str, extension: str, chunk_size: int = 3000, overlap: int = 300) -> List[Dict[str, Any]]:
        """
        Chunk code files logically:
        1. If the file is smaller than chunk_size * 1.5, return it as a single chunk.
        2. Otherwise, split by functions/classes or line boundaries.
        """
        if not text or not text.strip():
            return []
            
        # If file is relatively small, keep it whole to preserve context
        if len(text) <= chunk_size * 1.5:
            return [Chunker._make_chunk(text, [], 0)]
            
        # Split by lines
        lines = text.replace('\r\n', '\n').replace('\r', '\n').split('\n')
        
        chunks = []
        current_lines = []
        current_len = 0
        chunk_idx = 0
        
        # Code boundary regex (matches start of classes/functions across Python, JS, TS, Java, C++, C#)
        boundary_regex = re.compile(
            r'^(def\s+|class\s+|function\s+|export\s+class\s+|export\s+default\s+|export\s+function\s+|'
            r'public\s+class\s+|public\s+interface\s+|public\s+enum\s+|'
            r'public\s+void\s+|private\s+void\s+|public\s+\w+\s+\w+\s*\(|'
            r'async\s+function\s+|func\s+|fn\s+)',
            re.IGNORECASE
        )
        
        for line in lines:
            line_len = len(line) + 1
            is_boundary = bool(boundary_regex.match(line))
            
            # Start a new chunk at logical boundaries or when size is exceeded
            if (is_boundary and current_len >= chunk_size * 0.7) or (current_len + line_len > chunk_size):
                if current_lines:
                    chunk_content = "\n".join(current_lines)
                    chunks.append(Chunker._make_chunk(chunk_content, [], chunk_idx))
                    chunk_idx += 1
                    
                    # Implement overlap by copying the last lines up to the overlap length
                    overlap_lines = []
                    overlap_len = 0
                    for ol in reversed(current_lines):
                        if overlap_len + len(ol) + 1 > overlap:
                            break
                        overlap_lines.insert(0, ol)
                        overlap_len += len(ol) + 1
                    current_lines = overlap_lines
                    current_len = overlap_len
                    
            current_lines.append(line)
            current_len += line_len
            
        if current_lines:
            chunk_content = "\n".join(current_lines)
            chunks.append(Chunker._make_chunk(chunk_content, [], chunk_idx))
            
        return chunks

    @staticmethod
    def chunk_file(text: str, filename: str, chunk_size: int = 1000, overlap: int = 100) -> List[Dict[str, Any]]:
        """
        Intelligently chunk a file based on its type (code vs text).
        """
        if not text or not text.strip():
            return []
            
        from pathlib import Path
        ext = Path(filename).suffix.lower()
        code_exts = {".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".cpp", ".c", ".h", ".cs", ".php", ".kt", ".swift", ".rb"}
        
        if ext in code_exts:
            # Code-specific logical chunking (larger chunk size for code context)
            code_chunk_size = max(3000, chunk_size * 3)
            code_overlap = max(300, overlap * 3)
            return Chunker.chunk_code(text, ext, chunk_size=code_chunk_size, overlap=code_overlap)
        else:
            # Normal text paragraph chunking
            return Chunker.chunk_text(text, chunk_size=chunk_size, overlap=overlap)
