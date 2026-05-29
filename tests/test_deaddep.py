"""Tests for DeadDep."""
import json
import os
import pytest


@pytest.fixture
def project(tmp_path):
    return str(tmp_path)


class TestNpmParser:
    def test_parse_package_json(self, project):
        with open(os.path.join(project, "package.json"), "w") as f:
            json.dump({
                "dependencies": {"express": "^4.18.0", "lodash": "^4.17.0"},
                "devDependencies": {"jest": "^29.0.0"}
            }, f)

        from deaddep.parsers import detect_and_parse
        results = detect_and_parse(project)
        assert len(results) == 1
        eco, depfile, deps = results[0]
        assert eco == "npm"
        assert len(deps) == 3
        assert any(d.name == "express" and not d.is_dev for d in deps)
        assert any(d.name == "jest" and d.is_dev for d in deps)


class TestPythonParser:
    def test_parse_requirements(self, project):
        with open(os.path.join(project, "requirements.txt"), "w") as f:
            f.write("flask>=2.0\nrequests==2.28.0\n# comment\n-e git+...\n")

        from deaddep.parsers import detect_and_parse
        results = detect_and_parse(project)
        assert len(results) == 1
        eco, _, deps = results[0]
        assert eco == "pip"
        assert len(deps) == 2
        assert any(d.name == "flask" for d in deps)
        assert any(d.name == "requests" for d in deps)


class TestGoParser:
    def test_parse_go_mod(self, project):
        content = """module example.com/myapp

go 1.21

require (
    github.com/gin-gonic/gin v1.9.1
    github.com/sirupsen/logrus v1.9.3
    // indirect
    golang.org/x/net v0.15.0
)
"""
        with open(os.path.join(project, "go.mod"), "w") as f:
            f.write(content)

        from deaddep.parsers import detect_and_parse
        results = detect_and_parse(project)
        assert len(results) == 1
        eco, _, deps = results[0]
        assert eco == "go"
        assert len(deps) == 3


class TestJsScanner:
    def test_detects_imports(self, project):
        # Set up package.json
        with open(os.path.join(project, "package.json"), "w") as f:
            json.dump({"dependencies": {"express": "^4.0", "lodash": "^4.0", "moment": "^2.0"}}, f)

        # Create source files
        os.makedirs(os.path.join(project, "src"))
        with open(os.path.join(project, "src", "app.js"), "w") as f:
            f.write("const express = require('express');\n")
            f.write("import _ from 'lodash';\n")
            f.write("const fs = require('fs');\n")  # built-in, not a dep

        from deaddep.analyzer import analyze
        report = analyze(project)
        assert len(report.ecosystems) == 1
        eco = report.ecosystems[0]
        assert "express" in eco.used_deps
        assert "lodash" in eco.used_deps
        assert "moment" in [u.dep.name for u in eco.unused_deps]


class TestPyScanner:
    def test_detects_imports(self, project):
        with open(os.path.join(project, "requirements.txt"), "w") as f:
            f.write("flask>=2.0\nrequests>=2.0\npandas>=1.0\n")

        with open(os.path.join(project, "main.py"), "w") as f:
            f.write("import flask\nimport requests\nimport os\n")

        from deaddep.analyzer import analyze
        report = analyze(project)
        eco = report.ecosystems[0]
        assert "flask" in eco.used_deps
        assert "requests" in eco.used_deps
        assert "pandas" in [u.dep.name for u in eco.unused_deps]


class TestMultiEcosystem:
    def test_both_npm_and_python(self, project):
        with open(os.path.join(project, "package.json"), "w") as f:
            json.dump({"dependencies": {"react": "^18.0"}}, f)
        with open(os.path.join(project, "requirements.txt"), "w") as f:
            f.write("django>=4.0\n")

        with open(os.path.join(project, "index.js"), "w") as f:
            f.write("import React from 'react';\n")
        with open(os.path.join(project, "app.py"), "w") as f:
            f.write("import django\n")

        from deaddep.analyzer import analyze
        report = analyze(project)
        assert len(report.ecosystems) == 2
        assert report.total_unused == 0
        assert report.health_pct == 100


class TestCleanProject:
    def test_no_deps(self, project):
        with open(os.path.join(project, "main.py"), "w") as f:
            f.write("print('hello')\n")

        from deaddep.analyzer import analyze
        report = analyze(project)
        assert report.total_declared == 0
        assert report.health_pct == 100


class TestReport:
    def test_html_output(self, project):
        with open(os.path.join(project, "package.json"), "w") as f:
            json.dump({"dependencies": {"lodash": "^4.0"}}, f)
        with open(os.path.join(project, "app.js"), "w") as f:
            f.write("// no imports\n")

        from deaddep.analyzer import analyze
        from deaddep.report import generate_html
        report = analyze(project)
        out = os.path.join(project, "report.html")
        path = generate_html(report, out)
        assert os.path.isfile(path)
        with open(path) as f:
            assert "DeadDep" in f.read()
