"""Local Ollama adapter. Never silently falls back or sends data to cloud services."""
import os, json, urllib.request, urllib.error

BASE_URL=os.environ.get("OLLAMA_URL","http://127.0.0.1:11434").rstrip("/")
MODEL=os.environ.get("OLLAMA_MODEL","qwen2.5:3b")
EMBED_MODEL=os.environ.get("OLLAMA_EMBED_MODEL","nomic-embed-text")

def post(path, body):
    req=urllib.request.Request(BASE_URL+path, json.dumps(body).encode(), {"Content-Type":"application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.load(r)
    except (OSError, ValueError, urllib.error.URLError) as e:
        raise RuntimeError(f"Configured Ollama service unavailable: {e}") from e

def chat(messages, json_mode=False):
    body={"model":MODEL,"messages":messages,"stream":False,"options":{"temperature":0}}
    if json_mode: body["format"]="json"
    obj=post("/api/chat",body)
    return {"text":obj["message"]["content"],"input_tokens":obj.get("prompt_eval_count"),"output_tokens":obj.get("eval_count"),"model":MODEL}

def embed(texts):
    return post("/api/embed",{"model":EMBED_MODEL,"input":texts})["embeddings"]
