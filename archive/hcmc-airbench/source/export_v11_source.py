"""Create a source-only Git commit without changing the parent workspace index."""

from pathlib import Path
import shutil
import subprocess

from v1_common import ROOT, json_file, sha256

WORK = ROOT / "data" / "v11_work"
STAGING = ROOT / ".deps" / "v11-source"
BUNDLE = WORK / "hcmc_airbench_v11_source.bundle"


def git(directory, *args):
    return subprocess.check_output(["git", "-C", str(directory), *args], text=True).strip()


def main():
    STAGING.mkdir(parents=True, exist_ok=True)
    if not (STAGING/".git").exists():
        git(STAGING, "init", "-b", "main")
    git(STAGING, "config", "core.autocrlf", "false")
    files = [*ROOT.glob("*.py"), *ROOT.glob("*.ps1"), *ROOT.glob("requirements*.txt")]
    files += [ROOT/name for name in (
        ".gitignore", "README.md", "CHANGELOG.md", "dashboard.template.html",
        "benchmark_protocol.json", "prospective_protocol.json", "v11_protocol.json",
    )]
    files += list((ROOT/"sql").glob("*.sql")) + list((ROOT/"docs").rglob("*.md"))
    cams_assembly = ROOT / "reports" / "assemble_v11_cams.py"
    if cams_assembly.is_file():
        files.append(cams_assembly)
    checksums = {}
    for source in sorted(files):
        rel = source.relative_to(ROOT)
        target = STAGING/rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        checksums[rel.as_posix()] = sha256(target)
    git(STAGING, "add", "--all")
    if git(STAGING, "status", "--short"):
        git(STAGING, "-c", "user.name=HCMC-AirBench release snapshot",
            "-c", "user.email=release@hcmc-airbench.invalid",
            "commit", "-m", "HCMC-AirBench V1.1 reproducible source")
    commit = git(STAGING, "rev-parse", "HEAD")
    parent_head = git(ROOT, "rev-parse", "HEAD")
    BUNDLE.parent.mkdir(parents=True, exist_ok=True)
    git(STAGING, "bundle", "create", str(BUNDLE), "--all")
    git(STAGING, "bundle", "verify", str(BUNDLE))
    clean = ROOT/".deps"/f"v11-replay-{commit[:10]}"
    if not clean.exists():
        subprocess.run(["git", "-c", "core.autocrlf=false", "clone", str(BUNDLE), str(clean)], check=True)
    assert git(clean, "rev-parse", "HEAD") == commit
    json_file(WORK/"source_revision.json", dict(source_commit=commit, parent_workspace_head=parent_head,
              source_files=checksums, bundle_sha256=sha256(BUNDLE), clean_checkout=str(clean)))
    print(clean, flush=True)


if __name__ == "__main__":
    main()
