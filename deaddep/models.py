"""Data models."""
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Dependency:
    name: str
    version: str
    is_dev: bool = False
    is_optional: bool = False
    source_file: str = ""
    ecosystem: str = ""  # npm, pip, go, ruby, java


@dataclass
class Usage:
    dep_name: str
    file_path: str
    line_number: int
    import_statement: str = ""


@dataclass
class UnusedResult:
    dep: Dependency
    reason: str = "No imports found in source code"
    potential_savings: str = ""  # e.g. "2.3 MB" if node_modules size known


@dataclass
class EcosystemReport:
    ecosystem: str
    dep_file: str
    total_deps: int = 0
    used_count: int = 0
    unused_count: int = 0
    dev_unused_count: int = 0
    used_deps: List[str] = field(default_factory=list)
    unused_deps: List[UnusedResult] = field(default_factory=list)
    dev_unused_deps: List[UnusedResult] = field(default_factory=list)
    unknown_imports: List[str] = field(default_factory=list)  # imports not in dep list
    scan_errors: List[str] = field(default_factory=list)


@dataclass
class ProjectReport:
    project_path: str
    ecosystems: List[EcosystemReport] = field(default_factory=list)

    @property
    def total_declared(self) -> int:
        return sum(r.total_deps for r in self.ecosystems)

    @property
    def total_unused(self) -> int:
        return sum(r.unused_count for r in self.ecosystems)

    @property
    def total_used(self) -> int:
        return sum(r.used_count for r in self.ecosystems)

    @property
    def health_pct(self) -> int:
        t = self.total_declared
        if t == 0:
            return 100
        return round(self.total_used / t * 100)
