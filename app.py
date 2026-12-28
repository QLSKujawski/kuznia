import json, os, re, shutil, subprocess, urllib.request
from pathlib import Path
from flask import Flask, jsonify, request, send_from_directory

app = Flask(__name__)
ROOT = Path(__file__).resolve().parent
BASE = ROOT / "workspace"
BASE.mkdir(exist_ok=True)
SF = ROOT / "sessions.json"
URL = "https://groq.com"
MODEL = "openai/gpt-oss-120b"
SYS = "Odpowiadaj WYLACZNIE JSON: {\"reply\":\"Markdown po polsku (obsluguj tabele)\",\"files\":[{\"path\":\"plik.html\",\"content\":\"kod\"}],\"command\":\"opcjonalna komenda shell\"}."

sid_ok = lambda s: re.sub(r"[^a-zA-Z0-9_-]", "", s or "default") or "default"

def load_s():
    if SF.exists():
        return json.loads(SF.read_text(encoding="utf-8"))
    d = {"default": {"name": "Sesja 1", "history": []}}
    SF.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    return d

def save_s(d):
    SF.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")

def sdir(sid):
    d = (BASE / sid_ok(sid)).resolve()
    d.mkdir(parents=True, exist_ok=True)
    return d

def ask(hist):
    k = os.environ.get("GROQ_API_KEY", "").strip()
    if not k:
        raise RuntimeError("Brak GROQ_API_KEY")
    msgs = [{"role": "system", "content": SYS}]
    for m in hist[-8:]:
        msgs.append({"role": "assistant" if m["role"] == "model" else "user", "content": m["text"]})
    body = json.dumps({"model": MODEL, "messages": msgs, "response_format": {"type": "json_object"}, "temperature": 0.4}).encode()
    req = urllib.request.Request(URL, data=body, method="POST", headers={"Content-Type": "application/json", "Authorization": f"Bearer {k}", "User-Agent": "TermuxDeck/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(json.loads(r.read().decode())["choices"][0]["message"]["content"])

@app.get("/")
def home():
    return (ROOT / "ui.html").read_text(encoding="utf-8")

@app.get("/api/sessions")
def gs():
    return jsonify({"sessions": load_s()})

@app.post("/api/sessions")
def ns():
    nm = (request.json.get("name") or "Sesja").strip()
    ss = load_s()
    sid = f"s{len(ss)+1}_{sid_ok(nm.lower())[:10]}"
    ss[sid] = {"name": nm, "history": []}
    save_s(ss)
    sdir(sid)
    return jsonify({"id": sid})

@app.get("/api/history")
def gh():
    return jsonify({"history": load_s().get(sid_ok(request.args.get("session")), {}).get("history", [])})

@app.post("/api/chat")
def ch():
    sid = sid_ok(request.json.get("session"))
    ss = load_s()
    ss.setdefault(sid, {"name": sid, "history": []})
    ss[sid]["history"].append({"role": "user", "text": request.json.get("prompt", "")})
    try:
        res = ask(ss[sid]["history"])
    except Exception as e:
        ss[sid]["history"].pop()
        return jsonify({"error": str(e)}), 500
    saved, root = [], sdir(sid)
    for f in res.get("files", []):
        t = (root / f["path"]).resolve()
        if root in t.parents:
            t.parent.mkdir(parents=True, exist_ok=True)
            t.write_text(f["content"], encoding="utf-8")
            saved.append(str(t.relative_to(root)))
    ss[sid]["history"].append({"role": "model", "text": res.get("reply", ""), "saved": saved, "command": res.get("command", "")})
    save_s(ss)
    return jsonify({"ok": True})

@app.post("/api/run")
def rn():
    p = subprocess.run(request.json.get("command", ""), shell=True, cwd=sdir(request.json.get("session")), capture_output=True, text=True, timeout=60)
    return jsonify({"output": (p.stdout + p.stderr).strip()})

@app.get("/api/files")
def fl():
    r = sdir(request.args.get("session"))
    return jsonify({"files": sorted(str(p.relative_to(r)) for p in r.rglob("*") if p.is_file())})

@app.get("/files/<sid>/<path:fn>")
def dl(sid, fn):
    return send_from_directory(sdir(sid), fn)

@app.get("/api/sys")
def sy():
    d = shutil.disk_usage(BASE)
    return jsonify({"info": f"Dysk wolny: {d.free/1073741824:.1f} / {d.total/1073741824:.1f} GB"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
