"""Core analysis engine."""
import os
from typing import List
from deaddep.models import Dependency, Usage, UnusedResult, EcosystemReport, ProjectReport
from deaddep.parsers import detect_and_parse
from deaddep.scanners import scan_source_files, match_deps_to_imports


def analyze(project_path: str) -> ProjectReport:
    """Analyze a project for unused dependencies."""
    project_path = os.path.abspath(project_path)
    report = ProjectReport(project_path=project_path)

    ecosystems = detect_and_parse(project_path)
    if not ecosystems:
        return report

    for eco_name, dep_file, deps in ecosystems:
        eco_report = EcosystemReport(
            ecosystem=eco_name,
            dep_file=dep_file,
            total_deps=len(deps),
        )

        # Scan source files for actual imports
        usages, raw_imports = scan_source_files(project_path, eco_name)

        # Match
        used, unused, unknown = match_deps_to_imports(deps, usages, raw_imports, eco_name)

        eco_report.used_count = len(used)
        eco_report.used_deps = used
        eco_report.unused_count = len([n for n in unused if not _is_dev_dep(n, deps)])
        eco_report.dev_unused_count = len([n for n in unused if _is_dev_dep(n, deps)])

        for dep in deps:
            if dep.name in unused:
                is_dev = dep.is_dev
                reason = _explain_unused(dep, usages, eco_name)
                target = eco_report.dev_unused_deps if is_dev else eco_report.unused_deps
                target.append(UnusedResult(dep=dep, reason=reason))

        report.ecosystems.append(eco_report)

    return report


def _is_dev_dep(name: str, deps: List[Dependency]) -> bool:
    for d in deps:
        if d.name == name:
            return d.is_dev
    return False


def _explain_unused(dep: Dependency, usages: List[Usage], ecosystem: str) -> str:
    """Generate explanation for why a dep is unused."""
    related = [u for u in usages if _names_related(dep.name, u.dep_name)]
    if related:
        return f"Imported in {related[0].file_path}:{related[0].line_number} but matched to a different dep"
    return "No imports found in source code"


def _names_related(dep_name: str, import_name: str) -> bool:
    """Check if a dep name and import name are related but not matched."""
    d = dep_name.lower().replace("-", "").replace("_", "")
    i = import_name.lower().replace("-", "").replace("_", "")
    return d in i or i in d
