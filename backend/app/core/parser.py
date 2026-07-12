import os
import re
import ast
from pathlib import Path
from typing import Dict, Any, List, Set
from markitdown import MarkItDown
from pylatexenc.latex2text import LatexNodes2Text

_md_converter = MarkItDown()
_latex2text = LatexNodes2Text()
_MARKITDOWN_EXTS = {".pdf", ".docx", ".pptx", ".xlsx", ".html", ".htm", ".epub", ".csv", ".xml"}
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
                
            elif ext in [".txt", ".md", ".json", ".csv", ".html", ".xml", ".yaml", ".yml", ".ini", ".conf"]:
                result["text"] = DocumentParser._parse_text(file_path)
                if ext == ".md":
                    # Extract markdown links for the graph
                    nodes, edges = DocumentParser._extract_markdown_relations(file_path, result["text"])
                    result["graph_nodes"].extend(nodes)
                    result["graph_edges"].extend(edges)
                    
            elif ext in _MARKITDOWN_EXTS:
                result["text"] = DocumentParser._parse_markitdown(file_path)
                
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
        return result.text_content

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

        # --- STEP 1: Protect verbatim/lstlisting environments (keep as-is) ---
        protected = {}
        def _protect_env(m):
            key = f"__PROTECTED_{len(protected)}__"
            protected[key] = m.group(0)
            return key

        # Verbatim / code blocks — preserve exactly
        cleaned = re.sub(
            r'\\begin\{(lstlisting|verbatim|lstlistinglisting)\}.*?\\end\{\1\}',
            _protect_env, cleaned, flags=re.DOTALL
        )

        # --- STEP 2: Convert MATH environments to Unicode ---
        # These are the real math environments
        MATH_ENVS = r'(equation|align|gather|multline|eqnarray|flalign|alignat|split|math|displaymath|matrix|pmatrix|bmatrix|vmatrix|cases|dcases|rcases|drcases|array)'
        math_env_pattern = re.compile(
            r'\\begin\{' + MATH_ENVS + r'\}(.*?)\\end\{' + MATH_ENVS + r'\}',
            re.DOTALL
        )

        def _convert_math_env(m):
            content = m.group(1) if m.group(1) else m.group(3) if m.group(3) else m.group(0)
            return _convert_math(content)

        cleaned = math_env_pattern.sub(_convert_math_env, cleaned)

        # --- STEP 3: Convert display math \[ ... \] and $$ ... $$ ---
        cleaned = re.sub(r'\\\[(.+?)\\\]', lambda m: _convert_math(m.group(1)), cleaned, flags=re.DOTALL)
        cleaned = re.sub(r'\$\$(.+?)\$\$', lambda m: _convert_math(m.group(1)), cleaned, flags=re.DOTALL)

        # --- STEP 4: Convert inline math \( ... \) and $ ... $ ---
        cleaned = re.sub(r'\\\((.+?)\\\)', lambda m: _convert_math(m.group(1)), cleaned)
        cleaned = re.sub(r'(?<!\$)\$(?!\$)(.+?)(?<!\$)\$(?!\$)', lambda m: _convert_math(m.group(1)), cleaned)

        # --- STEP 5: Convert specific math commands (NOT all commands) ---
        # Only convert commands that are clearly math-related
        MATH_COMMANDS = r'(frac|dfrac|tfrac|sqrt|sum|prod|int|iint|iiint|oint|limit|infty|partial|nabla|alpha|beta|gamma|delta|epsilon|theta|lambda|mu|sigma|omega|phi|psi|chi|rho|tau|pi|eta|nu|kappa|zeta|xi|Delta|Gamma|Theta|Lambda|Sigma|Omega|Phi|Psi|forall|exists|neg|land|lor|implies|iff|leq|geq|neq|approx|equiv|sim|simeq|cong|propto|perp|parallel|subset|supset|in|notin|cup|cap|cdot|times|div|pm|mp|oplus|otimes|angle|degree|circ|star|dagger|ddagger|le|ge|ll|gg|prec|succ|preceq|succeq|ll|gg)'
        cleaned = re.sub(
            r'\\' + MATH_COMMANDS + r'(\{[^}]*\})*',
            lambda m: _convert_math(m.group(0)),
            cleaned
        )

        # --- STEP 6: Handle structured environments (NOT math) ---
        # Tables
        cleaned = re.sub(r'\\begin\{table\}(\[.*?\])?', '', cleaned)
        cleaned = re.sub(r'\\end\{table\}', '', cleaned)
        cleaned = re.sub(r'\\begin\{tabular\}(\[.*?\])?\{[^}]*\}', '', cleaned)
        cleaned = re.sub(r'\\end\{tabular\}', '', cleaned)
        cleaned = re.sub(r'\\begin\{tabularx\}(\[.*?\])?\{[^}]*\}\{[^}]*\}', '', cleaned)
        cleaned = re.sub(r'\\end\{tabularx\}', '', cleaned)

        # Figures
        cleaned = re.sub(r'\\begin\{figure\}(\[.*?\])?', '', cleaned)
        cleaned = re.sub(r'\\end\{figure\}', '', cleaned)
        cleaned = re.sub(r'\\begin\{figure\*\}(\[.*?\])?', '', cleaned)
        cleaned = re.sub(r'\\end\{figure\*\}', '', cleaned)

        # Captions — preserve the text
        cleaned = re.sub(r'\\caption\{(.+?)\}', r'\n> \1\n', cleaned)

        # --- STEP 7: Convert sectioning to markdown ---
        cleaned = re.sub(r'\\chapter\{(.+?)\}', r'\n## \1\n', cleaned)
        cleaned = re.sub(r'\\section\{(.+?)\}', r'\n## \1\n', cleaned)
        cleaned = re.sub(r'\\subsection\{(.+?)\}', r'\n### \1\n', cleaned)
        cleaned = re.sub(r'\\subsubsection\{(.+?)\}', r'\n#### \1\n', cleaned)
        cleaned = re.sub(r'\\paragraph\{(.+?)\}', r'\n##### \1\n', cleaned)

        # --- STEP 8: Convert list environments ---
        cleaned = re.sub(r'\\begin\{itemize\}', '', cleaned)
        cleaned = re.sub(r'\\end\{itemize\}', '', cleaned)
        cleaned = re.sub(r'\\begin\{enumerate\}', '', cleaned)
        cleaned = re.sub(r'\\end\{enumerate\}', '', cleaned)
        cleaned = re.sub(r'\\begin\{description\}', '', cleaned)
        cleaned = re.sub(r'\\end\{description\}', '', cleaned)
        cleaned = re.sub(r'\\item\s*', '- ', cleaned)

        # --- STEP 9: Convert text formatting ---
        cleaned = re.sub(r'\\textbf\{(.+?)\}', r'**\1**', cleaned)
        cleaned = re.sub(r'\\textit\{(.+?)\}', r'*\1*', cleaned)
        cleaned = re.sub(r'\\emph\{(.+?)\}', r'*\1*', cleaned)
        cleaned = re.sub(r'\\texttt\{(.+?)\}', r'`\1`', cleaned)
        cleaned = re.sub(r'\\text\{(.+?)\}', r'\1', cleaned)

        # --- STEP 10: Convert references ---
        cleaned = re.sub(r'\\label\{(.+?)\}', r'[\1]', cleaned)
        cleaned = re.sub(r'\\ref\{(.+?)\}', r'[\1]', cleaned)
        cleaned = re.sub(r'\\eqref\{(.+?)\}', r'[\1]', cleaned)
        cleaned = re.sub(r'\\cite\{(.+?)\}', r'[\1]', cleaned)
        cleaned = re.sub(r'\\input\{(.+?)\}', r'[include: \1]', cleaned)
        cleaned = re.sub(r'\\include\{(.+?)\}', r'[include: \1]', cleaned)

        # --- STEP 11: Convert URLs ---
        cleaned = re.sub(r'\\url\{(.+?)\}', r'\1', cleaned)
        cleaned = re.sub(r'\\href\{(.+?)\}\{(.+?)\}', r'[\2](\1)', cleaned)

        # --- STEP 12: Strip remaining unknown commands but keep their argument text ---
        # Be conservative: only strip simple \command{arg} patterns, NOT complex ones
        cleaned = re.sub(r'\\[a-zA-Z]+\*?\{([^}]*)\}', r'\1', cleaned)
        # Strip standalone commands without arguments (e.g., \centering, \hfill, \\)
        cleaned = re.sub(r'\\(?:centering|hfill|vfill|newline|\\\\|bigskip|medskip|smallskip|hline|cline\{[^}]*\}|noindent|maketitle|tableofcontents)', '', cleaned)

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
