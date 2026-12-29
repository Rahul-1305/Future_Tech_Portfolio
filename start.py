"""Launch a project in its own virtual environment (Windows/macOS/Linux)."""
import argparse,os,subprocess,sys,venv
from pathlib import Path
PROJECTS=["01-evidencelens","02-opsagent","03-evalforge","04-streampulse","05-securebuild"]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project",type=int,choices=range(1,6))
    p.add_argument("--port",type=int)
    p.add_argument("--test",action="store_true")
    p.add_argument("--refresh",action="store_true",help="Reinstall requirements in an existing environment")
    args=p.parse_args()
    if sys.version_info[:2]!=(3,12):print("Use Python 3.12 for the tested dependency versions.",file=sys.stderr);return 2
    folder=Path(__file__).resolve().parent/PROJECTS[args.project-1]
    env=folder/".venv"
    py=env/("Scripts/python.exe" if os.name=="nt" else "bin/python")
    marker=env/".requirements-installed"
    if not py.exists():venv.EnvBuilder(with_pip=True).create(env)
    if not marker.exists() or args.refresh:
        subprocess.run([str(py),"-m","pip","install","-r",str(folder/"requirements.txt")],cwd=folder,check=True)
        marker.touch()
    if args.test:return subprocess.call([str(py),"-m","unittest","discover","-v"],cwd=folder)
    port=args.port or 8000+args.project
    print(f"Open http://127.0.0.1:{port} in your browser. Press Ctrl+C to stop.",flush=True)
    try:return subprocess.call([str(py),"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port)],cwd=folder)
    except KeyboardInterrupt:return 0
if __name__=="__main__":sys.exit(main())
