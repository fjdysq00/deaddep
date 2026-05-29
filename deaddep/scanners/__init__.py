"""Source code scanners — find actual imports/requires and map them to declared deps."""
import os
import re
from pathlib import Path
from typing import List, Set, Dict, Tuple
from deaddep.models import Dependency, Usage

# Directories to skip during source scanning
SKIP_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "env",
    ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache",
    "dist", "build", ".next", ".nuxt", "target",
    "vendor", "Pods", ".gradle", ".idea", ".vscode",
    "coverage", ".nyc_output", ".claude",
}

# File extensions to scan per ecosystem
ECO_EXTENSIONS = {
    "npm": {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte"},
    "pip": {".py"},
    "go": {".go"},
    "ruby": {".rb", ".rake"},
    "java": {".java", ".kt", ".scala"},
}

# JS/TS built-in modules that aren't npm packages
JS_BUILTINS = {
    "fs", "path", "os", "http", "https", "net", "crypto", "stream",
    "buffer", "child_process", "cluster", "url", "util", "events",
    "readline", "zlib", "querystring", "string_decoder", "timers",
    "tls", "dgram", "dns", "domain", "punycode", "v8", "vm", "worker_threads",
    "perf_hooks", "async_hooks", "assert", "console", "process", "tty",
    "inspector", "diagnostics_channel", "module", "repl", "trace_events",
    "wasi", "sqlite", "sea", "test",
}

# Python built-in/stdlib modules (common ones)
PY_STDLIB = {
    "os", "sys", "re", "json", "math", "datetime", "time", "io", "typing",
    "collections", "functools", "itertools", "pathlib", "hashlib", "logging",
    "unittest", "subprocess", "argparse", "configparser", "csv", "email",
    "html", "http", "xml", "urllib", "socket", "ssl", "select", "signal",
    "threading", "multiprocessing", "concurrent", "asyncio", "contextlib",
    "abc", "copy", "pprint", "textwrap", "struct", "codecs", "unicodedata",
    "string", "difflib", "textwrap", "locale", "gettext", "weakref",
    "types", "enum", "dataclasses", "decimal", "fractions", "random",
    "statistics", "secrets", "hmac", "base64", "binascii", "codeop",
    "compileall", "dis", "pickle", "shelve", "sqlite3", "zipfile",
    "tarfile", "gzip", "bz2", "lzma", "zlib", "tempfile", "glob",
    "fnmatch", "linecache", "tokenize", "ast", "symtable", "keyword",
    "token", "traceback", "warnings", "contextvars", "pdb", "profile",
    "timeit", "trace", "gc", "inspect", "site", "sysconfig", "builtins",
    "importlib", "pkgutil", "operator", "atexit", "signal", "mmap",
    "ctypes", "msilib", "posix", "errno", "faulthandler",
}

# Go stdlib packages (common)
GO_STDLIB = {
    "fmt", "os", "io", "net", "log", "math", "sort", "strings", "strconv",
    "bytes", "bufio", "time", "context", "sync", "errors", "testing",
    "reflect", "regexp", "path", "filepath", "encoding", "encoding/json",
    "encoding/xml", "html", "html/template", "text/template",
    "database/sql", "crypto", "crypto/tls", "crypto/md5", "crypto/sha256",
    "flag", "os/exec", "os/signal", "os/user", "net/http", "net/url",
    "syscall", "runtime", "unsafe", "go/ast", "go/parser", "go/token",
}

# Known pip package-to-import name mappings (package name -> possible import names)
KNOWN_IMPORT_NAMES = {
    "python-dotenv": ["dotenv"],
    "python-dateutil": ["dateutil"],
    "python-multipart": ["multipart"],
    "python-jose": ["jose"],
    "pillow": ["PIL"],
    "opencv-python": ["cv2"],
    "opencv-python-headless": ["cv2"],
    "scikit-learn": ["sklearn"],
    "scikit-image": ["skimage"],
    "beautifulsoup4": ["bs4"],
    "pyyaml": ["yaml"],
    "python-magic": ["magic"],
    "attrs": ["attr"],
    "pyserial": ["serial"],
    "python-Levenshtein": ["Levenshtein"],
    "paho-mqtt": ["paho"],
    "protobuf": ["google.protobuf"],
    "pyjwt": ["jwt"],
    "python-telegram-bot": ["telegram"],
    "pywin32": ["win32api", "win32con"],
    "mysql-connector-python": ["mysql.connector"],
    "psycopg2-binary": ["psycopg2"],
    "psycopg2": ["psycopg2"],
    # Django ecosystem
    "djangorestframework": ["rest_framework"],
    "django-rest-framework": ["rest_framework"],
    "django-cors-headers": ["corsheaders"],
    "django-environ": ["environ"],
    "django-storages": ["storages"],
    "django-redis": ["django_redis"],
    "channels-redis": ["channels_redis"],
    "django-filter": ["django_filters"],
    "django-allauth": ["allauth"],
    "dj-rest-auth": ["dj_rest_auth"],
    "django-extensions": ["django_extensions"],
    "django-debug-toolbar": ["debug_toolbar"],
    "django-crispy-forms": ["crispy_forms", "crispy_forms_tags", "crispy_bootstrap5"],
    "django-import-export": ["import_export"],
    "django-celery-beat": ["django_celery_beat"],
    "django-celery-results": ["django_celery_results"],
    "django-model-utils": ["model_utils"],
    "django-filter": ["django_filters"],
    "drf-spectacular": ["drf_spectacular"],
    "drf-yasg": ["drf_yasg"],
    # More common packages
    "flask-sqlalchemy": ["flask_sqlalchemy"],
    "flask-migrate": ["flask_migrate"],
    "flask-cors": ["flask_cors"],
    "flask-jwt-extended": ["flask_jwt_extended"],
    "flask-login": ["flask_login"],
    "flask-mail": ["flask_mail"],
    "flask-wtf": ["flask_wtf"],
    "flask-caching": ["flask_caching"],
    "python-socketio": ["socketio"],
    "python-engineio": ["engineio"],
    "twisted": ["twisted"],
    "google-cloud-storage": ["google.cloud.storage"],
    "google-cloud-bigquery": ["google.cloud.bigquery"],
    "google-auth": ["google.auth"],
    "azure-storage-blob": ["azure.storage.blob"],
    "sendgrid": ["sendgrid"],
    "slack-sdk": ["slack_sdk"],
    "discord.py": ["discord"],
    "websocket-client": ["websocket"],
    "python-slugify": ["slugify"],
    "text-unidecode": ["text_unidecode"],
    "markupsafe": ["markupsafe"],
    "jinja2": ["jinja2"],
    "pycparser": ["pycparser"],
    "cffi": ["cffi"],
    "charset-normalizer": ["charset_normalizer"],
}


def scan_source_files(project_path: str, ecosystem: str) -> Tuple[List[Usage], Set[str]]:
    """Scan source files for imports. Returns (usages, raw_import_names)."""
    extensions = ECO_EXTENSIONS.get(ecosystem, set())
    if not extensions:
        return [], set()

    usages = []
    raw_imports = set()

    for root, dirs, files in os.walk(project_path):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for filename in files:
            ext = Path(filename).suffix.lower()
            if ext not in extensions:
                continue

            filepath = os.path.join(root, filename)
            rel_path = os.path.relpath(filepath, project_path)

            try:
                with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                    for line_num, line in enumerate(f, 1):
                        found = _extract_imports(line, ecosystem)
                        for imp_name, raw_stmt in found:
                            raw_imports.add(imp_name)
                            usages.append(Usage(
                                dep_name=imp_name,
                                file_path=rel_path,
                                line_number=line_num,
                                import_statement=raw_stmt.strip(),
                            ))
            except (OSError, UnicodeDecodeError):
                continue

    return usages, raw_imports


def _extract_imports(line: str, ecosystem: str) -> List[Tuple[str, str]]:
    """Extract import names from a single line. Returns [(normalized_name, raw_statement)]."""
    results = []
    stripped = line.strip()

    if ecosystem == "npm":
        results.extend(_extract_js_imports(stripped))
    elif ecosystem == "pip":
        results.extend(_extract_py_imports(stripped))
    elif ecosystem == "go":
        results.extend(_extract_go_imports(stripped))
    elif ecosystem == "ruby":
        results.extend(_extract_ruby_imports(stripped))
    elif ecosystem == "java":
        results.extend(_extract_java_imports(stripped))

    return results


def _extract_js_imports(line: str) -> List[Tuple[str, str]]:
    """Extract JS/TS import names."""
    results = []

    # import ... from 'package' / import 'package'
    m = re.search(r"""(?:from\s+|import\s+)['"]([^'"./][^'"]*)['"]""", line)
    if m:
        raw = m.group(1)
        name = _normalize_npm_name(raw)
        if name and name not in JS_BUILTINS:
            results.append((name, line))
            return results

    # require('package')
    m = re.search(r"""require\s*\(\s*['"]([^'"./][^'"]*)['"]\s*\)""", line)
    if m:
        raw = m.group(1)
        name = _normalize_npm_name(raw)
        if name and name not in JS_BUILTINS:
            results.append((name, line))

    return results


def _normalize_npm_name(raw: str) -> str:
    """Normalize npm package name: @scope/pkg -> @scope/pkg, pkg/subpath -> pkg."""
    if raw.startswith("@"):
        # Scoped package: @scope/name/subpath -> @scope/name
        parts = raw.split("/")
        if len(parts) >= 2:
            return f"{parts[0]}/{parts[1]}"
    # Regular package: name/subpath -> name
    return raw.split("/")[0]


def _extract_py_imports(line: str) -> List[Tuple[str, str]]:
    """Extract Python import names."""
    results = []

    # import package, import package as alias, import package.sub
    m = re.match(r'^import\s+([a-zA-Z_][a-zA-Z0-9_]*)', line)
    if m:
        name = m.group(1)
        if name not in PY_STDLIB:
            results.append((name, line))
        return results

    # from package import ...
    # from package.sub import ...
    m = re.match(r'^from\s+([a-zA-Z_][a-zA-Z0-9_]*)', line)
    if m:
        name = m.group(1)
        if name not in PY_STDLIB and name != ".":
            results.append((name, line))

    return results


def _extract_go_imports(line: str) -> List[Tuple[str, str]]:
    """Extract Go import names."""
    results = []

    # import "package" or import "module/path"
    m = re.search(r'import\s+"([^"]+)"', line)
    if m:
        raw = m.group(1)
        name = _normalize_go_module(raw)
        if name and "/" in raw and not raw.startswith("internal"):
            results.append((name, line))
        return results

    # In import block: "module/path"
    m = re.match(r'^\s*"([^"]+)"', line)
    if m:
        raw = m.group(1)
        name = _normalize_go_module(raw)
        if name and "/" in raw and not raw.startswith("internal"):
            results.append((name, line))

    return results


def _normalize_go_module(raw: str) -> str:
    """Normalize Go module path to the module root."""
    # github.com/user/repo/subpkg -> github.com/user/repo
    parts = raw.split("/")
    if len(parts) >= 3 and "." in parts[0]:
        return "/".join(parts[:3])
    return raw


def _extract_ruby_imports(line: str) -> List[Tuple[str, str]]:
    """Extract Ruby require names."""
    results = []

    m = re.search(r"""require\s+(?:_relative\s+)?['"]([^'"]+)['"]""", line)
    if m:
        raw = m.group(1)
        # Normalize: 'active_record' -> 'activerecord', 'sinatra' -> 'sinatra'
        name = raw.split("/")[0].replace("-", "/").replace("_", "")
        results.append((name, line))

    return results


def _extract_java_imports(line: str) -> List[Tuple[str, str]]:
    """Extract Java import names."""
    results = []

    # Match: import com.foo.Bar; or import com.foo.*; or import static com.foo.Bar.method
    m = re.match(r'^import\s+(?:static\s+)?([a-zA-Z_][a-zA-Z0-9_.]*\.?)\*?;', line.strip())
    if not m:
        m = re.match(r'^import\s+(?:static\s+)?([a-zA-Z_][a-zA-Z0-9_.]*)', line)
    if m:
        raw = m.group(1).rstrip('.')
        # java.util.* -> skip (stdlib)
        if raw.startswith("java.") or raw.startswith("javax."):
            return results
        # org.apache.commons.lang3.StringUtils -> org.apache.commons:commons-lang3
        parts = raw.split(".")
        if len(parts) >= 2:
            # Keep the group:artifact form for matching
            results.append((raw, line))

    return results


def match_deps_to_imports(
    deps: List[Dependency],
    usages: List[Usage],
    raw_imports: Set[str],
    ecosystem: str,
) -> Tuple[List[str], List[str], List[str]]:
    """Match declared dependencies to actual imports.
    Returns (used_dep_names, unused_dep_names, unknown_import_names).
    """
    used = set()
    # Build a set of normalized dep names for matching
    dep_names = {d.name for d in deps}
    dep_names_lower = {d.name.lower() for d in deps}
    # Also build name variants for fuzzy matching
    dep_variants = {}
    for d in deps:
        variants = {d.name, d.name.lower()}
        # npm: @scope/pkg -> scope__pkg
        if d.name.startswith("@"):
            flat = d.name[1:].replace("/", "__").replace("-", "_")
            variants.add(flat)
        # pip: my-package -> my_package
        variants.add(d.name.replace("-", "_"))
        variants.add(d.name.replace("_", "-"))
        # ruby: activerecord vs active_record
        variants.add(d.name.replace("_", ""))
        # Known package-to-import name mappings (pip packages with different import names)
        if ecosystem == "pip":
            for pkg_import in KNOWN_IMPORT_NAMES.get(d.name, []):
                variants.add(pkg_import)
        # Go: strip version suffix for module matching (github.com/user/repo/v5 -> github.com/user/repo)
        if ecosystem == "go" and re.search(r'/v\d+$', d.name):
            variants.add(re.sub(r'/v\d+$', '', d.name))
        # Java: groupId:artifactId -> also match groupId as a prefix
        if ecosystem == "java" and ":" in d.name:
            group_id = d.name.split(":")[0]
            variants.add(group_id)
        dep_variants[d.name] = variants

    # Also collect bin/script names from package.json for npm
    bin_names = set()
    if ecosystem == "npm":
        bin_names = _get_npm_bin_names(deps[0].source_file if deps else "")

    # Match each import to a declared dep
    unknown = []
    for imp in raw_imports:
        imp_lower = imp.lower().replace("-", "_")
        matched = False
        for dep in deps:
            if imp in dep_variants[dep.name] or imp_lower in {v.lower() for v in dep_variants[dep.name]}:
                used.add(dep.name)
                matched = True
                break
            # Java: match groupId prefix from import path
            if ecosystem == "java" and ":" in dep.name:
                group_id = dep.name.split(":")[0]
                if imp.startswith(group_id) or imp.startswith(group_id + "."):
                    used.add(dep.name)
                    matched = True
                    break
        if not matched and imp in bin_names:
            # It's a CLI binary, not a code import
            for dep in deps:
                if dep.name in bin_names or imp == dep.name:
                    used.add(dep.name)
                    matched = True
                    break

    unused = [d.name for d in deps if d.name not in used]
    return list(used), unused, unknown


def _get_npm_bin_names(pkg_json_path: str) -> Set[str]:
    """Get binary names from package.json 'bin' field."""
    if not pkg_json_path or not os.path.isfile(pkg_json_path):
        return set()
    try:
        with open(pkg_json_path, "r", encoding="utf-8") as f:
            import json
            data = json.load(f)
        bins = data.get("bin", {})
        if isinstance(bins, str):
            return {os.path.basename(pkg_json_path).replace("package.json", "").strip("/") or "index"}
        return set(bins.keys()) if isinstance(bins, dict) else set()
    except (OSError, json.JSONDecodeError):
        return set()
