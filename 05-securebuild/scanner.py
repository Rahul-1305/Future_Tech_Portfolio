"""Conservative source review: redacted findings, dependency inventory, optional OSV."""
import json,re,urllib.parse,urllib.request,urllib.error
from pathlib import Path
RULES=[
 ("private-key","critical",re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),"Remove key material, rotate the key, and use a secret store."),
 ("github-token","critical",re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b"),"Revoke and rotate the token; inject credentials at runtime."),
 ("generic-secret","high",re.compile(r"""(?i)\b(?:api[_-]?key|secret|password|token)\s*[:=]\s*["'][A-Za-z0-9_!@$./+=-]{12,}["']"""),"Verify whether this is a real secret; store it outside source."),
]
def normalize(name):return re.sub(r"[-_.]+","-",name).lower()
def finding(rule,severity,path,line,detail):return {"rule":rule,"severity":severity,"path":path,"line":line,"recommendation":detail}
def package(ecosystem,name,version):
    kind="pypi" if ecosystem=="PyPI" else "npm"
    purl=f"pkg:{kind}/{urllib.parse.quote(name,safe='@/').replace('@','%40')}@{urllib.parse.quote(version,safe='')}"
    return {"ecosystem":ecosystem,"name":name,"version":version,"purl":purl}
def scan(files):
    issues=[];components={}
    for path,text in files.items():
        basename=Path(path).name
        for line_no,line in enumerate(text.splitlines(),1):
            for rule,severity,pattern,detail in RULES:
                if pattern.search(line):issues.append(finding(rule,severity,path,line_no,detail))
        if basename.startswith("requirements") and basename.endswith(".txt"):
            for n,line in enumerate(text.splitlines(),1):
                line=line.split("#",1)[0].strip()
                if not line or line.startswith("-"):continue
                match=re.fullmatch(r"([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?==([A-Za-z0-9.+!_-]+)(?:\s*;.*)?",line)
                if not match:
                    issues.append(finding("dependency-not-pinned","medium",path,n,"Use a reviewed, exact version lockfile. Dynamic constraints are not resolved by this scanner."));continue
                name,ver=match.groups();p=package("PyPI",normalize(name),ver);components[p["purl"]]=p
        elif basename=="package-lock.json":
            try:
                packages=json.loads(text)["packages"]
                for rel,item in packages.items():
                    if not rel or not isinstance(item,dict) or "version" not in item:continue
                    if "node_modules/" not in rel:continue
                    name=item.get("name") or rel.rsplit("node_modules/",1)[1]
                    p=package("npm",name,str(item["version"]));components[p["purl"]]=p
            except (ValueError,KeyError,AttributeError,TypeError):
                issues.append(finding("lockfile-unsupported","medium",path,1,"Provide a valid npm v2/v3 package-lock.json with a packages section."))
        elif basename.lower().startswith("dockerfile"):
            lines=[(n,x.strip()) for n,x in enumerate(text.splitlines(),1)]
            stages=[]
            for n,line in lines:
                if line.upper().startswith("FROM "):
                    stages.append({"line":n,"nonroot":False})
                    parts=line.split();image=next((p for p in parts[1:] if not p.startswith("--")),"")
                    if image.endswith(":latest") or (":" not in image and "@" not in image and image!="scratch"):
                        issues.append(finding("floating-container-image","medium",path,n,"Pin a reviewed version or immutable digest."))
                if line.upper().startswith("USER ") and stages:
                    user=line.split(maxsplit=1)[-1].split(":")[0];stages[-1]["nonroot"]=user not in {"root","0","0:0"}
            if stages and not stages[-1]["nonroot"]:
                issues.append(finding("container-user-unspecified","medium",path,stages[-1]["line"],"Declare a non-root final-stage USER; verify inherited image configuration."))
    return {"findings":issues,"dependencies":list(components.values()),"files_scanned":len(files)}
def sbom(dependencies):
    return {"bomFormat":"CycloneDX","specVersion":"1.5","version":1,
            "components":[{"type":"library","bom-ref":p["purl"],"name":p["name"],"version":p["version"],"purl":p["purl"]} for p in sorted(dependencies,key=lambda x:x["purl"])]}
def osv_query(dependencies):
    # Only package coordinates leave the application; never source text or findings.
    queries=[{"package":{"name":d["name"],"ecosystem":d["ecosystem"]},"version":d["version"]} for d in dependencies]
    if not queries:return []
    if len(queries)>1000:raise RuntimeError("OSV lookup supports up to 1000 dependencies per scan")
    req=urllib.request.Request("https://api.osv.dev/v1/querybatch",json.dumps({"queries":queries}).encode(),{"Content-Type":"application/json"},method="POST")
    try:
        with urllib.request.urlopen(req,timeout=25) as res:results=json.load(res)["results"]
        if len(results)!=len(dependencies):raise ValueError("Result count mismatch")
    except (OSError,ValueError,KeyError) as e:raise RuntimeError(f"OSV lookup unavailable: {e}") from e
    return [{"package":d["purl"],"advisory_ids":[v["id"] for v in r.get("vulns",[])]} for d,r in zip(dependencies,results) if r.get("vulns")]
def report(files,online=False):
    r=scan(files)
    vulns=osv_query(r["dependencies"]) if online else []
    blocking=[f for f in r["findings"] if f["severity"] in {"critical","high"}]
    return {**r,"sbom":sbom(r["dependencies"]),"osv_status":"queried" if online else "not queried","advisories":vulns,"blocking_findings":len(blocking),"quality_gate":"FAIL" if blocking or vulns else ("PASS" if online else "PASS_LOCAL_ONLY")}
