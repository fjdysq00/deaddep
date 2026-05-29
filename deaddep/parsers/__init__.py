"""Dependency file parsers — one per ecosystem."""
import json
import os
import re
from typing import List
from deaddep.models import Dependency


def detect_and_parse(project_path: str) -> List[tuple]:
    """Detect ecosystems and parse dependency files.
    Returns list of (ecosystem_name, dep_file_path, [Dependency, ...]).
    """
    results = []

    # Node.js
    pkg_json = os.path.join(project_path, "package.json")
    if os.path.isfile(pkg_json):
        deps = parse_package_json(pkg_json)
        if deps:
            results.append(("npm", "package.json", deps))

    # Python
    for req_file in ("requirements.txt", "requirements.in"):
        path = os.path.join(project_path, req_file)
        if os.path.isfile(path):
            deps = parse_requirements_txt(path)
            if deps:
                results.append(("pip", req_file, deps))
            break

    pyproject = os.path.join(project_path, "pyproject.toml")
    if os.path.isfile(pyproject):
        deps = parse_pyproject_toml(pyproject)
        if deps:
            results.append(("pip", "pyproject.toml", deps))

    # Go
    go_mod = os.path.join(project_path, "go.mod")
    if os.path.isfile(go_mod):
        deps = parse_go_mod(go_mod)
        if deps:
            results.append(("go", "go.mod", deps))

    # Ruby
    gemfile = os.path.join(project_path, "Gemfile")
    if os.path.isfile(gemfile):
        deps = parse_gemfile(gemfile)
        if deps:
            results.append(("ruby", "Gemfile", deps))

    # Java (Maven)
    pom_xml = os.path.join(project_path, "pom.xml")
    if os.path.isfile(pom_xml):
        deps = parse_pom_xml(pom_xml)
        if deps:
            results.append(("java", "pom.xml", deps))

    # Java (Gradle)
    build_gradle = os.path.join(project_path, "build.gradle")
    if os.path.isfile(build_gradle):
        deps = parse_build_gradle(build_gradle)
        if deps:
            results.append(("java", "build.gradle", deps))

    return results


def parse_package_json(path: str) -> List[Dependency]:
    """Parse package.json dependencies."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    deps = []
    for name, ver in data.get("dependencies", {}).items():
        deps.append(Dependency(name=name, version=ver, is_dev=False, source_file="package.json", ecosystem="npm"))
    for name, ver in data.get("devDependencies", {}).items():
        deps.append(Dependency(name=name, version=ver, is_dev=True, source_file="package.json", ecosystem="npm"))
    return deps


def parse_requirements_txt(path: str) -> List[Dependency]:
    """Parse requirements.txt / requirements.in."""
    deps = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or line.startswith("-"):
                    continue
                # Handle: package==1.0, package>=1.0, package[extra]==1.0, package
                match = re.match(r'^([a-zA-Z0-9_\-\.]+)(?:\[.*?\])?\s*(?:[>=<!~].*)?$', line)
                if match:
                    name = match.group(1).strip()
                    deps.append(Dependency(name=name, version=line[len(name):].strip() or "any",
                                           source_file=os.path.basename(path), ecosystem="pip"))
    except OSError:
        pass
    return deps


def parse_pyproject_toml(path: str) -> List[Dependency]:
    """Parse pyproject.toml dependencies (basic TOML parsing without toml lib)."""
    deps = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
    except OSError:
        return deps

    # Find [project.dependencies] section — values are strings like '"click>=8.0"'
    in_deps = False
    in_dev_deps = False
    for line in content.splitlines():
        stripped = line.strip()
        if stripped == "dependencies = [":
            in_deps = True
            in_dev_deps = False
            continue
        if "optional-dependencies" in stripped and "=" in stripped:
            in_dev_deps = True
            in_deps = False
            continue
        if stripped.startswith("["):
            in_deps = False
            in_dev_deps = False
            continue

        target = None
        if in_deps or in_dev_deps:
            match = re.match(r'"([a-zA-Z0-9_\-\.]+)(?:\[.*?\])?(?:[>=<!~].*)?"', stripped)
            if match:
                name = match.group(1)
                deps.append(Dependency(name=name, version=stripped.strip('",'),
                                       is_dev=in_dev_deps, source_file="pyproject.toml", ecosystem="pip"))
    return deps


def parse_go_mod(path: str) -> List[Dependency]:
    """Parse go.mod require block."""
    deps = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
    except OSError:
        return deps

    in_require = False
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("require") and "(" in stripped:
            in_require = True
            continue
        if in_require and stripped == ")":
            in_require = False
            continue
        if in_require and stripped:
            parts = stripped.split()
            if len(parts) >= 2 and not parts[0].startswith("//"):
                deps.append(Dependency(name=parts[0], version=parts[1],
                                       source_file="go.mod", ecosystem="go"))
    return deps


def parse_gemfile(path: str) -> List[Dependency]:
    """Parse Gemfile gem declarations."""
    deps = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                match = re.match(r"""^\s*gem\s+['"]([^'"]+)['"](?:\s*,\s*['"]([^'"]+)['"])?""", line)
                if match:
                    name = match.group(1)
                    ver = match.group(2) or "any"
                    # Skip groups like :test, :development for dev flag
                    is_dev = ":development" in line or ":test" in line
                    deps.append(Dependency(name=name, version=ver, is_dev=is_dev,
                                           source_file="Gemfile", ecosystem="ruby"))
    except OSError:
        pass
    return deps


def parse_pom_xml(path: str) -> List[Dependency]:
    """Parse pom.xml dependencies (basic XML parsing)."""
    deps = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
    except OSError:
        return deps

    # Find <dependency> blocks
    dep_pattern = re.compile(r'<dependency>\s*(.*?)\s*</dependency>', re.DOTALL)
    for match in dep_pattern.finditer(content):
        block = match.group(1)
        group = re.search(r'<groupId>([^<]+)</groupId>', block)
        artifact = re.search(r'<artifactId>([^<]+)</artifactId>', block)
        scope = re.search(r'<scope>([^<]+)</scope>', block)
        if group and artifact:
            name = f"{group.group(1)}:{artifact.group(1)}"
            is_dev = scope and scope.group(1) in ("test", "provided")
            deps.append(Dependency(name=name, version="any", is_dev=is_dev,
                                   source_file="pom.xml", ecosystem="java"))
    return deps


def parse_build_gradle(path: str) -> List[Dependency]:
    """Parse build.gradle dependency declarations."""
    deps = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                match = re.match(r"""^\s*(?:implementation|compile|api|testImplementation|compileOnly)\s+['"]([^'"]+)['"]""", line)
                if match:
                    coord = match.group(1)
                    parts = coord.split(":")
                    if len(parts) >= 2:
                        name = f"{parts[0]}:{parts[1]}"
                        is_dev = "test" in line.split()[0].lower() if line.split() else False
                        deps.append(Dependency(name=name, version=parts[2] if len(parts) > 2 else "any",
                                               is_dev=is_dev, source_file="build.gradle", ecosystem="java"))
    except OSError:
        pass
    return deps
