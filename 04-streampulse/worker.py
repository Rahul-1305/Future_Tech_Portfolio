"""Continuous projection worker; open /live while this process runs."""
import json,time,argparse
from app import project
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--once",action="store_true");p.add_argument("--interval",type=float,default=1);args=p.parse_args()
    if args.interval<=0:p.error("interval must be positive")
    try:
        while True:
            result=project()
            if result["processed"] or args.once:print(json.dumps(result),flush=True)
            if args.once:break
            time.sleep(args.interval)
    except KeyboardInterrupt:pass
if __name__=="__main__":main()
