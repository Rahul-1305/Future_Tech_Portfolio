"""Run a reproducible benchmark in CI. Exit 1 on failed quality gate."""
import argparse,json,sys
from pathlib import Path
from app import Run,evaluate,get_run
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--mode",choices=["extractive","ollama","supplied"],default="extractive");p.add_argument("--suite",type=Path);p.add_argument("--outputs",type=Path);p.add_argument("--min-pass-rate",type=float,default=1.0);p.add_argument("--report",type=Path);args=p.parse_args()
    if not 0<=args.min_pass_rate<=1:p.error("min-pass-rate must be between 0 and 1")
    try:
        cases=json.loads(args.suite.read_text()) if args.suite else []
        supplied=json.loads(args.outputs.read_text()) if args.outputs else {}
        r=evaluate(Run(name="ci-check",mode=args.mode,cases=cases,supplied=supplied))
    except (ValueError,RuntimeError,OSError) as e:print(str(e),file=sys.stderr);return 2
    text=json.dumps(r,indent=2)
    if args.report:args.report.write_text(text)
    print(text)
    return 0 if r["pass_rate"]>=args.min_pass_rate else 1
if __name__=="__main__":sys.exit(main())
