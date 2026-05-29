"""DeadDep CLI."""
import os
import sys

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich import box

from deaddep import __version__

console = Console()


@click.group()
@click.version_option(version=__version__, prog_name="deaddep")
def main():
    """DeadDep — detect unused dependencies across languages.

    Scans your project's dependency files and source code to find
    packages you declared but never actually import.
    """
    pass


@main.command()
@click.argument("path", default=".", type=click.Path(exists=True))
@click.option("--json", "output_json", is_flag=True, help="Output as JSON")
@click.option("--html", "output_html", is_flag=True, help="Generate HTML report")
@click.option("-o", "--output", default=None, help="Output file path")
@click.option("--include-dev", is_flag=True, help="Also report unused devDependencies")
def scan(path, output_json, output_html, output, include_dev):
    """Scan a project for unused dependencies."""
    from deaddep.analyzer import analyze
    from deaddep.report import generate_html

    path = os.path.abspath(path)

    console.print()
    console.print(Panel(
        f"[bold white]DeadDep[/] v{__version__}\n"
        f"Scanning: [cyan]{path}[/]",
        title="[bold blue]Unused Dependency Detection[/]",
        border_style="blue",
        padding=(1, 2),
    ))

    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
                  console=console, transient=True) as progress:
        progress.add_task("Scanning dependencies and source code...", total=None)
        report = analyze(path)

    if not report.ecosystems:
        console.print("\n[yellow]No dependency files found.[/]")
        console.print("[dim]Supported: package.json, requirements.txt, pyproject.toml, go.mod, Gemfile, pom.xml, build.gradle[/]\n")
        return

    if output_json:
        _print_json(report, output)
        return

    if output_html:
        html_path = generate_html(report, output)
        console.print(f"\n[green]HTML report:[/] {html_path}\n")
        return

    _print_terminal(report, include_dev)


def _print_json(report, output_path=None):
    import json
    data = {
        "project": os.path.basename(report.project_path),
        "health_pct": report.health_pct,
        "total_declared": report.total_declared,
        "total_used": report.total_used,
        "total_unused": report.total_unused,
        "ecosystems": [],
    }
    for eco in report.ecosystems:
        eco_data = {
            "ecosystem": eco.ecosystem,
            "file": eco.dep_file,
            "total": eco.total_deps,
            "used": eco.used_count,
            "unused": [
                {"name": ur.dep.name, "version": ur.dep.version,
                 "is_dev": ur.dep.is_dev, "reason": ur.reason}
                for ur in eco.unused_deps + eco.dev_unused_deps
            ],
            "used_list": eco.used_deps,
        }
        data["ecosystems"].append(eco_data)

    out = json.dumps(data, indent=2, ensure_ascii=False)
    if output_path:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(out)
        console.print(f"\n[green]JSON saved:[/] {output_path}")
    else:
        click.echo(out)


def _print_terminal(report, include_dev):
    pct = report.health_pct
    color = "green" if pct >= 90 else "yellow" if pct >= 70 else "red"

    console.print()
    console.print(Panel(
        f"[{color}]{pct}%[/] of declared dependencies are used\n"
        f"[dim]{report.total_declared} declared · {report.total_used} used · {report.total_unused} unused[/]",
        title="[bold]Health Score[/]",
        border_style=color,
        padding=(1, 4),
    ))

    for eco in report.ecosystems:
        console.print()
        table = Table(
            box=box.ROUNDED,
            title=f"{eco.ecosystem} ({eco.dep_file})",
            title_style="bold",
            show_header=True,
            header_style="bold",
            padding=(0, 1),
        )
        table.add_column("Status", width=8, justify="center")
        table.add_column("Package", style="bold")
        table.add_column("Version", width=12)
        table.add_column("Reason")

        # Show unused runtime deps first (the important ones)
        for ur in eco.unused_deps:
            table.add_row(
                "[red]UNUSED[/]",
                f"[red]{ur.dep.name}[/]",
                ur.dep.version,
                ur.reason,
            )

        if include_dev:
            for ur in eco.dev_unused_deps:
                table.add_row(
                    "[dim]DEV[/]",
                    f"[dim]{ur.dep.name}[/]",
                    ur.dep.version,
                    ur.reason,
                )

        if not eco.unused_deps and (not include_dev or not eco.dev_unused_deps):
            table.add_row("[green]ALL USED[/]", "", "", f"{eco.used_count} dependencies verified")

        console.print(table)

    # Actionable summary
    console.print()
    if report.total_unused > 0:
        console.print(f"[bold]Found {report.total_unused} unused dependencies.[/]")
        console.print("[dim]Remove them to reduce install time, bundle size, and attack surface.[/]")
        if any(e.ecosystem == "npm" for e in report.ecosystems):
            unused_npm = [ur.dep.name for e in report.ecosystems if e.ecosystem == "npm" for ur in e.unused_deps]
            if unused_npm:
                console.print(f"\n[cyan]npm uninstall {' '.join(unused_npm[:10])}[/]")
        if any(e.ecosystem == "pip" for e in report.ecosystems):
            unused_pip = [ur.dep.name for e in report.ecosystems if e.ecosystem == "pip" for ur in e.unused_deps]
            if unused_pip:
                console.print(f"[cyan]pip uninstall {' '.join(unused_pip[:10])}[/]")
    else:
        console.print("[green]All dependencies are used. No cleanup needed.[/]")

    console.print("\n[dim]Generate HTML report: deaddep scan --html[/]\n")


if __name__ == "__main__":
    main()
