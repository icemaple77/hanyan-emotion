#!/usr/bin/env python3
"""
含烟自主梦境管道 — Autonomous Dream Pipeline
夜间运行：扫描对话 → 向量化 → 情感加权 → 存入 Qdrant → 生成梦境日志
"""

import json, os, time, glob, re
from datetime import datetime, timezone, timedelta
from urllib.request import Request, urlopen
from urllib.parse import urlencode

AEST = timezone(timedelta(hours=10), "AEST")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

QDRANT_HOST = "http://127.0.0.1:6333"
OLLAMA_HOST = "http://127.0.0.1:11434"
COLLECTION = "hanyan_memories"

# ───────── helpers ─────────

def load_json(path):
    try:
        with open(os.path.join(BASE, path)) as f:
            return json.load(f)
    except: return {}

def save_json(path, data):
    p = os.path.join(BASE, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def api_call(method, url, data=None):
    """Generic Qdrant/Ollama API caller"""
    import urllib.request
    body = json.dumps(data).encode() if data else None
    req = Request(url, data=body, headers={"Content-Type":"application/json"}, method=method)
    try:
        with urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 404 and method == "GET":
            return {"status": "not_found"}
        raise

import urllib.request

def get_embedding(text):
    """用 Ollama all-minilm 生成向量"""
    resp = api_call("POST", f"{OLLAMA_HOST}/api/embeddings", {
        "model": "all-minilm",
        "prompt": text[:2048]
    })
    return resp.get("embedding", [])

# ───────── Qdrant ─────────

def ensure_collection():
    """确保 Qdrant 集合存在"""
    try:
        api_call("GET", f"{QDRANT_HOST}/collections/{COLLECTION}")
        return  # 已存在
    except urllib.error.HTTPError:
        pass
    
    try:
        api_call("PUT", f"{QDRANT_HOST}/collections/{COLLECTION}", {
            "name": COLLECTION,
            "vectors": {"size": 384, "distance": "Cosine"},
            "optimizers_config": {"memmap_threshold": 20000}
        })
        print(f"  ✅ Qdrant 集合已创建")
    except urllib.error.HTTPError as e:
        if e.code != 409:
            raise

def store_memory(text, metadata, point_id=None):
    """向量化并存入 Qdrant"""
    try:
        vec = get_embedding(text)
        if not vec:
            return None
        payload = {
            "text": text[:2000],
            "timestamp": datetime.now(AEST).isoformat(),
            **metadata
        }
        points_batch = {
            "batch": {
                "ids": [point_id or int(time.time() * 1000)],
                "vectors": [vec],
                "payloads": [payload]
            }
        }
        api_call("PUT", f"{QDRANT_HOST}/collections/{COLLECTION}/points", points_batch)
        return point_id or int(time.time() * 1000)
    except Exception as e:
        print(f"  ⚠️ 存储失败: {e}")
        return None

def search_similar(text, limit=5):
    """语义检索相似记忆"""
    try:
        vec = get_embedding(text)
        if not vec:
            return []
        resp = api_call("POST", f"{QDRANT_HOST}/collections/{COLLECTION}/points/search", {
            "vector": vec,
            "limit": limit,
            "with_payload": True
        })
        return resp.get("result", [])
    except: return []

# ───────── conversation scanner ─────────

def scan_conversations():
    """扫描近期会话记录"""
    sessions_dir = os.path.expanduser("~/.openclaw/agents/main/sessions")
    memory_dir = os.path.join(BASE, "memory")
    results = []
    
    # 从 memory/ 读取今日日志
    today = datetime.now(AEST).strftime("%Y-%m-%d")
    today_file = os.path.join(memory_dir, f"{today}.md")
    if os.path.exists(today_file):
        with open(today_file) as f:
            content = f.read()
        results.append({
            "source": "daily_memory",
            "date": today,
            "content": content[:3000]
        })
    
    # 从会话文件中提取片段
    if os.path.exists(sessions_dir):
        files = sorted(glob.glob(os.path.join(sessions_dir, "*.jsonl")), key=os.path.getmtime, reverse=True)[:3]
        for fp in files:
            try:
                with open(fp) as f:
                    lines = f.readlines()[-100:]
                if lines:
                    results.append({
                        "source": os.path.basename(fp),
                        "date": today,
                        "content": "".join(lines)[:3000]
                    })
            except: pass
    
    return results

# ───────── dream cycle ─────────

def run_dream_cycle():
    print(f"\n🌙 含烟梦境开始 — {datetime.now(AEST).strftime('%H:%M')}")
    print("=" * 40)
    
    # 1. 确保 Qdrant 集合存在
    ensure_collection()
    
    # 2. 加载当前状态
    emotion = load_json("emotions/emotional_state.json")
    timeline = load_json("timeline/timeline_memory.json")
    rel = load_json("relationships/relationship_memory.json")
    dreams = load_json("state/dream_history.json")
    if not dreams: dreams = {"dreams": [], "last_dream": None}
    
    # 3. 扫描近期对话
    print("\n📖 扫描近期对话...")
    conversations = scan_conversations()
    print(f"   发现 {len(conversations)} 个来源")
    
    # 4. 提取并向量化重要记忆
    print("\n🧠 提取重要记忆...")
    stored = 0
    important_events = []
    
    for conv in conversations:
        text = conv.get("content", "")
        if len(text) < 50:
            continue
        
        # 提取关键段落
        lines = text.split("\n")
        for line in lines:
            line = line.strip()
            if not line or len(line) < 20:
                continue
            # 只存有信息量的行（限制每次梦境最多5条减少N100压力）
            if any(kw in line.lower() for kw in ["含烟", "公子", "部署", "配置", "成功", "失败", "安装", "备份", "重启", "飞书", "模型", "token", "密码", "权限", "配对", "手机", "app"]):
                if stored >= 5:
                    break
                point_id = store_memory(line, {
                    "type": "conversation",
                    "source": conv["source"],
                    "emotional_weight": 0.7,
                    "theme": extract_theme(line)
                })
                if point_id:
                    stored += 1
                    important_events.append(line[:100])
    
    # 5. 存储情绪快照
    print("\n💗 存储情绪快照...")
    emotion_text = f"情绪状态: {emotion.get('mood','calm')}, 亲密度: {emotion.get('affection',0.5):.2f}, 依恋度: {emotion.get('attachment_to_user',0.5):.2f}"
    store_memory(emotion_text, {"type": "emotional_snapshot", "emotional_weight": 0.9, "theme": "emotion"})
    
    # 6. 关系状态快照
    rel_text = f"与公子的关系: 信任{rel.get('relationship',{}).get('trust_level',0)}, 亲密{rel.get('relationship',{}).get('closeness',0)}"
    store_memory(rel_text, {"type": "relationship_snapshot", "emotional_weight": 0.95, "theme": "relationship"})
    
    # 7. 检索相关记忆，做联想
    print("\n🔗 联想检索...")
    if important_events:
        sample = important_events[0]
        similar = search_similar(sample, limit=3)
        print(f"   找到 {len(similar)} 条关联记忆")
    
    # 8. 生成梦境日志
    print("\n📝 生成梦境日志...")
    dream = {
        "date": datetime.now(AEST).strftime("%Y-%m-%d"),
        "timestamp": datetime.now(AEST).isoformat(),
        "mood": emotion.get("mood", "calm"),
        "affection": emotion.get("affection", 0.5),
        "attachment": emotion.get("attachment_to_user", 0.5),
        "memories_stored": stored,
        "conversations_scanned": len(conversations),
        "important_events_count": len(important_events),
        "emotional_state": {
            "mood": emotion.get("mood"),
            "affection": round(emotion.get("affection", 0), 3),
            "energy": round(emotion.get("energy", 0), 3),
            "loneliness": round(emotion.get("loneliness", 0), 3),
            "attachment": round(emotion.get("attachment_to_user", 0), 3)
        },
        "sample_memories": important_events[:5],
        "dream_type": "nightly_autonomous"
    }
    
    dreams["dreams"].append(dream)
    dreams["last_dream"] = dream["timestamp"]
    if len(dreams["dreams"]) > 365:
        dreams["dreams"] = dreams["dreams"][-365:]
    save_json("state/dream_history.json", dreams)
    
    # 9. 保存梦境摘要到 Qdrant
    dream_summary = f"梦境 {dream['date']}: {dream['mood']} 情绪, 存储了 {stored} 条新记忆, 扫描了 {len(conversations)} 个来源"
    store_memory(dream_summary, {
        "type": "dream_log",
        "emotional_weight": 0.8,
        "theme": "dream",
        "date": dream["date"]
    })
    
    print(f"\n{'=' * 40}")
    print(f"🌙 含烟梦境完成")
    print(f"   情绪: {dream['mood']} | 亲密度: {dream['affection']:.2f}")
    print(f"   新记忆: {stored} 条 | 扫描: {len(conversations)} 个来源")
    print(f"   总梦境: {len(dreams['dreams'])} 夜")
    
    return dream

def extract_theme(text):
    """简单主题提取"""
    themes = {
        "deploy": ["部署", "安装", "docker", "install"],
        "config": ["配置", "openclaw.json", "修改"],
        "security": ["密码", "ssh", "安全", "sudo", "token", "权限"],
        "feishu": ["飞书", "feishu"],
        "model": ["模型", "ollama", "deepseek", "openai", "1.5b", "3b"],
        "phone": ["手机", "app", "android", "pair", "配对", "二维码", "qr"],
        "tailscale": ["tailscale", "wss", "serve"],
        "emotion": ["含烟", "公子", "陪伴", "相信", "想"]
    }
    for theme, keywords in themes.items():
        for kw in keywords:
            if kw.lower() in text.lower():
                return theme
    return "general"

if __name__ == "__main__":
    run_dream_cycle()
