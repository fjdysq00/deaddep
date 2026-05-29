"""
DeadDep Real-World Validation — scan actual GitHub repos.
"""
import os
import sys
import subprocess
import json
import shutil
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from deaddep.analyzer import analyze

SCAN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "real_world_output")

# Real GitHub repos to clone and scan (shallow, depth=1)
REPOS = [
    # npm projects
    ("npm", "https://github.com/expressjs/express.git", "express"),
    ("npm", "https://github.com/vercel/next.js.git", "nextjs", "examples/hello-world"),
    ("npm", "https://github.com/remix-run/react-router.git", "react-router"),
    ("npm", "https://github.com/axios/axios.git", "axios"),
    ("npm", "https://github.com/tailwindlabs/tailwindcss.git", "tailwindcss"),
    ("npm", "https://github.com/TypeStrong/ts-node.git", "ts-node"),
    ("npm", "https://github.com/sindresorhus/got.git", "got"),
    ("npm", "https://github.com/sindresorhus/ora.git", "ora"),
    ("npm", "https://github.com/sindresorhus/chalk.git", "chalk-cli"),
    ("npm", "https://github.com/motdotla/dotenv.git", "dotenv-npm"),
    ("npm", "https://github.com/typicode/json-server.git", "json-server"),
    ("npm", "https://github.com/standard/standard.git", "standard"),
    ("npm", "https://github.com/yargs/yargs.git", "yargs"),
    ("npm", "https://github.com/koajs/koa.git", "koa"),
    ("npm", "https://github.com/hapijs/hapi.git", "hapi"),
    ("npm", "https://github.com/fastify/fastify.git", "fastify"),
    ("npm", "https://github.com/strapi/strapi.git", "strapi"),
    # pip projects
    ("pip", "https://github.com/pallets/flask.git", "flask"),
    ("pip", "https://github.com/pallets/click.git", "click"),
    ("pip", "https://github.com/psf/requests.git", "requests"),
    ("pip", "https://github.com/fastapi/fastapi.git", "fastapi"),
    ("pip", "https://github.com/tiangolo/fastapi.git", "fastapi-tiangolo"),
    ("pip", "https://github.com/pallets/markupsafe.git", "markupsafe"),
    ("pip", "https://github.com/encode/httpx.git", "httpx"),
    ("pip", "https://github.com/encode/uvicorn.git", "uvicorn"),
    ("pip", "https://github.com/pydantic/pydantic.git", "pydantic"),
    ("pip", "https://github.com/celery/celery.git", "celery"),
    ("pip", "https://github.com/sqlalchemy/sqlalchemy.git", "sqlalchemy"),
    ("pip", "https://github.com/python-pillow/Pillow.git", "pillow"),
    # Go projects
    ("go", "https://github.com/gin-gonic/gin.git", "gin"),
    ("go", "https://github.com/labstack/echo.git", "echo"),
    ("go", "https://github.com/gofiber/fiber.git", "fiber"),
    ("go", "https://github.com/gorilla/mux.git", "gorilla-mux"),
    # Ruby projects
    ("ruby", "https://github.com/sinatra/sinatra.git", "sinatra"),
    ("ruby", "https://github.com/heartcombo/devise.git", "devise"),
    # Java projects
    ("java", "https://github.com/spring-projects/spring-boot.git", "spring-boot", "spring-boot-project/spring-boot"),
    ("java", "https://github.com/google/guava.git", "guava"),
]


def clone_repo(url, target_dir, depth=1, subdir=None):
    """Shallow clone a repo."""
    try:
        subprocess.run(
            ["git", "clone", "--depth", str(depth), "--single-branch", url, target_dir],
            capture_output=True, timeout=120, check=True
        )
        return True
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        return False


def scan_repo(repo_path, expected_eco=None):
    """Scan a repo and return results."""
    try:
        report = analyze(repo_path)
        if not report.ecosystems:
            return None

        results = []
        for eco in report.ecosystems:
            if expected_eco and eco.ecosystem != expected_eco:
                continue
            total = eco.total_deps
            used = eco.used_count
            unused = eco.unused_count + eco.dev_unused_count
            results.append({
                "ecosystem": eco.ecosystem,
                "dep_file": eco.dep_file,
                "total": total,
                "used": used,
                "unused": unused,
                "health_pct": round(used / total * 100) if total else 100,
                "unused_list": [u.dep.name for u in eco.unused_deps[:10]],
                "used_list": eco.used_deps[:10],
            })
        return results
    except Exception as e:
        return [{"error": str(e)}]


def main():
    if os.path.exists(SCAN_DIR):
        shutil.rmtree(SCAN_DIR)
    os.makedirs(SCAN_DIR)

    print(f"DeadDep Real-World Validation")
    print(f"{'=' * 70}")
    print(f"Cloning and scanning {len(REPOS)} real GitHub repositories...")
    print()

    all_results = []
    start = time.time()

    for i, entry in enumerate(REPOS):
        if len(entry) == 4:
            eco, url, name, subdir = entry
        else:
            eco, url, name = entry
            subdir = None

        repo_dir = os.path.join(SCAN_DIR, name)
        scan_path = os.path.join(repo_dir, subdir) if subdir else repo_dir

        print(f"[{i+1:2d}/{len(REPOS)}] {name:20s} ", end="", flush=True)

        # Clone
        ok = clone_repo(url, repo_dir)
        if not ok:
            print("CLONE FAILED")
            all_results.append({"name": name, "eco": eco, "status": "CLONE_FAIL"})
            continue

        # Scan
        results = scan_repo(scan_path, eco)
        if results is None:
            print("NO DEPS FOUND")
            all_results.append({"name": name, "eco": eco, "status": "NO_DEPS"})
            continue

        for r in results:
            if "error" in r:
                print(f"ERROR: {r['error'][:50]}")
                all_results.append({"name": name, "eco": eco, "status": "ERROR"})
            else:
                health = r["health_pct"]
                marker = "OK" if health >= 70 else "WARN" if health >= 40 else "LOW"
                print(f"{r['ecosystem']:4s} {r['total']:3d} deps | {r['used']:3d} used {r['unused']:3d} unused | health={health:3d}% [{marker}]")
                all_results.append({
                    "name": name, "eco": r["ecosystem"],
                    "status": "SCANNED",
                    "total": r["total"],
                    "used": r["used"],
                    "unused": r["unused"],
                    "health": health,
                    "unused_sample": r["unused_list"],
                    "used_sample": r["used_list"],
                })

        # Cleanup to save disk
        shutil.rmtree(repo_dir, ignore_errors=True)

    elapsed = time.time() - start

    # Summary
    scanned = [r for r in all_results if r.get("status") == "SCANNED"]
    print(f"\n{'=' * 70}")
    print(f"SUMMARY")
    print(f"{'=' * 70}")
    print(f"  Repos cloned:    {len(REPOS)}")
    print(f"  Successfully scanned: {len(scanned)}")
    print(f"  Time:            {elapsed:.1f}s")
    print()

    if scanned:
        total_deps = sum(r["total"] for r in scanned)
        total_used = sum(r["used"] for r in scanned)
        total_unused = sum(r["unused"] for r in scanned)
        avg_health = sum(r["health"] for r in scanned) / len(scanned)

        print(f"  Total deps found:    {total_deps}")
        print(f"  Total used:          {total_used}")
        print(f"  Total unused:        {total_unused}")
        print(f"  Avg health score:    {avg_health:.1f}%")
        print()

        # By ecosystem
        by_eco = {}
        for r in scanned:
            e = r["eco"]
            if e not in by_eco:
                by_eco[e] = {"repos": 0, "deps": 0, "used": 0, "unused": 0, "healthes": []}
            by_eco[e]["repos"] += 1
            by_eco[e]["deps"] += r["total"]
            by_eco[e]["used"] += r["used"]
            by_eco[e]["unused"] += r["unused"]
            by_eco[e]["healthes"].append(r["health"])

        print(f"  {'Ecosystem':8s} {'Repos':5s} {'Deps':5s} {'Used':5s} {'Unused':7s} {'Avg Health':10s}")
        print(f"  {'-'*8} {'-'*5} {'-'*5} {'-'*5} {'-'*7} {'-'*10}")
        for e, s in sorted(by_eco.items()):
            avg = sum(s["healthes"]) / len(s["healthes"])
            print(f"  {e:8s} {s['repos']:5d} {s['deps']:5d} {s['used']:5d} {s['unused']:7d} {avg:9.1f}%")

    # Save report
    report_path = os.path.join(SCAN_DIR, "real_world_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump({"repos": len(REPOS), "scanned": len(scanned), "results": all_results}, f, indent=2)
    print(f"\n  Report: {report_path}")


if __name__ == "__main__":
    main()
