import os
import re
import ast
import struct
from pathlib import Path
from typing import Dict, Any, List, Set
from markitdown import MarkItDown
from pylatexenc.latex2text import LatexNodes2Text

# Initialize MarkItDown with OCR plugin support
try:
    _md_converter = MarkItDown(enable_plugins=True)
except TypeError:
    # Older version fallback — no plugin kwarg
    _md_converter = MarkItDown()
_latex2text = LatexNodes2Text()
_MARKITDOWN_EXTS = {".pdf", ".docx", ".pptx", ".xlsx", ".html", ".htm", ".epub", ".csv", ".xml"}
_LEGACY_OFFICE_EXTS = {".doc", ".ppt", ".xls"}
_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tiff", ".tif"}
_LATEX_EXTS = {".tex", ".sty", ".cls", ".bib", ".bbl"}
_VIDEO_EXTS = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".wmv", ".m4v"}
_NOTEBOOK_EXTS = {".ipynb"}

class DocumentParser:
    @staticmethod
    def parse_file(file_path: Path) -> Dict[str, Any]:
        """
        Parses a file based on its extension and returns raw text content
        along with structural relation data for the Knowledge Graph.
        """
        ext = file_path.suffix.lower()
        result = {
            "text": "",
            "metadata": {
                "size_bytes": file_path.stat().st_size,
                "last_modified": file_path.stat().st_mtime,
                "extension": ext,
            },
            "graph_nodes": [],
            "graph_edges": []
        }
        
        try:
            if ext in _VIDEO_EXTS:
                result["text"], video_meta = DocumentParser._parse_video(file_path)
                result["metadata"].update(video_meta)

            elif ext in _IMAGE_EXTS:
                img_text, img_meta, img_nodes, img_edges = DocumentParser._parse_image(file_path)
                result["text"] = img_text
                result["metadata"].update(img_meta)
                result["graph_nodes"].extend(img_nodes)
                result["graph_edges"].extend(img_edges)
                
            elif ext in [".txt", ".md", ".json", ".csv", ".html", ".xml", ".yaml", ".yml", ".ini", ".conf"]:
                result["text"] = DocumentParser._parse_text(file_path)
                if ext == ".md":
                    # Extract markdown links for the graph
                    nodes, edges = DocumentParser._extract_markdown_relations(file_path, result["text"])
                    result["graph_nodes"].extend(nodes)
                    result["graph_edges"].extend(edges)
                    
            elif ext in _MARKITDOWN_EXTS:
                result["text"] = DocumentParser._parse_markitdown(file_path)

            elif ext in _LEGACY_OFFICE_EXTS:
                result["text"] = DocumentParser._parse_legacy_office(file_path)
                
            elif ext in _LATEX_EXTS:
                result["text"] = DocumentParser._parse_latex(file_path)
                
            elif ext in _NOTEBOOK_EXTS:
                result["text"], nodes, edges = DocumentParser._parse_notebook(file_path)
                result["graph_nodes"].extend(nodes)
                result["graph_edges"].extend(edges)
                
            elif ext in [".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".cpp", ".c", ".h", ".cs", ".php"]:
                result["text"] = DocumentParser._parse_text(file_path)
                nodes, edges = DocumentParser._extract_code_relations(file_path, result["text"], ext)
                result["graph_nodes"].extend(nodes)
                result["graph_edges"].extend(edges)
                
            else:
                # Fallback: try reading as text
                try:
                    result["text"] = DocumentParser._parse_text(file_path)
                except Exception:
                    result["text"] = f"[Unsupported binary file: {file_path.name}]"
                    
        except Exception as e:
            result["text"] = f"[Error parsing file {file_path.name}: {str(e)}]"
            
        return result

    @staticmethod
    def _parse_text(file_path: Path) -> str:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    @staticmethod
    def _parse_notebook(file_path: Path) -> tuple:
        """Parse Jupyter notebook (.ipynb) — extract text from markdown and code cells."""
        import json
        nodes, edges = [], []
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                nb = json.load(f)
        except Exception:
            return "[Error reading notebook]", nodes, edges

        cells = nb.get("cells", [])
        sections = []
        func_counter = 0

        for i, cell in enumerate(cells):
            cell_type = cell.get("cell_type", "")
            source = "".join(cell.get("source", []))
            if not source.strip():
                continue

            if cell_type == "markdown":
                sections.append(source)
                # Extract headings as concept nodes
                for line in source.splitlines():
                    m = re.match(r'^#{1,3}\s+(.+)', line)
                    if m:
                        heading = m.group(1).strip()
                        node_id = f"notebook_section:{file_path.name}::{heading[:50]}"
                        nodes.append({"id": node_id, "type": "section", "label": heading})
                        edges.append({"source": f"file:{file_path.resolve().as_posix()}", "target": node_id, "type": "defines"})

            elif cell_type == "code":
                sections.append(f"```python\n{source}\n```")
                # Extract function/class definitions
                try:
                    tree = ast.parse(source)
                    for node in ast.walk(tree):
                        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            func_counter += 1
                            fn_id = f"notebook_func:{file_path.name}::L{node.lineno}_{node.name}"
                            nodes.append({"id": fn_id, "type": "function", "label": node.name, "properties": {"line": node.lineno}})
                            edges.append({"source": f"file:{file_path.resolve().as_posix()}", "target": fn_id, "type": "defines"})
                        elif isinstance(node, ast.ClassDef):
                            cls_id = f"notebook_class:{file_path.name}::L{node.lineno}_{node.name}"
                            nodes.append({"id": cls_id, "type": "class", "label": node.name, "properties": {"line": node.lineno}})
                            edges.append({"source": f"file:{file_path.resolve().as_posix()}", "target": cls_id, "type": "defines"})
                except SyntaxError:
                    pass

        text = f"# Notebook: {file_path.name}\n\n" + "\n\n".join(sections)
        return text, nodes, edges

    @staticmethod
    def _parse_video(file_path: Path) -> tuple:
        """Extract audio and transcribe video via FFmpeg + Whisper."""
        from app.core.video_processor import process_video
        result = process_video(file_path)
        return result["text"], result["metadata"]

    @staticmethod
    def _parse_markitdown(file_path: Path) -> str:
        result = _md_converter.convert_local(str(file_path))
        text = result.text_content
        # If text is too short for a multi-page PDF, likely scanned — try OCR
        if file_path.suffix.lower() == ".pdf" and len(text.strip()) < 100:
            ocr_text = DocumentParser._parse_pdf_ocr(file_path)
            if ocr_text and len(ocr_text) > len(text.strip()):
                return ocr_text
        return text

    @staticmethod
    def _parse_pdf_ocr(file_path: Path, max_pages: int = 20) -> str:
        """OCR scanned PDF: render pages to images, use moondream vision model."""
        try:
            import fitz  # pymupdf
            import base64
            import httpx
            from app.config import settings

            doc = fitz.open(str(file_path))
            if doc.page_count == 0:
                return ""

            # Find vision model
            vision_model = None
            try:
                with httpx.Client(timeout=2.0) as client:
                    resp = client.get(f"{settings.OLLAMA_HOST}/api/tags")
                    if resp.status_code == 200:
                        models = [m["name"] for m in resp.json().get("models", [])]
                        for m in models:
                            if any(v in m.lower() for v in ("moondream", "llava", "bakllava", "minicpm-v")):
                                vision_model = m
                                break
            except Exception:
                return ""

            if not vision_model:
                return ""

            pages_to_scan = min(doc.page_count, max_pages)
            ocr_parts = [f"# PDF OCR: {file_path.name} ({doc.page_count} pages)\n"]

            for page_num in range(pages_to_scan):
                page = doc[page_num]
                # Render page to image (2x for better OCR quality)
                pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                img_bytes = pix.tobytes("png")
                img_b64 = base64.b64encode(img_bytes).decode("utf-8")

                try:
                    with httpx.Client(timeout=30.0) as client:
                        resp = client.post(
                            f"{settings.OLLAMA_HOST}/api/generate",
                            json={
                                "model": vision_model,
                                "prompt": "Extract ALL text from this image exactly as written. Preserve structure, bullet points, and formatting. Output ONLY the extracted text, no commentary.",
                                "images": [img_b64],
                                "stream": False,
                            },
                        )
                        if resp.status_code == 200:
                            page_text = resp.json().get("response", "").strip()
                            if page_text:
                                ocr_parts.append(f"\n## Page {page_num + 1}\n\n{page_text}")
                except Exception:
                    continue

            doc.close()
            return "\n".join(ocr_parts) if len(ocr_parts) > 1 else ""
        except Exception as e:
            print(f"[OCR] PDF OCR error: {e}")
            return ""

    @staticmethod
    def _parse_image(file_path: Path) -> tuple:
        """Parse image: extract EXIF metadata + optional Ollama Vision description."""
        from PIL import Image
        from PIL.ExifTags import TAGS
        meta = {"type": "image"}
        text_parts = [f"# Image: {file_path.name}\n"]

        # 1. EXIF metadata extraction
        try:
            img = Image.open(file_path)
            meta["width"] = img.width
            meta["height"] = img.height
            meta["format"] = img.format or file_path.suffix.upper()
            meta["mode"] = img.mode

            exif_data = img._getexif()
            if exif_data:
                exif_lines = []
                for tag_id, value in exif_data.items():
                    tag_name = TAGS.get(tag_id, tag_id)
                    if isinstance(value, bytes):
                        continue  # Skip binary blobs
                    if isinstance(value, str) and len(value) > 200:
                        continue  # Skip very long strings
                    exif_lines.append(f"- {tag_name}: {value}")
                if exif_lines:
                    text_parts.append("## EXIF Metadata\n" + "\n".join(exif_lines[:30]))
            img.close()
        except Exception:
            pass

        # 2. Image Vision Description (Local Ollama with Gemini Cloud fallback - Sync)
        description = None
        try:
            from app.services.ollama_client import LLMService
            img_bytes = file_path.read_bytes()
            mime_type = f"image/{file_path.suffix.lower().replace('.', '')}"
            
            description = LLMService.describe_image_sync(img_bytes, mime_type)
            if description:
                text_parts.append(f"\n## AI Description\n{description}")
        except Exception as e:
            print(f"[parser] Vision description failed: {e}")

        # 3. Diagram-to-Knowledge Graph (Task H3)
        nodes = []
        edges = []
        try:
            is_diagram = False
            if description:
                desc_lower = description.lower()
                diagram_keywords = ("diagram", "flowchart", "architecture", "graph", "schema", "chart", "flow", "sơ đồ", "bản đồ", "kiến trúc", "quy trình")
                if any(kw in desc_lower for kw in diagram_keywords):
                    is_diagram = True
            
            if is_diagram:
                from app.services.ollama_client import LLMService
                print(f"[parser] Diagram detected in {file_path.name}. Extracting structural entities...")
                diagram_data = LLMService.extract_diagram_graph_sync(img_bytes, mime_type)
                
                raw_nodes = diagram_data.get("nodes", [])
                raw_edges = diagram_data.get("edges", [])
                
                if raw_nodes:
                    file_node_id = f"file:{file_path.resolve().as_posix()}"
                    
                    # Convert nodes to standard format
                    for node in raw_nodes:
                        node_id = node.get("id")
                        node_label = node.get("label") or node_id
                        node_type = node.get("type") or "diagram_entity"
                        
                        if node_id:
                            # Clean node ID
                            cleaned_id = re.sub(r'[^a-zA-Z0-9_]', '_', node_id.lower().strip())
                            cleaned_node_id = f"entity:{cleaned_id}"
                            
                            # Add node
                            nodes.append({
                                "id": cleaned_node_id,
                                "type": node_type,
                                "label": node_label,
                                "properties": {"extracted_from_diagram": file_path.name}
                            })
                            
                            # Link to the original file parent node with "depicts" edge
                            edges.append({
                                "source": file_node_id,
                                "target": cleaned_node_id,
                                "type": "depicts"
                            })
                            
                    # Convert edges to standard format
                    for edge in raw_edges:
                        source_id = edge.get("source")
                        target_id = edge.get("target")
                        rel_type = edge.get("type") or "connects"
                        
                        if source_id and target_id:
                            cleaned_source = f"entity:{re.sub(r'[^a-zA-Z0-9_]', '_', source_id.lower().strip())}"
                            cleaned_target = f"entity:{re.sub(r'[^a-zA-Z0-9_]', '_', target_id.lower().strip())}"
                            
                            edges.append({
                                "source": cleaned_source,
                                "target": cleaned_target,
                                "type": rel_type
                            })
                            
                    print(f"[parser] Extracted {len(nodes)} entities and {len(edges)} relations from diagram.")
                    
                    # Append description text parts for FTS indexing
                    text_parts.append("\n## Extracted Diagram Entities\n" + "\n".join(f"- {n['label']} ({n['type']})" for n in nodes))
                    text_parts.append("\n## Extracted Diagram Connections\n" + "\n".join(f"- {e['source'].replace('entity:', '')} --[{e['type']}]--> {e['target'].replace('entity:', '')}" for e in edges if e['type'] != "depicts"))
        except Exception as e:
            print(f"[parser] Diagram extraction failed: {e}")

        return "\n\n".join(text_parts), meta, nodes, edges

    @staticmethod
    def _parse_legacy_office(file_path: Path) -> str:
        """Parse legacy .doc/.ppt/.xls files with best-effort fallback chain."""
        ext = file_path.suffix.lower()

        # Strategy 1: Try MarkItDown (latest versions may handle some legacy formats)
        try:
            result = _md_converter.convert_local(str(file_path))
            if result.text_content and len(result.text_content.strip()) > 20:
                return result.text_content
        except Exception:
            pass

        # Strategy 2: For .doc files, try olefile-based raw text extraction
        if ext == ".doc":
            try:
                import olefile
                ole = olefile.OleFileIO(str(file_path))
                if ole.exists("WordDocument"):
                    # Extract raw text from the Word Document stream
                    stream = ole.openstream("WordDocument")
                    data = stream.read()
                    # Extract ASCII text portions
                    text_chars = []
                    for byte in data:
                        if 32 <= byte <= 126 or byte in (10, 13, 9):
                            text_chars.append(chr(byte))
                        elif text_chars and text_chars[-1] != ' ':
                            text_chars.append(' ')
                    raw_text = ''.join(text_chars)
                    # Clean up: collapse whitespace
                    raw_text = re.sub(r'\s+', ' ', raw_text).strip()
                    if len(raw_text) > 50:
                        ole.close()
                        return f"# {file_path.name}\n\n{raw_text}"
                ole.close()
            except Exception:
                pass

        # Strategy 3: Raw binary text extraction (last resort)
        try:
            with open(file_path, "rb") as f:
                raw = f.read()
            # Extract printable ASCII/UTF sequences
            text_chunks = []
            current = []
            for byte in raw:
                if 32 <= byte <= 126 or byte in (10, 13, 9):
                    current.append(chr(byte))
                else:
                    if len(current) >= 4:  # Only keep sequences of 4+ chars
                        text_chunks.append(''.join(current))
                    current = []
            if len(current) >= 4:
                text_chunks.append(''.join(current))
            extracted = ' '.join(text_chunks)
            extracted = re.sub(r'\s+', ' ', extracted).strip()
            if len(extracted) > 50:
                return f"# {file_path.name} (raw extraction)\n\n{extracted}"
        except Exception:
            pass

        return f"[Could not parse legacy file: {file_path.name}]"

    @staticmethod
    def _parse_latex(file_path: Path) -> str:
        raw = file_path.read_text(encoding="utf-8", errors="ignore")

        # Strip common preamble boilerplate to reduce noise
        cleaned = re.sub(r'\\documentclass(\[.*?\])?\{.*?\}', '', raw)
        cleaned = re.sub(r'\\usepackage(\[.*?\])?\{.*?\}', '', cleaned)
        cleaned = re.sub(r'\\title\{(.+?)\}', lambda m: f'# {m.group(1)}', cleaned)
        cleaned = re.sub(r'\\author\{.*?\}', '', cleaned)
        cleaned = re.sub(r'\\date\{.*?\}', '', cleaned)
        cleaned = re.sub(r'\\begin\{document\}', '', cleaned)
        cleaned = re.sub(r'\\end\{document\}', '', cleaned)

        # Helper: convert a LaTeX math string to Unicode
        def _convert_math(latex_str):
            try:
                return _latex2text.latex_to_text(latex_str)
            except Exception:
                return latex_str

        # --- STEP 1: Protect ALL non-math environments first ---
        protected = {}
        def _protect(m):
            key = f"__P{len(protected)}__"
            protected[key] = m.group(0)
            return key

        # Verbatim / code blocks — preserve exactly
        cleaned = re.sub(
            r'\\begin\{(lstlisting|verbatim|lstlistinglisting|minted|algorithm)\}.*?\\end\{\1\}',
            _protect, cleaned, flags=re.DOTALL
        )

        # Table environments — preserve content as text, strip tags
        def _protect_table(m):
            inner = m.group(0)
            # Extract caption if present
            caption_match = re.search(r'\\caption\{(.+?)\}', inner)
            caption = caption_match.group(1) if caption_match else ""
            # Remove begin/end tags
            inner = re.sub(r'\\begin\{(?:table|table\*|longtable)\}(\[.*?\])?', '', inner)
            inner = re.sub(r'\\end\{(?:table|table\*|longtable)\}', '', inner)
            # Remove caption from inner (it's already extracted)
            inner = re.sub(r'\\caption\{.+?\}', '', inner)
            # Strip tabular formatting but keep cell text
            inner = re.sub(r'\\begin\{tabular\}(\[.*?\])?\{[^}]*\}', '', inner)
            inner = re.sub(r'\\end\{tabular\}', '', inner)
            inner = re.sub(r'\\begin\{tabularx\}(\[.*?\])?\{[^}]*\}\{[^}]*\}', '', inner)
            inner = re.sub(r'\\end\{tabularx\}', '', inner)
            inner = re.sub(r'\\hline|\\cline\{[^}]*\}|\\toprule|\\midrule|\\bottomrule', '', inner)
            inner = re.sub(r'&', ' | ', inner)
            inner = re.sub(r'\\\\', '\n', inner)
            inner = re.sub(r'\\centering', '', inner)
            inner = re.sub(r'\\includegraphics(\[.*?\])?\{[^}]*\}', '', inner)
            # Clean up whitespace
            inner = re.sub(r'\n\s*\n', '\n', inner).strip()
            if caption:
                return f"\n> **Table:** {caption}\n{inner}\n"
            return f"\n{inner}\n" if inner else ""

        cleaned = re.sub(
            r'\\begin\{(table|table\*|longtable)\}.*?\\end\{\1\}',
            _protect_table, cleaned, flags=re.DOTALL
        )

        # Figure environments — extract caption, strip rest
        def _protect_figure(m):
            inner = m.group(2) if m.group(2) else ""
            caption = re.search(r'\\caption\{(.+?)\}', inner)
            return f"\n> {caption.group(1)}\n" if caption else ""

        cleaned = re.sub(
            r'\\begin\{(figure|figure\*)\}(\[.*?\])?(.*?)\\end\{\1\}',
            _protect_figure, cleaned, flags=re.DOTALL
        )

        # Quote/verse — preserve as block text
        cleaned = re.sub(
            r'\\begin\{(quote|verse)\}(.*?)\\end\{\1\}',
            lambda m: f"\n> {m.group(2).strip()}\n", cleaned, flags=re.DOTALL
        )

        # --- STEP 2: Convert MATH environments to Unicode ---
        MATH_ENVS_LIST = ['equation', 'align', 'gather', 'multline', 'eqnarray', 'flalign', 'alignat', 'split', 'math', 'displaymath', 'matrix', 'pmatrix', 'bmatrix', 'vmatrix', 'cases', 'dcases', 'rcases', 'drcases', 'array']
        env_names = '|'.join(MATH_ENVS_LIST)
        math_env_pattern = re.compile(
            r'\\begin\{(' + env_names + r')\*?\}(.*?)\\end\{\1\*?\}',
            re.DOTALL
        )

        def _replace_math_envs(text):
            result = []
            last_end = 0
            for m in math_env_pattern.finditer(text):
                result.append(text[last_end:m.start()])
                content = m.group(2) if m.group(2) else ""
                result.append(_convert_math(content))
                last_end = m.end()
            result.append(text[last_end:])
            return ''.join(result)

        cleaned = _replace_math_envs(cleaned)

        # --- STEP 3: Convert display math \[ ... \] and $$ ... $$ ---
        cleaned = re.sub(r'\\\[(.+?)\\\]', lambda m: _convert_math(m.group(1)), cleaned, flags=re.DOTALL)
        cleaned = re.sub(r'\$\$(.+?)\$\$', lambda m: _convert_math(m.group(1)), cleaned, flags=re.DOTALL)

        # --- STEP 4: Convert inline math \( ... \) and $ ... $ ---
        cleaned = re.sub(r'\\\((.+?)\\\)', lambda m: _convert_math(m.group(1)), cleaned)
        cleaned = re.sub(r'(?<!\$)\$(?!\$)(.+?)(?<!\$)\$(?!\$)', lambda m: _convert_math(m.group(1)), cleaned)

        # --- STEP 5: Convert sectioning to markdown ---
        cleaned = re.sub(r'\\chapter\{(.+?)\}', r'\n## \1\n', cleaned)
        cleaned = re.sub(r'\\section\{(.+?)\}', r'\n## \1\n', cleaned)
        cleaned = re.sub(r'\\subsection\{(.+?)\}', r'\n### \1\n', cleaned)
        cleaned = re.sub(r'\\subsubsection\{(.+?)\}', r'\n#### \1\n', cleaned)
        cleaned = re.sub(r'\\paragraph\{(.+?)\}', r'\n##### \1\n', cleaned)

        # --- STEP 6: Convert list environments ---
        cleaned = re.sub(r'\\begin\{itemize\}', '', cleaned)
        cleaned = re.sub(r'\\end\{itemize\}', '', cleaned)
        cleaned = re.sub(r'\\begin\{enumerate\}', '', cleaned)
        cleaned = re.sub(r'\\end\{enumerate\}', '', cleaned)
        cleaned = re.sub(r'\\begin\{description\}', '', cleaned)
        cleaned = re.sub(r'\\end\{description\}', '', cleaned)
        cleaned = re.sub(r'\\item\s*', '- ', cleaned)

        # --- STEP 7: Convert text formatting ---
        cleaned = re.sub(r'\\textbf\{(.+?)\}', r'**\1**', cleaned)
        cleaned = re.sub(r'\\textit\{(.+?)\}', r'*\1*', cleaned)
        cleaned = re.sub(r'\\emph\{(.+?)\}', r'*\1*', cleaned)
        cleaned = re.sub(r'\\texttt\{(.+?)\}', r'`\1`', cleaned)
        cleaned = re.sub(r'\\text\{(.+?)\}', r'\1', cleaned)

        # --- STEP 8: Captions already handled by table/figure protection ---

        # --- STEP 9: Convert references ---
        cleaned = re.sub(r'\\label\{(.+?)\}', r'[\1]', cleaned)
        cleaned = re.sub(r'\\ref\{(.+?)\}', r'[\1]', cleaned)
        cleaned = re.sub(r'\\eqref\{(.+?)\}', r'[\1]', cleaned)
        cleaned = re.sub(r'\\cite\{(.+?)\}', r'[\1]', cleaned)
        cleaned = re.sub(r'\\input\{(.+?)\}', r'[include: \1]', cleaned)
        cleaned = re.sub(r'\\include\{(.+?)\}', r'[include: \1]', cleaned)

        # --- STEP 10: Convert URLs ---
        cleaned = re.sub(r'\\url\{(.+?)\}', r'\1', cleaned)
        cleaned = re.sub(r'\\href\{(.+?)\}\{(.+?)\}', r'[\2](\1)', cleaned)

        # --- STEP 11: Strip structural commands (NOT math commands) ---
        cleaned = re.sub(r'\\(?:centering|hfill|vfill|newline|\\\\|bigskip|medskip|smallskip|hline|noindent|maketitle|tableofcontents|clearpage|newpage|pagebreak)', '', cleaned)

        # Strip unknown \command{arg} patterns — keep argument text
        cleaned = re.sub(r'\\[a-zA-Z]+\*?\{([^}]*)\}', r'\1', cleaned)

        # Restore protected environments
        for key, value in protected.items():
            cleaned = cleaned.replace(key, value)

        # Collapse excessive blank lines
        cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)

        return cleaned.strip()

    @staticmethod
    def _extract_markdown_relations(file_path: Path, text: str) -> tuple:
        """Extracts wikilinks, standard markdown links to build Graph edges."""
        nodes = []
        edges = []
        file_node_id = f"file:{file_path.resolve().as_posix()}"
        
        # Match standard links: [text](link)
        md_links = re.findall(r'\[([^\]]+)\]\(([^)]+)\)', text)
        for link_text, destination in md_links:
            # Clean destination
            if destination.startswith("http"):
                dest_id = f"web:{destination}"
                nodes.append({"id": dest_id, "type": "web", "label": link_text})
                edges.append({"source": file_node_id, "target": dest_id, "type": "links_to"})
            elif destination.endswith((".md", ".txt", ".png", ".jpg", ".pdf")):
                # Resolve relative path
                try:
                    resolved_dest = (file_path.parent / destination).resolve().as_posix()
                    dest_id = f"file:{resolved_dest}"
                    nodes.append({"id": dest_id, "type": "file", "label": os.path.basename(destination)})
                    edges.append({"source": file_node_id, "target": dest_id, "type": "links_to"})
                except Exception:
                    pass
                    
        # Match WikiLinks: [[WikiLink]] or [[WikiLink|Label]]
        wiki_links = re.findall(r'\[\[([^\]]+)\]\]', text)
        for link in wiki_links:
            parts = link.split("|")
            target = parts[0].strip()
            label = parts[1].strip() if len(parts) > 1 else target
            dest_id = f"concept:{target.lower()}"
            nodes.append({"id": dest_id, "type": "concept", "label": label})
            edges.append({"source": file_node_id, "target": dest_id, "type": "mentions"})
            
        return nodes, edges

    @staticmethod
    def _extract_code_relations(file_path: Path, text: str, ext: str) -> tuple:
        """Parses imports and structures from source code files to build Graph edges."""
        nodes = []
        edges = []
        file_node_id = f"file:{file_path.resolve().as_posix()}"
        
        # 1. Add file to a Project node (based on parent directory name)
        proj_dir = file_path.parent
        # Go up until we find a common project indicator or just use immediate folder
        project_name = proj_dir.name
        proj_node_id = f"project:{proj_dir.resolve().as_posix()}"
        nodes.append({"id": proj_node_id, "type": "project", "label": project_name})
        edges.append({"source": file_node_id, "target": proj_node_id, "type": "belongs_to"})
        
        # 2. Python-specific AST extraction
        if ext == ".py":
            try:
                tree = ast.parse(text)
                for node in ast.walk(tree):
                    # Class definition
                    if isinstance(node, ast.ClassDef):
                        class_node_id = f"class:{file_path.resolve().as_posix()}::{node.name}"
                        nodes.append({"id": class_node_id, "type": "class", "label": node.name})
                        edges.append({"source": file_node_id, "target": class_node_id, "type": "defines_class"})
                    # Function definition
                    elif isinstance(node, ast.FunctionDef):
                        func_node_id = f"function:{file_path.resolve().as_posix()}::{node.name}"
                        nodes.append({"id": func_node_id, "type": "function", "label": node.name})
                        edges.append({"source": file_node_id, "target": func_node_id, "type": "defines_function"})
                    # Import statements
                    elif isinstance(node, ast.Import):
                        for name in node.names:
                            lib_node_id = f"library:{name.name}"
                            nodes.append({"id": lib_node_id, "type": "library", "label": name.name})
                            edges.append({"source": file_node_id, "target": lib_node_id, "type": "imports"})
                            edges.append({"source": proj_node_id, "target": lib_node_id, "type": "uses_tech"})
                    elif isinstance(node, ast.ImportFrom):
                        if node.module:
                            lib_node_id = f"library:{node.module}"
                            nodes.append({"id": lib_node_id, "type": "library", "label": node.module})
                            edges.append({"source": file_node_id, "target": lib_node_id, "type": "imports"})
                            edges.append({"source": proj_node_id, "target": lib_node_id, "type": "uses_tech"})
            except Exception:
                pass # If AST fails due to syntax error, skip AST parsing and rely on basic search
                
        # 3. Regular Expression extraction for JS/TS/Go/Rust
        else:
            # Match imports e.g., import { x } from 'y'; or require('y') or import "y"
            imports = set()
            if ext in [".js", ".ts", ".jsx", ".tsx"]:
                # Matches import ... from 'lib' or import 'lib'
                js_imports = re.findall(r'(?:import\s+(?:[\w\s{},*]*\s+from\s+)?[\'"]([^\'"\s]+)[\'"])|(?:require\([\'"]([^\'"]+)[\'"]\))', text)
                for match in js_imports:
                    lib = match[0] or match[1]
                    if lib and not lib.startswith("."):
                        imports.add(lib)
            elif ext == ".go":
                go_imports = re.findall(r'import\s+[\'"]([^\'"]+)[\'"]', text)
                for lib in go_imports:
                    imports.add(lib)
            elif ext == ".rs":
                rust_imports = re.findall(r'use\s+([\w::]+)', text)
                for lib in rust_imports:
                    parts = lib.split("::")
                    if parts:
                        imports.add(parts[0])
                        
            for lib in imports:
                lib_node_id = f"library:{lib}"
                nodes.append({"id": lib_node_id, "type": "library", "label": lib})
                edges.append({"source": file_node_id, "target": lib_node_id, "type": "imports"})
                edges.append({"source": proj_node_id, "target": lib_node_id, "type": "uses_tech"})

            # Match function and class definitions via regex
            if ext in [".js", ".ts", ".jsx", ".tsx"]:
                classes = re.findall(r'class\s+([A-Za-z0-9_]+)', text)
                for c in classes[:15]: # Cap to prevent graph clutter
                    class_node_id = f"class:{file_path.resolve().as_posix()}::{c}"
                    nodes.append({"id": class_node_id, "type": "class", "label": c})
                    edges.append({"source": file_node_id, "target": class_node_id, "type": "defines_class"})
                    
                funcs = re.findall(r'(?:function\s+([A-Za-z0-9_]+))|(?:const\s+([A-Za-z0-9_]+)\s*=\s*(?:\([^)]*\)|[A-Za-z0-9_]+)\s*=>)', text)
                for match in funcs[:25]:
                    f_name = match[0] or match[1]
                    if f_name:
                        func_node_id = f"function:{file_path.resolve().as_posix()}::{f_name}"
                        nodes.append({"id": func_node_id, "type": "function", "label": f_name})
                        edges.append({"source": file_node_id, "target": func_node_id, "type": "defines_function"})
                        
        return nodes, edges
