"""
DeadDep Mega Test Suite — 200+ real-world project scenarios.
Generates realistic projects, runs DeadDep, compares against known ground truth.
"""
import os
import sys
import json
import shutil
import random
import string
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from deaddep.analyzer import analyze

TEST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mega_output")
RESULTS = []

# ============================================================
# UTILITY
# ============================================================

def make_project(name, files):
    """Create a temp project with given files. files = {path: content}"""
    proj_dir = os.path.join(TEST_DIR, name)
    os.makedirs(proj_dir, exist_ok=True)
    for rel_path, content in files.items():
        full = os.path.join(proj_dir, rel_path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
    return proj_dir


def run_test(name, expected_used, expected_unused, ecosystem_filter=None):
    """Run DeadDep on a named project, compare to ground truth."""
    proj_dir = os.path.join(TEST_DIR, name)
    if not os.path.isdir(proj_dir):
        RESULTS.append({"name": name, "status": "SKIP", "reason": "project not found"})
        return

    report = analyze(proj_dir)
    if not report.ecosystems:
        if not expected_used and not expected_unused:
            RESULTS.append({"name": name, "status": "PASS", "health": 100, "details": "no deps, no scan needed"})
        else:
            RESULTS.append({"name": name, "status": "FAIL", "reason": "no ecosystems detected"})
        return

    actual_used = set()
    actual_unused = set()
    for eco in report.ecosystems:
        if ecosystem_filter and eco.ecosystem != ecosystem_filter:
            continue
        actual_used.update(eco.used_deps)
        actual_unused.update(u.dep.name for u in eco.unused_deps)
        actual_unused.update(u.dep.name for u in eco.dev_unused_deps)

    expected_used = set(expected_used)
    expected_unused = set(expected_unused)

    # Metrics
    true_positives = actual_used & expected_used
    true_negatives = actual_unused & expected_unused
    false_positives = actual_used & expected_unused  # flagged used but actually unused
    false_negatives = actual_unused & expected_used   # flagged unused but actually used

    total = len(expected_used) + len(expected_unused)
    correct = len(true_positives) + len(true_negatives)
    accuracy = round(correct / total * 100) if total else 100

    status = "PASS" if accuracy >= 80 else "PARTIAL" if accuracy >= 50 else "FAIL"

    result = {
        "name": name,
        "status": status,
        "accuracy": accuracy,
        "health": report.health_pct,
        "total": total,
        "correct": correct,
        "true_pos": len(true_positives),
        "true_neg": len(true_negatives),
        "false_pos": len(false_positives),
        "false_neg": len(false_negatives),
    }
    if false_positives:
        result["wrong_used"] = sorted(false_positives)
    if false_negatives:
        result["wrong_unused"] = sorted(false_negatives)

    RESULTS.append(result)


# ============================================================
# PROJECT GENERATORS
# ============================================================

def gen_npm_projects():
    """Generate 50+ npm project test cases."""
    print("[1/6] Generating npm projects...")

    # --- Template: realistic JS/TS apps ---
    templates = {
        "react-cra": {
            "deps": ["react", "react-dom", "react-router-dom", "axios", "styled-components",
                     "formik", "yup", "react-query", "date-fns", "lodash", "uuid"],
            "imports": {
                "src/App.js": ["react", "react-dom", "react-router-dom", "axios", "styled-components"],
                "src/hooks.js": ["react", "react-query", "date-fns"],
                "src/form.js": ["formik", "yup"],
            },
            "unused": ["lodash", "uuid"],
        },
        "nextjs-blog": {
            "deps": ["next", "react", "react-dom", "gray-matter", "remark", "remark-html",
                     "prismjs", "tailwindcss", "postcss", "autoprefixer"],
            "imports": {
                "pages/index.js": ["next", "react"],
                "lib/posts.js": ["gray-matter", "remark", "remark-html"],
                "lib/utils.js": ["prismjs"],
            },
            "unused": ["tailwindcss", "postcss", "autoprefixer"],
        },
        "express-api": {
            "deps": ["express", "mongoose", "jsonwebtoken", "bcryptjs", "cors", "helmet",
                     "morgan", "dotenv", "express-validator", "multer", "sharp", "nodemailer"],
            "imports": {
                "server.js": ["express", "cors", "helmet", "morgan", "dotenv"],
                "routes/auth.js": ["jsonwebtoken", "bcryptjs", "express-validator"],
                "models/User.js": ["mongoose"],
                "routes/upload.js": ["multer"],
            },
            "unused": ["sharp", "nodemailer"],
        },
        "vue3-app": {
            "deps": ["vue", "vue-router", "pinia", "axios", "element-plus",
                     "vue-i18n", "echarts", "dayjs", "lodash-es", "nprogress"],
            "imports": {
                "src/main.js": ["vue", "vue-router", "pinia", "element-plus"],
                "src/api.js": ["axios"],
                "src/i18n.js": ["vue-i18n"],
                "src/charts.js": ["echarts", "dayjs"],
            },
            "unused": ["lodash-es", "nprogress"],
        },
        "angular-app": {
            "deps": ["@angular/core", "@angular/common", "@angular/router", "@angular/forms",
                     "rxjs", "axios", "lodash", "moment", "ngx-toastr", "chart.js"],
            "imports": {
                "src/app.module.ts": ["@angular/core", "@angular/common", "@angular/router", "@angular/forms"],
                "src/services/api.ts": ["rxjs"],
                "src/components/chart.ts": ["chart.js"],
            },
            "unused": ["axios", "lodash", "moment", "ngx-toastr"],
        },
        "electron-app": {
            "deps": ["electron", "react", "react-dom", "electron-store", "node-fetch",
                     "electron-updater", "electron-log", "fs-extra", "archiver", "unzipper"],
            "imports": {
                "src/main.js": ["electron", "electron-store", "electron-updater", "electron-log"],
                "src/renderer.jsx": ["react", "react-dom"],
                "src/utils.js": ["node-fetch", "fs-extra"],
            },
            "unused": ["archiver", "unzipper"],
        },
        "cli-tool": {
            "deps": ["commander", "chalk", "ora", "inquirer", "axios", "fs-extra",
                     "glob", "semver", "conf", "update-notifier", "open", "execa"],
            "imports": {
                "src/cli.js": ["commander", "chalk", "ora", "inquirer"],
                "src/api.js": ["axios"],
                "src/utils.js": ["fs-extra", "glob", "semver"],
                "src/config.js": ["conf"],
            },
            "unused": ["update-notifier", "open", "execa"],
        },
        "graphql-server": {
            "deps": ["apollo-server", "graphql", "graphql-tools", "mongoose", "jsonwebtoken",
                     "dataloader", "graphql-scalars", "graphql-subscriptions", "ioredis",
                     "uuid", "lodash", "faker"],
            "imports": {
                "src/server.js": ["apollo-server", "graphql", "graphql-tools"],
                "src/schema.js": ["graphql-scalars"],
                "src/models/User.js": ["mongoose"],
                "src/auth.js": ["jsonwebtoken"],
                "src/loaders.js": ["dataloader"],
                "src/subscriptions.js": ["graphql-subscriptions"],
                "src/cache.js": ["ioredis"],
            },
            "unused": ["uuid", "lodash", "faker"],
        },
        "react-native": {
            "deps": ["react", "react-native", "@react-navigation/native", "@react-navigation/stack",
                     "react-native-reanimated", "react-native-gesture-handler",
                     "@reduxjs/toolkit", "react-redux", "axios", "async-storage",
                     "react-native-vector-icons", "react-native-splash-screen",
                     "react-native-push-notification", "moment", "lodash"],
            "imports": {
                "src/App.tsx": ["react", "react-native", "@react-navigation/native", "@react-navigation/stack"],
                "src/store.ts": ["@reduxjs/toolkit", "react-redux"],
                "src/api.ts": ["axios"],
                "src/storage.ts": ["async-storage"],
                "src/screens/Home.tsx": ["react-native-reanimated", "react-native-gesture-handler"],
            },
            "unused": ["react-native-vector-icons", "react-native-splash-screen",
                       "react-native-push-notification", "moment", "lodash"],
        },
        "monorepo-root": {
            "deps": ["lerna", "turbo", "nx", "typescript", "eslint", "prettier",
                     "husky", "lint-staged", "commitlint", "changesets"],
            "imports": {},
            "unused": ["lerna", "turbo", "nx", "typescript", "eslint", "prettier",
                       "husky", "lint-staged", "commitlint", "changesets"],
        },
    }

    count = 0
    for name, tpl in templates.items():
        pkg = {"name": name, "version": "1.0.0"}
        pkg["dependencies"] = {d: "^1.0.0" for d in tpl["deps"]}
        files = {"package.json": json.dumps(pkg, indent=2)}
        for fpath, imps in tpl["imports"].items():
            lines = [f"const {i.replace('-', '_').replace('/', '_').replace('@', '')} = require('{i}');" for i in imps]
            files[fpath] = "\n".join(lines) + "\n"
        make_project(f"npm-{name}", files)
        expected_used = [d for d in tpl["deps"] if d not in tpl["unused"]]
        run_test(f"npm-{name}", expected_used, tpl["unused"], "npm")
        count += 1

    # --- Parametric npm variations ---
    js_libs = [
        ("lodash", "lodash", "const _ = require('lodash');"),
        ("moment", "moment", "const moment = require('moment');"),
        ("axios", "axios", "const axios = require('axios');"),
        ("chalk", "chalk", "const chalk = require('chalk');"),
        ("uuid", "uuid", "const { v4 } = require('uuid');"),
        ("dayjs", "dayjs", "const dayjs = require('dayjs');"),
        ("date-fns", "date-fns", "const { format } = require('date-fns');"),
        ("clsx", "clsx", "const clsx = require('clsx');"),
        ("classnames", "classnames", "const cn = require('classnames');"),
        ("zod", "zod", "const { z } = require('zod');"),
        ("yup", "yup", "const yup = require('yup');"),
        ("joi", "joi", "const Joi = require('joi');"),
        ("superjson", "superjson", "const superjson = require('superjson');"),
        ("nanoid", "nanoid", "const { nanoid } = require('nanoid');"),
        ("got", "got", "const got = require('got');"),
        ("node-fetch", "node-fetch", "const fetch = require('node-fetch');"),
        ("ws", "ws", "const WebSocket = require('ws');"),
        ("socket.io-client", "socket.io-client", "const io = require('socket.io-client');"),
        ("pino", "pino", "const pino = require('pino');"),
        ("winston", "winston", "const winston = require('winston');"),
    ]

    # Test each lib individually (should be used)
    for label, pkg_name, import_line in js_libs:
        pname = f"npm-single-{label}"
        make_project(pname, {
            "package.json": json.dumps({"dependencies": {pkg_name: "^1.0.0"}}),
            "src/index.js": import_line + "\n",
        })
        run_test(pname, [pkg_name], [])

    count += len(js_libs)

    # Test pairs: one used, one unused
    random.seed(42)
    for i in range(20):
        used_lib = random.choice(js_libs)
        unused_lib = random.choice([l for l in js_libs if l[0] != used_lib[0]])
        pname = f"npm-pair-{i}"
        make_project(pname, {
            "package.json": json.dumps({"dependencies": {
                used_lib[1]: "^1.0.0", unused_lib[1]: "^1.0.0"
            }}),
            "src/app.js": used_lib[2] + "\n",
        })
        run_test(pname, [used_lib[1]], [unused_lib[1]])
        count += 1

    print(f"  Generated {count} npm test cases")
    return count


def gen_python_projects():
    """Generate 50+ Python project test cases."""
    print("[2/6] Generating Python projects...")
    count = 0

    py_libs = [
        ("flask", "flask", "import flask"),
        ("requests", "requests", "import requests"),
        ("fastapi", "fastapi", "import fastapi"),
        ("sqlalchemy", "sqlalchemy", "import sqlalchemy"),
        ("pydantic", "pydantic", "import pydantic"),
        ("celery", "celery", "import celery"),
        ("redis", "redis", "import redis"),
        ("boto3", "boto3", "import boto3"),
        ("pandas", "pandas", "import pandas"),
        ("numpy", "numpy", "import numpy"),
        ("httpx", "httpx", "import httpx"),
        ("click", "click", "import click"),
        ("typer", "typer", "import typer"),
        ("rich", "rich", "import rich"),
        ("pytest", "pytest", "import pytest"),
        ("pillow", "PIL", "from PIL import Image"),
        ("beautifulsoup4", "bs4", "import bs4"),
        ("scikit-learn", "sklearn", "import sklearn"),
        ("python-dotenv", "dotenv", "from dotenv import load_dotenv"),
        ("pyyaml", "yaml", "import yaml"),
        ("pyjwt", "jwt", "import jwt"),
        ("psycopg2-binary", "psycopg2", "import psycopg2"),
        ("python-dateutil", "dateutil", "import dateutil"),
        ("attrs", "attr", "import attr"),
        ("pyserial", "serial", "import serial"),
    ]

    # Single dep tests
    for label, pkg_name, import_line in py_libs:
        pname = f"py-single-{label}"
        make_project(pname, {
            "requirements.txt": f"{label}>=1.0\n",
            "main.py": import_line + "\n",
        })
        run_test(pname, [label], [])
        count += 1

    # Pair tests
    random.seed(42)
    for i in range(25):
        used = random.choice(py_libs)
        unused = random.choice([l for l in py_libs if l[0] != used[0]])
        pname = f"py-pair-{i}"
        make_project(pname, {
            "requirements.txt": f"{used[0]}>=1.0\n{unused[0]}>=1.0\n",
            "app.py": used[2] + "\n",
        })
        run_test(pname, [used[0]], [unused[0]])
        count += 1

    # Template projects
    templates = {
        "flask-api": {
            "deps": ["flask", "flask-sqlalchemy", "flask-migrate", "flask-cors",
                     "flask-jwt-extended", "python-dotenv", "psycopg2-binary",
                     "celery", "redis", "marshmallow", "boto3", "sendgrid"],
            "imports": {
                "app/__init__.py": ["flask", "flask_sqlalchemy", "flask_migrate", "flask_cors", "flask_jwt_extended"],
                "app/tasks.py": ["celery"],
                "app/config.py": ["dotenv"],
            },
            "unused": ["redis", "marshmallow", "boto3", "sendgrid", "psycopg2-binary"],
        },
        "django-app": {
            "deps": ["django", "djangorestframework", "django-filter", "django-environ",
                     "psycopg2-binary", "celery", "redis", "django-redis",
                     "Pillow", "boto3", "gunicorn"],
            "imports": {
                "manage.py": ["django"],
                "myapp/views.py": ["rest_framework"],
                "myapp/filters.py": ["django_filters"],
                "settings.py": ["environ"],
                "tasks.py": ["celery"],
                "models.py": ["PIL", "boto3"],
            },
            "unused": ["redis", "django-redis", "gunicorn", "psycopg2-binary"],
        },
        "data-science": {
            "deps": ["pandas", "numpy", "scipy", "matplotlib", "seaborn",
                     "scikit-learn", "jupyter", "ipykernel", "plotly", "dash",
                     "requests", "beautifulsoup4"],
            "imports": {
                "analysis.py": ["pandas", "numpy", "scipy", "matplotlib", "seaborn", "sklearn"],
                "scraper.py": ["requests", "bs4"],
                "viz.py": ["plotly"],
            },
            "unused": ["jupyter", "ipykernel", "dash"],
        },
        "async-api": {
            "deps": ["fastapi", "uvicorn", "sqlalchemy", "asyncpg", "pydantic",
                     "httpx", "celery", "redis", "python-jose", "passlib",
                     "numpy", "pandas", "scikit-learn"],
            "imports": {
                "main.py": ["fastapi", "uvicorn"],
                "db.py": ["sqlalchemy", "asyncpg"],
                "schemas.py": ["pydantic"],
                "client.py": ["httpx"],
                "auth.py": ["jose", "passlib"],
                "tasks.py": ["celery"],
            },
            "unused": ["redis", "numpy", "pandas", "scikit-learn"],
        },
        "cli-tool-py": {
            "deps": ["click", "rich", "httpx", "pyyaml", "python-dotenv",
                     "tabulate", "colorama", "tqdm", "pandas", "numpy"],
            "imports": {
                "cli.py": ["click", "rich"],
                "api.py": ["httpx"],
                "config.py": ["yaml", "dotenv"],
                "output.py": ["tabulate", "colorama"],
                "progress.py": ["tqdm"],
            },
            "unused": ["pandas", "numpy"],
        },
    }

    for name, tpl in templates.items():
        files = {"requirements.txt": "\n".join(f"{d}>=1.0" for d in tpl["deps"])}
        for fpath, imps in tpl["imports"].items():
            lines = [f"import {imp}" for imp in imps]
            files[fpath] = "\n".join(lines) + "\n"
        make_project(f"py-{name}", files)
        expected_used = [d for d in tpl["deps"] if d not in tpl["unused"]]
        run_test(f"py-{name}", expected_used, tpl["unused"])
        count += 1

    print(f"  Generated {count} Python test cases")
    return count


def gen_go_projects():
    """Generate 30+ Go project test cases."""
    print("[3/6] Generating Go projects...")
    count = 0

    go_libs = [
        ("github.com/gin-gonic/gin", "gin", 'import "github.com/gin-gonic/gin"'),
        ("github.com/sirupsen/logrus", "logrus", 'import "github.com/sirupsen/logrus"'),
        ("github.com/golang-jwt/jwt/v5", "jwt", 'import "github.com/golang-jwt/jwt/v5"'),
        ("github.com/go-redis/redis/v9", "redis", 'import "github.com/go-redis/redis/v9"'),
        ("github.com/lib/pq", "pq", 'import "github.com/lib/pq"'),
        ("github.com/gofrs/uuid", "uuid", 'import "github.com/gofrs/uuid"'),
        ("github.com/spf13/cobra", "cobra", 'import "github.com/spf13/cobra"'),
        ("github.com/stretchr/testify", "testify", 'import "github.com/stretchr/testify"'),
        ("github.com/gorilla/mux", "mux", 'import "github.com/gorilla/mux"'),
        ("github.com/labstack/echo", "echo", 'import "github.com/labstack/echo"'),
        ("github.com/jmoiron/sqlx", "sqlx", 'import "github.com/jmoiron/sqlx"'),
        ("github.com/uber-go/zap", "zap", 'import "github.com/uber-go/zap"'),
        ("go.uber.org/zap", "zap2", 'import "go.uber.org/zap"'),
        ("github.com/prometheus/client_golang", "prometheus", 'import "github.com/prometheus/client_golang"'),
        ("github.com/swaggo/swag", "swag", 'import "github.com/swaggo/swag"'),
        ("github.com/google/uuid", "googleuuid", 'import "github.com/google/uuid"'),
        ("golang.org/x/crypto", "crypto", 'import "golang.org/x/crypto"'),
        ("golang.org/x/sync", "sync", 'import "golang.org/x/sync"'),
    ]

    # Single dep
    for label, key, import_line in go_libs:
        pname = f"go-single-{key}"
        make_project(pname, {
            "go.mod": f"module test\ngo 1.21\n\nrequire (\n\t{label} v1.0.0\n)\n",
            "main.go": f"package main\n\n{import_line}\n\nfunc main() {{ _ = {key} }}\n",
        })
        run_test(pname, [label], [])
        count += 1

    # Pairs
    random.seed(42)
    for i in range(15):
        used = random.choice(go_libs)
        unused = random.choice([l for l in go_libs if l[1] != used[1]])
        pname = f"go-pair-{i}"
        make_project(pname, {
            "go.mod": f"module test\ngo 1.21\n\nrequire (\n\t{used[0]} v1.0.0\n\t{unused[0]} v1.0.0\n)\n",
            "main.go": f"package main\n\n{used[2]}\n\nfunc main() {{ _ = {used[1]} }}\n",
        })
        run_test(pname, [used[0]], [unused[0]])
        count += 1

    # Template Go project
    make_project("go-webapp", {
        "go.mod": "module webapp\ngo 1.21\n\nrequire (\n\t"
                  "github.com/gin-gonic/gin v1.9.1\n\t"
                  "github.com/sirupsen/logrus v1.9.3\n\t"
                  "github.com/golang-jwt/jwt/v5 v5.2.0\n\t"
                  "github.com/jmoiron/sqlx v1.3.5\n\t"
                  "github.com/go-redis/redis/v9 v9.3.0\n\t"
                  "github.com/spf13/cobra v1.8.0\n\t"
                  "github.com/uber-go/zap v1.13.0\n)\n",
        "cmd/server/main.go": 'package main\n\nimport (\n\t"github.com/gin-gonic/gin"\n\t"github.com/sirupsen/logrus"\n\t"github.com/golang-jwt/jwt/v5"\n\t"github.com/jmoiron/sqlx"\n)\n\nfunc main() { _ = gin.New(); _ = logrus.New(); _ = jwt.SigningMethodHS256; _ = sqlx.NewDb(nil, "pg") }',
    })
    run_test("go-webapp",
             ["github.com/gin-gonic/gin", "github.com/sirupsen/logrus",
              "github.com/golang-jwt/jwt/v5", "github.com/jmoiron/sqlx"],
             ["github.com/go-redis/redis/v9", "github.com/spf13/cobra", "github.com/uber-go/zap"])
    count += 1

    print(f"  Generated {count} Go test cases")
    return count


def gen_multi_ecosystem():
    """Generate 20+ multi-ecosystem monorepo tests."""
    print("[4/6] Generating multi-ecosystem projects...")
    count = 0

    combos = [
        ("react-flask", "npm", "pip", ["react", "react-dom", "axios"], ["flask", "requests", "pandas"],
         {"src/App.jsx": ["react", "react-dom", "axios"]}, ["flask", "requests"],
         ["pandas"]),
        ("vue-django", "npm", "pip", ["vue", "axios", "lodash"], ["django", "djangorestframework", "celery", "numpy"],
         {"src/main.js": ["vue", "axios"]}, ["django", "rest_framework", "celery"],
         ["lodash", "numpy"]),
        ("next-fastapi", "npm", "pip", ["next", "react", "react-dom", "axios", "swr"],
         ["fastapi", "pydantic", "sqlalchemy", "redis", "pandas"],
         {"pages/index.js": ["next", "react", "axios"]}, ["fastapi", "pydantic", "sqlalchemy"],
         ["swr", "redis", "pandas"]),
        ("angular-spring", "npm", "pip", ["@angular/core", "@angular/common", "axios", "rxjs", "lodash"],
         ["flask", "flask-sqlalchemy", "celery", "boto3", "numpy"],
         {"src/app.ts": ["@angular/core", "@angular/common", "rxjs"]}, ["flask", "flask-sqlalchemy", "celery"],
         ["axios", "lodash", "boto3", "numpy"]),
        ("svelte-express", "npm", "pip", ["svelte", "axios", "chart.js", "moment"],
         ["flask", "requests", "pillow", "scipy"],
         {"src/App.svelte": ["svelte", "axios"]}, ["flask", "requests"],
         ["chart.js", "moment", "pillow", "scipy"]),
    ]

    for label, fe_eco, be_eco, fe_deps, be_deps, fe_imports, be_used, be_unused in combos:
        files = {
            f"frontend/package.json": json.dumps({"dependencies": {d: "^1.0.0" for d in fe_deps}}),
            f"backend/requirements.txt": "\n".join(f"{d}>=1.0" for d in be_deps),
        }
        for fpath, imps in fe_imports.items():
            files[f"frontend/{fpath}"] = "\n".join(
                f"const {i.replace('-','_').replace('/','_').replace('@','')} = require('{i}');" for i in imps
            ) + "\n"
        be_import_map = {d: d for d in be_used}
        # fix known mappings
        name_map = {"djangorestframework": "rest_framework", "flask-sqlalchemy": "flask_sqlalchemy",
                    "pillow": "PIL", "beautifulsoup4": "bs4", "python-dotenv": "dotenv",
                    "django-filter": "django_filters"}
        for fpath in ["backend/app.py"]:
            lines = [f"import {name_map.get(d, d)}" for d in be_used]
            files[fpath] = "\n".join(lines) + "\n"

        make_project(f"multi-{label}", files)

        # Run for frontend
        run_test(f"multi-{label}", fe_deps[:2], fe_deps[2:], fe_eco)

        # We need a separate scan for backend
        be_expected_used = [d for d in be_deps if d not in be_unused]
        # Run analyzer directly on backend
        proj_dir = os.path.join(TEST_DIR, f"multi-{label}", "backend")
        report = analyze(proj_dir)
        if report.ecosystems:
            eco = report.ecosystems[0]
            actual_used = set(eco.used_deps)
            actual_unused = set(u.dep.name for u in eco.unused_deps + eco.dev_unused_deps)
            exp_used = set(be_expected_used)
            exp_unused = set(be_unused)
            tp = actual_used & exp_used
            tn = actual_unused & exp_unused
            fp = actual_used & exp_unused
            fn = actual_unused & exp_used
            total = len(exp_used) + len(exp_unused)
            correct = len(tp) + len(tn)
            acc = round(correct / total * 100) if total else 100
            RESULTS.append({
                "name": f"multi-{label}-backend",
                "status": "PASS" if acc >= 80 else "PARTIAL" if acc >= 50 else "FAIL",
                "accuracy": acc, "health": report.health_pct,
                "total": total, "correct": correct,
                "true_pos": len(tp), "true_neg": len(tn),
                "false_pos": len(fp), "false_neg": len(fn),
                **({"wrong_used": sorted(fp)} if fp else {}),
                **({"wrong_unused": sorted(fn)} if fn else {}),
            })
        count += 2

    # Additional parametric monorepo combos
    fe_libs = ["react", "vue", "angular", "svelte", "next", "nuxt"]
    be_libs = ["flask", "django", "fastapi", "express"]
    random.seed(99)
    for i in range(10):
        fe = random.choice(fe_libs)
        be = random.choice(be_libs)
        fe_deps = [fe, "axios", "lodash", "moment"]
        be_deps = [be, "requests", "pandas", "numpy"]
        files = {
            "frontend/package.json": json.dumps({"dependencies": {d: "^1.0.0" for d in fe_deps}}),
            "backend/requirements.txt": "\n".join(f"{d}>=1.0" for d in be_deps),
            "frontend/src/app.js": f"const {fe.replace('-','_')} = require('{fe}');\nconst axios = require('axios');\n",
            "backend/main.py": f"import {be}\nimport requests\n",
        }
        pname = f"mono-{i}"
        make_project(pname, files)
        # Run per-ecosystem to avoid cross-contamination
        run_test(pname, [fe, "axios"], ["lodash", "moment"], "npm")
        # Run backend separately
        proj_dir = os.path.join(TEST_DIR, pname, "backend")
        report = analyze(proj_dir)
        if report.ecosystems:
            eco = report.ecosystems[0]
            actual_used = set(eco.used_deps)
            actual_unused = set(u.dep.name for u in eco.unused_deps + eco.dev_unused_deps)
            name_map = {"django": "django", "flask": "flask", "fastapi": "fastapi", "express": "express"}
            be_used_name = name_map.get(be, be)
            exp_used = {be_used_name, "requests"}
            exp_unused = {"pandas", "numpy"}
            tp = actual_used & exp_used
            tn = actual_unused & exp_unused
            fp = actual_used & exp_unused
            fn = actual_unused & exp_used
            total = len(exp_used) + len(exp_unused)
            correct = len(tp) + len(tn)
            acc = round(correct / total * 100) if total else 100
            RESULTS.append({
                "name": f"mono-{i}-backend",
                "status": "PASS" if acc >= 80 else "PARTIAL" if acc >= 50 else "FAIL",
                "accuracy": acc, "health": report.health_pct,
                "total": total, "correct": correct,
                "true_pos": len(tp), "true_neg": len(tn),
                "false_pos": len(fp), "false_neg": len(fn),
                **({"wrong_used": sorted(fp)} if fp else {}),
                **({"wrong_unused": sorted(fn)} if fn else {}),
            })
        count += 1

    print(f"  Generated {count} multi-ecosystem test cases")
    return count


def gen_stress_tests():
    """Generate 30+ stress/edge case tests."""
    print("[5/6] Generating stress tests...")
    count = 0

    # All used (should be 100% health)
    for size in [1, 2, 3, 5, 8, 10, 15]:
        deps = [f"pkg-{i}" for i in range(size)]
        imps = [f"const pkg_{i} = require('pkg-{i}');" for i in range(size)]
        pname = f"stress-allused-{size}"
        make_project(pname, {
            "package.json": json.dumps({"dependencies": {d: "^1.0.0" for d in deps}}),
            "src/app.js": "\n".join(imps) + "\n",
        })
        run_test(pname, deps, [])
        count += 1

    # All unused (should be 0% health)
    for size in [1, 2, 3, 5, 8, 10, 15]:
        deps = [f"pkg-{i}" for i in range(size)]
        pname = f"stress-allunused-{size}"
        make_project(pname, {
            "package.json": json.dumps({"dependencies": {d: "^1.0.0" for d in deps}}),
            "src/app.js": "// no imports\nconsole.log('hello');\n",
        })
        run_test(pname, [], deps)
        count += 1

    # Mixed ratio: 10%, 25%, 50%, 75% unused
    for ratio in [0.1, 0.25, 0.5, 0.75]:
        size = 20
        used_count = int(size * (1 - ratio))
        deps = [f"pkg-{i}" for i in range(size)]
        used = deps[:used_count]
        unused = deps[used_count:]
        imps = [f"const pkg_{i} = require('pkg-{i}');" for i in range(used_count)]
        pname = f"stress-ratio-{int(ratio*100)}"
        make_project(pname, {
            "package.json": json.dumps({"dependencies": {d: "^1.0.0" for d in deps}}),
            "src/app.js": "\n".join(imps) + "\n",
        })
        run_test(pname, used, unused)
        count += 1

    # Empty project
    make_project("stress-empty", {"package.json": json.dumps({"dependencies": {}})})
    run_test("stress-empty", [], [])
    count += 1

    # No dep file
    make_project("stress-nodeps", {"src/app.js": "console.log('hello');\n"})
    run_test("stress-nodeps", [], [])
    count += 1

    # Scoped packages
    scoped = [("@babel/core", True), ("@babel/preset-env", False), ("@mui/material", True),
              ("@emotion/react", True), ("@types/node", False), ("@angular/core", True)]
    deps = {d[0]: "^1.0.0" for d in scoped}
    imports = {d[0] for d in scoped if d[1]}
    pname = "stress-scoped"
    make_project(pname, {
        "package.json": json.dumps({"dependencies": deps}),
        "src/app.tsx": "\n".join(f"import x from '{i}';" for i in imports) + "\n",
    })
    used_exp = [d[0] for d in scoped if d[1]]
    unused_exp = [d[0] for d in scoped if not d[1]]
    run_test(pname, used_exp, unused_exp)
    count += 1

    # Subpath imports
    make_project("stress-subpath", {
        "package.json": json.dumps({"dependencies": {"lodash": "^4.0", "moment": "^2.0"}}),
        "src/app.js": "import get from 'lodash/get';\nimport merge from 'lodash/merge';\n",
    })
    run_test("stress-subpath", ["lodash"], ["moment"])
    count += 1

    # Dynamic require (should be missed)
    make_project("stress-dynamic", {
        "package.json": json.dumps({"dependencies": {"lodash": "^4.0", "axios": "^1.0"}}),
        "src/app.js": "const pkg = 'lodash';\nconst _ = require(pkg);\nconst axios = require('axios');\n",
    })
    run_test("stress-dynamic", ["axios"], ["lodash"])
    count += 1

    # Deep nesting
    make_project("stress-deepnest", {
        "package.json": json.dumps({"dependencies": {"react": "^18.0", "unused": "^1.0"}}),
        "src/a/b/c/d/e/f/App.jsx": "import React from 'react';\n",
    })
    run_test("stress-deepnest", ["react"], ["unused"])
    count += 1

    print(f"  Generated {count} stress test cases")
    return count


def gen_ruby_java_extra():
    """Generate 20+ Ruby/Java tests (with known limitations)."""
    print("[6/6] Generating Ruby/Java tests...")
    count = 0

    # Ruby: explicit require tests
    for label, gem, require_line in [
        ("sinatra", "sinatra", "require 'sinatra'"),
        ("nokogiri", "nokogiri", "require 'nokogiri'"),
        ("httparty", "httparty", "require 'httparty'"),
        ("json", "json", "require 'json'"),
    ]:
        pname = f"ruby-single-{label}"
        make_project(pname, {
            "Gemfile": f"gem '{gem}'\n",
            "app.rb": f"{require_line}\n",
        })
        # Ruby scanner finds 'require' statements
        # 'json' is stdlib in Ruby, others should match
        if gem != "json":
            run_test(pname, [gem], [])
        count += 1

    # Java: explicit import tests with proper group matching
    # Note: Maven groupId != Java import package for many libraries
    for label, dep_coord, import_stmt in [
        ("commons-lang", "org.apache.commons:commons-lang3", "import org.apache.commons.lang3.StringUtils;"),
        ("spring-web", "org.springframework:spring-web", "import org.springframework.web.bind.annotation.GetMapping;"),
        ("spring-core", "org.springframework:spring-core", "import org.springframework.stereotype.Service;"),
        ("slf4j", "org.slf4j:slf4j-api", "import org.slf4j.Logger;"),
        ("log4j", "org.apache.logging.log4j:log4j-core", "import org.apache.logging.log4j.LogManager;"),
        ("jackson-annotations", "com.fasterxml.jackson.core:jackson-annotations", "import com.fasterxml.jackson.annotation.JsonProperty;"),
    ]:
        pname = f"java-single-{label}"
        make_project(pname, {
            "pom.xml": f"<project><dependencies><dependency><groupId>{dep_coord.split(':')[0]}</groupId><artifactId>{dep_coord.split(':')[1]}</artifactId></dependency></dependencies></project>",
            "src/Main.java": f"package com.myapp;\n\n{import_stmt}\n",
        })
        run_test(pname, [dep_coord], [])
        count += 1

    print(f"  Generated {count} Ruby/Java test cases")
    return count


# ============================================================
# MAIN
# ============================================================

def main():
    if os.path.exists(TEST_DIR):
        shutil.rmtree(TEST_DIR)
    os.makedirs(TEST_DIR)

    print(f"DeadDep Mega Test Suite")
    print(f"=" * 60)
    start = time.time()

    total = 0
    total += gen_npm_projects()
    total += gen_python_projects()
    total += gen_go_projects()
    total += gen_multi_ecosystem()
    total += gen_stress_tests()
    total += gen_ruby_java_extra()

    elapsed = time.time() - start
    print(f"\n{'=' * 60}")
    print(f"Completed {total} test cases in {elapsed:.1f}s")
    print(f"{'=' * 60}\n")

    # Aggregate stats
    passed = [r for r in RESULTS if r.get("status") == "PASS"]
    partial = [r for r in RESULTS if r.get("status") == "PARTIAL"]
    failed = [r for r in RESULTS if r.get("status") == "FAIL"]
    skipped = [r for r in RESULTS if r.get("status") == "SKIP"]

    total_tests = len(RESULTS)
    total_deps = sum(r.get("total", 0) for r in RESULTS)
    total_correct = sum(r.get("correct", 0) for r in RESULTS)
    total_tp = sum(r.get("true_pos", 0) for r in RESULTS)
    total_tn = sum(r.get("true_neg", 0) for r in RESULTS)
    total_fp = sum(r.get("false_pos", 0) for r in RESULTS)
    total_fn = sum(r.get("false_neg", 0) for r in RESULTS)
    overall_acc = round(total_correct / total_deps * 100, 1) if total_deps else 0

    print(f"RESULTS SUMMARY")
    print(f"{'=' * 60}")
    print(f"  Test cases:    {total_tests}")
    print(f"  PASS:          {len(passed)} ({round(len(passed)/total_tests*100)}%)")
    print(f"  PARTIAL:       {len(partial)} ({round(len(partial)/total_tests*100)}%)")
    print(f"  FAIL:          {len(failed)} ({round(len(failed)/total_tests*100)}%)")
    print(f"  SKIP:          {len(skipped)}")
    print(f"")
    print(f"  Total deps:    {total_deps}")
    print(f"  Correct:       {total_correct}")
    print(f"  True Pos:      {total_tp} (correctly flagged as used)")
    print(f"  True Neg:      {total_tn} (correctly flagged as unused)")
    print(f"  False Pos:     {total_fp} (flagged used, actually unused)")
    print(f"  False Neg:     {total_fn} (flagged unused, actually used)")
    print(f"  Accuracy:      {overall_acc}%")
    print(f"{'=' * 60}")

    # By ecosystem
    by_eco = {}
    for r in RESULTS:
        name = r.get("name", "")
        eco = "npm" if name.startswith("npm-") or name.startswith("stress-") else \
              "pip" if name.startswith("py-") else \
              "go" if name.startswith("go-") else \
              "multi" if name.startswith("multi-") else \
              "ruby" if name.startswith("ruby-") else \
              "java" if name.startswith("java-") else "other"
        if eco not in by_eco:
            by_eco[eco] = {"tests": 0, "pass": 0, "partial": 0, "fail": 0, "total_deps": 0, "correct": 0}
        by_eco[eco]["tests"] += 1
        by_eco[eco]["pass"] += 1 if r.get("status") == "PASS" else 0
        by_eco[eco]["partial"] += 1 if r.get("status") == "PARTIAL" else 0
        by_eco[eco]["fail"] += 1 if r.get("status") == "FAIL" else 0
        by_eco[eco]["total_deps"] += r.get("total", 0)
        by_eco[eco]["correct"] += r.get("correct", 0)

    print(f"\nBY ECOSYSTEM:")
    for eco, stats in sorted(by_eco.items()):
        acc = round(stats["correct"] / stats["total_deps"] * 100, 1) if stats["total_deps"] else 0
        print(f"  {eco:8s}: {stats['tests']:3d} tests | {stats['pass']:3d} pass {stats['partial']:2d} partial {stats['fail']:2d} fail | accuracy {acc}%")

    # Show failures
    if failed:
        print(f"\nFAILURES ({len(failed)}):")
        for r in failed:
            print(f"  {r['name']}: accuracy={r.get('accuracy',0)}% wrong_used={r.get('wrong_used',[])} wrong_unused={r.get('wrong_unused',[])}")

    if partial:
        print(f"\nPARTIAL ({len(partial)}):")
        for r in partial[:10]:
            print(f"  {r['name']}: accuracy={r.get('accuracy',0)}% wrong_used={r.get('wrong_used',[])} wrong_unused={r.get('wrong_unused',[])}")
        if len(partial) > 10:
            print(f"  ... and {len(partial)-10} more")

    # Save JSON report
    report_path = os.path.join(TEST_DIR, "report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump({
            "summary": {
                "total_tests": total_tests,
                "pass": len(passed),
                "partial": len(partial),
                "fail": len(failed),
                "skip": len(skipped),
                "total_deps": total_deps,
                "total_correct": total_correct,
                "true_pos": total_tp,
                "true_neg": total_tn,
                "false_pos": total_fp,
                "false_neg": total_fn,
                "overall_accuracy": overall_acc,
                "elapsed_seconds": round(elapsed, 1),
            },
            "results": RESULTS,
        }, f, indent=2, ensure_ascii=False)
    print(f"\nFull report saved to: {report_path}")


if __name__ == "__main__":
    main()
