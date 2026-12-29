"""Server-side model adapters; no credentials are returned to clients."""
from dataclasses import dataclass
import os, hashlib, json, math
import httpx
from pydantic import BaseModel, Field, ConfigDict

class ModelError(Exception):pass
class Claim(BaseModel):
    model_config=ConfigDict(extra="forbid")
    text:str=Field(min_length=3,max_length=650)
    citation:str=Field(pattern=r"^C[0-9]+$")
    quote:str=Field(min_length=12,max_length=900)
class GroundedOutput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    claims:list[Claim]=Field(max_length=5)

@dataclass(frozen=True)
class Provider:
    name:str
    url:str
    chat_model:str
    embed_model:str
    key:str=""
    @property
    def model_key(self):return hashlib.sha256((self.name+"|"+self.url+"|"+self.embed_model).encode()).hexdigest()

    def post(self,path,body):
        headers={"Content-Type":"application/json"}
        if self.key:headers["Authorization"]="Bearer "+self.key
        try:
            # Provider endpoint is controlled by server configuration, not a request field.
            with httpx.Client(timeout=httpx.Timeout(90,connect=7),follow_redirects=False,trust_env=False) as client:
                r=client.post(self.url.rstrip("/")+path,json=body,headers=headers);r.raise_for_status();data=r.json()
            if not isinstance(data,dict):raise ValueError("unexpected response")
            return data
        except httpx.HTTPStatusError as e:raise ModelError(f"{self.name} returned HTTP {e.response.status_code}; verify model and service configuration.") from e
        except (httpx.HTTPError,ValueError) as e:raise ModelError(f"{self.name} is unavailable or returned invalid data.") from e

    def embeddings(self,texts):
        try:
            if self.name=="ollama":
                data=self.post("/api/embed",{"model":self.embed_model,"input":texts,"truncate":False})
                vectors=data["embeddings"]
            else:
                data=self.post("/embeddings",{"model":self.embed_model,"input":texts})
                rows=sorted(data["data"],key=lambda r:r["index"])
                if [r["index"] for r in rows]!=list(range(len(texts))):raise ValueError("invalid vector indexes")
                vectors=[r["embedding"] for r in rows]
            if len(vectors)!=len(texts) or not vectors:raise ValueError("wrong vector count")
            dim=len(vectors[0])
            if not 1<=dim<=8192 or any(len(v)!=dim or not all(type(n) in (float,int) and math.isfinite(n) for n in v) or not any(v) for v in vectors):raise ValueError("invalid vectors")
            return vectors
        except (KeyError,TypeError,ValueError,IndexError) as e:raise ModelError("Provider returned invalid embedding vectors.") from e

    def generate(self,messages):
        try:
            if self.name=="ollama":
                data=self.post("/api/chat",{"model":self.chat_model,"messages":messages,"stream":False,"format":GroundedOutput.model_json_schema(),"options":{"temperature":0,"num_predict":1000}})
                return {"raw":data["message"]["content"],"model":self.chat_model,"input_tokens":data.get("prompt_eval_count"),"output_tokens":data.get("eval_count")}
            data=self.post("/chat/completions",{"model":self.chat_model,"messages":messages,"stream":False,"response_format":{"type":"json_object"},"temperature":0,"max_tokens":1000})
            usage=data.get("usage") or {}
            return {"raw":data["choices"][0]["message"]["content"],"model":self.chat_model,"input_tokens":usage.get("prompt_tokens"),"output_tokens":usage.get("completion_tokens")}
        except (KeyError,TypeError,IndexError) as e:raise ModelError("Provider returned an invalid chat response.") from e

def get_provider(name):
    if name=="ollama":
        return Provider("ollama",os.getenv("OLLAMA_URL","http://127.0.0.1:11434"),os.getenv("OLLAMA_MODEL","qwen2.5:3b"),os.getenv("OLLAMA_EMBED_MODEL","nomic-embed-text"),os.getenv("OLLAMA_API_KEY",""))
    if name=="compatible":
        url=os.getenv("COMPATIBLE_API_BASE")
        chat=os.getenv("COMPATIBLE_CHAT_MODEL");embed=os.getenv("COMPATIBLE_EMBED_MODEL")
        if not all((url,chat,embed)):raise ModelError("OpenAI-compatible endpoint is not configured. See .env.example.")
        return Provider(name,url,chat,embed,os.getenv("COMPATIBLE_API_KEY",""))
    raise ModelError("Unknown provider.")

def provider_info():
    p=get_provider("ollama")
    out=[{"id":"ollama","name":"Ollama","chat_model":p.chat_model,"embedding_model":p.embed_model,"configured":True}]
    try:
        p=get_provider("compatible");out.append({"id":"compatible","name":"OpenAI-compatible API","chat_model":p.chat_model,"embedding_model":p.embed_model,"configured":True})
    except ModelError:pass
    return out
