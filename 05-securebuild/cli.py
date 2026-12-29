"""CI entrypoint. Scans bounded text files without following symlinks."""
import argparse,json,sys,os
from pathlib import Path
from scanner import report
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("root",type=Path);p.add_argument("--osv",action="store_true");p.add_argument("--sbom",type=Path);p.add_argument("--report",type=Path);args=p.parse_args()
    if not args.root.is_dir():p.error("root must be an existing directory")
    files={};skipped=0;total=0
    for dirpath,dirs,names in os.walk(args.root,followlinks=False):
        dirs[:]=[d for d in dirs if d not in {".git","node_modules",".venv","venv","__pycache__","dist","build"} and not (Path(dirpath)/d).is_symlink()]
        for name in names:
            path=Path(dirpath)/name
            if path.is_symlink() or not path.is_file():continue
            if name not in {"Dockerfile","package-lock.json",".env"} and path.suffix.lower() not in {".py",".js",".ts",".java",".txt",".json",".yaml",".yml",".toml",".ini",".cfg",".html",".sh",".env"}:continue
            size=path.stat().st_size
            # No silent claim of scan completeness for excluded files.
            if size>2_000_000 or total+size>20_000_000 or len(files)>=2000:skipped+=1;continue
            try:files[str(path.relative_to(args.root))]=path.read_text(encoding="utf-8");total+=size
            except (OSError,UnicodeError):skipped+=1
    try:r=report(files,args.osv)
    except RuntimeError as e:print(str(e),file=sys.stderr);return 2
    r["skipped_files"]=skipped
    if args.sbom:args.sbom.write_text(json.dumps(r["sbom"],indent=2))
    if args.report:args.report.write_text(json.dumps(r,indent=2))
    print(json.dumps({k:v for k,v in r.items() if k!="sbom"},indent=2))
    return 1 if r["quality_gate"]=="FAIL" else (2 if skipped else 0)
if __name__=="__main__":sys.exit(main())
