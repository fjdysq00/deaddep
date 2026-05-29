# DeadDep

**Detect unused dependencies across JavaScript, Python, Go, Ruby, and Java — one CLI, zero config.**

```bash
deaddep scan .
```

## The Problem

Every project accumulates dependencies that are declared but never imported. They bloat install time, increase attack surface, and confuse new contributors. Existing tools only cover one language — DeadDep scans them all.

## What It Does

DeadDep cross-references your **dependency files** against your **source code imports**:

| Ecosystem | Dependency File | Source Scanned |
|-----------|----------------|----------------|
| **npm** | `package.json` | `.js` `.ts` `.jsx` `.tsx` `.vue` `.svelte` |
| **Python** | `requirements.txt` `pyproject.toml` | `.py` |
| **Go** | `go.mod` | `.go` |
| **Ruby** | `Gemfile` | `.rb` `.rake` |
| **Java** | `pom.xml` `build.gradle` | `.java` `.kt` `.scala` |

It knows the difference between:
- **Runtime deps** vs **dev deps** (reports unused runtime deps first)
- **Code imports** vs **CLI binaries** (won't flag `prettier` as unused if it's in your `bin` scripts)
- **Scoped packages** (`@scope/pkg/subpath` → `@scope/pkg`)
- **Stdlib modules** (`fs`, `os`, `sys` are not dependencies)

## Install

```bash
pip install deaddep
```

## Usage

### Terminal output (default)

```bash
deaddep scan .
```

```
╭──────────── Health Score ────────────╮
│  67% of declared dependencies used   │
│  6 declared · 4 used · 2 unused     │
╰──────────────────────────────────────╯

╭────── npm (package.json) ──────╮
│ Status │ Package  │ Version     │
├────────┼──────────┼─────────────┤
│ UNUSED │ moment   │ ^2.29.0     │
│ UNUSED │ axios    │ ^1.6.0      │
╰────────┴──────────┴─────────────╯
```

### JSON (for CI pipelines)

```bash
deaddep scan . --json
deaddep scan . --json -o report.json
```

### HTML report

```bash
deaddep scan . --html
```

### Include unused devDependencies

```bash
deaddep scan . --include-dev
```

## GitHub Actions Integration

```yaml
- name: Check unused dependencies
  run: |
    pip install deaddep
    deaddep scan . --json | jq -e '.health_pct >= 80'
```

## How It Works

1. **Parse** — Reads dependency files for each ecosystem in your project
2. **Scan** — Walks source trees and extracts `import`, `require`, `from X import`, etc.
3. **Match** — Maps each import to a declared dependency using name normalization and variant matching
4. **Report** — Anything declared but never imported is flagged as unused

### Edge Cases Handled

- **Scoped npm packages**: `@babel/core` imported as `@babel/core`
- **Subpath imports**: `import x from 'lodash/merge'` → matched to `lodash`
- **Python extras**: `package[extra]>=1.0` → matched to `package`
- **Go module paths**: `github.com/user/repo/sub` → matched to `github.com/user/repo`
- **Ruby underscored names**: `active_record` → matched to `activerecord`
- **Java coordinates**: `org.apache.commons:commons-lang3` matched from `import org.apache.commons.lang3.*`

## Limitations

- **Dynamic imports** (`require(variable)`) are not detected — only static string imports
- **CLI-only dependencies** that are never imported but used as commands may be flagged (use `--include-dev` to see these in devDependencies)
- **Re-exports** through barrel files may cause false positives for complex projects
- For production use, cross-reference results with your test files too

## Development

```bash
git clone https://github.com/yourusername/deaddep.git
cd deaddep
pip install -e ".[dev]"
pytest tests/ -v
```

## License

MIT
