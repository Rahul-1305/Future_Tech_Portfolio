"""Generate machine-readable local evaluation reports, with optional CI quality gate."""
import argparse,json,sys
from pathlib import Path
from evidencelens.evaluation import run_benchmark
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--suite",choices=["development","transfer","both"],default="both")
    p.add_argument("--top-k",type=int,choices=range(1,11),default=5)
    p.add_argument("--minimum-pass-rate",type=float,default=0.75)
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    if not 0<=args.minimum_pass_rate<=1:p.error("Minimum pass rate must be 0–1")
    reports=[run_benchmark(top_k=args.top_k,suite=s) for s in (["development","transfer"] if args.suite=="both" else [args.suite])]
    if args.output:args.output.write_text(json.dumps({"reports":reports},indent=2),encoding="utf-8")
    ok=True
    for r in reports:
        print(r["dataset"],"top-k",r["top_k"])
        for run in r["runs"]:
            print(f"  {run['retrieval']}: pass rate={run['overall_pass_rate']:.1%}, Recall@k={run['recall_at_k']:.1%}, MRR={run['mrr_at_k']:.3f}, p95={run['p95_latency_ms']:.2f} ms")
            if run["overall_pass_rate"]<args.minimum_pass_rate:ok=False
    print("QUALITY GATE: "+("PASS" if ok else "FAIL"))
    return 0 if ok else 1
if __name__=="__main__":sys.exit(main())
