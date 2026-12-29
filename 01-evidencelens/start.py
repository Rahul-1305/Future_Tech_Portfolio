"""Start EvidenceLens on Windows, macOS, or Linux; install once into a local venv."""
import argparse,hashlib,os,subprocess,sys,time,urllib.request,venv,webbrowser
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--port",type=int,default=8001);p.add_argument("--test",action="store_true");p.add_argument("--no-browser",action="store_true");p.add_argument("--refresh",action="store_true");args=p.parse_args()
    if sys.version_info[:2]!=(3,12):print("Install and run Python 3.12 for the tested dependency versions.");return 2
    if not 1<=args.port<=65535:p.error("Port must be between 1 and 65535")
    env=ROOT/".venv";py=env/("Scripts/python.exe" if os.name=="nt" else "bin/python")
    marker=env/".requirements-sha256";digest=hashlib.sha256((ROOT/"requirements.txt").read_bytes()).hexdigest()
    if not py.exists():venv.EnvBuilder(with_pip=True).create(env)
    if args.refresh or not marker.exists() or marker.read_text()!=digest:
        print("Installing project dependencies. Internet access is required on first run.",flush=True)
        subprocess.run([str(py),"-m","pip","install","-r",str(ROOT/"requirements.txt")],cwd=ROOT,check=True)
        marker.write_text(digest)
    if args.test:return subprocess.call([str(py),"-m","unittest","discover","-s","tests","-v"],cwd=ROOT)
    url=f"http://127.0.0.1:{args.port}"
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(url+"/health",timeout=.5):pass
        print(f"A server is already listening at {url}. Use --port to choose a different port.");return 2
    except OSError:pass
    process=subprocess.Popen([str(py),"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(args.port)],cwd=ROOT)
    try:
        for _ in range(100):
            if process.poll() is not None:return process.returncode
            try:
                with opener.open(url+"/health",timeout=1) as response:
                    if response.status==200:break
            except OSError:time.sleep(.15)
        else:
            print("The server did not become healthy. Review the terminal logs.");return 2
        print("EvidenceLens is running at "+url+" — press Ctrl+C to stop.",flush=True)
        if not args.no_browser:webbrowser.open(url)
        return process.wait()
    except KeyboardInterrupt:return 0
    finally:
        if process.poll() is None:
            process.terminate()
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:process.kill();process.wait()
if __name__=="__main__":sys.exit(main())
