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
