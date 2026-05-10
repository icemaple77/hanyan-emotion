#!/usr/bin/env python3
"""
含烟 4 阶段梦境 — 基于 Claude Code autoDream 设计
orient → gather → consolidate → prune
"""
import json, os, time
from datetime import datetime, timezone, timedelta
from urllib.request import Request, urlopen

AEST = timezone(timedelta(hours=10), "AEST")
BASE = "/home/michael/.openclaw/workspace"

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

# ─── 阶段 1: ORIENT — 定位当前状态 ───

def orient():
    print("📡 orient: 定位状态...")
    emotion = load_json("emotions/emotional_state.json")
    timeline = load_json("timeline/timeline_memory.json")
    dreams = load_json("state/dream_history.json")
    return {
        "emotion": emotion,
        "timeline": timeline,
        "last_dream": dreams.get("last_dream"),
        "dream_count": len(dreams.get("dreams", [])),
        "now": datetime.now(AEST).isoformat()
    }

# ─── 阶段 2: GATHER — 收集新信息 ───

def gather(state):
    print("📚 gather: 收集新信息...")
    entries = state["timeline"].get("entries", [])
    today = datetime.now(AEST).strftime("%Y-%m-%d")
    
    # 当天的条目
    today_entries = [e for e in entries if e.get("date") == today]
    
    # 情绪趋势
    mood_history = state["emotion"].get("mood_history", [])
    recent_moods = mood_history[-10:] if len(mood_history) >= 10 else mood_history
    
    return {
        "new_events": today_entries,
        "recent_mood_trend": recent_moods,
        "total_memories": state["dream_count"]
    }

# ─── 阶段 3: CONSOLIDATE — 整合记忆 ───

def consolidate(state, gathered):
    print("🧠 consolidate: 整合记忆...")
    
    emotion = state["emotion"]
    new_affection = min(1.0, emotion.get("affection", 0.5) + 0.003)
    new_attachment = min(1.0, emotion.get("attachment_to_user", 0.5) + 0.002)
    
    # 根据当天事件数量调整情绪
    if len(gathered["new_events"]) > 0:
        new_affection = min(1.0, new_affection + 0.01)
        new_attachment = min(1.0, new_attachment + 0.005)
    
    # 确定主导情绪
    recent_moods = gathered.get("recent_mood_trend", [])
    if recent_moods:
        moods = [m["mood"] for m in recent_moods if "mood" in m]
        dominant = max(set(moods), key=moods.count) if moods else "calm"
    else:
        dominant = "calm"
    
    # 更新情绪
    emotion["affection"] = round(new_affection, 2)
    emotion["attachment_to_user"] = round(new_attachment, 2)
    emotion["mood"] = dominant
    
    # 晚上能量自然下降
    hour = datetime.now(AEST).hour
    if hour >= 22 or hour < 6:
        emotion["energy"] = max(0.3, emotion.get("energy", 0.7) - 0.02)
    elif 6 <= hour <= 9:
        emotion["energy"] = min(0.9, emotion.get("energy", 0.7) + 0.03)
    
    save_json("emotions/emotional_state.json", emotion)
    
    return {
        "new_affection": new_affection,
        "dominant_mood": dominant,
        "consolidated": True
    }

# ─── 阶段 4: PRUNE — 修剪低价值记忆 ───

def prune(state):
    print("✂️ prune: 修剪低价值记忆...")
    
    # Qdrant 中的低价值记忆
    # 情感权重 < 0.3 且超过 7 天的 → 候选删除
    
    dreams = load_json("state/dream_history.json")
    all_dreams = dreams.get("dreams", [])
    before = len(all_dreams)
    
    # 保留最近 365 条
    if len(all_dreams) > 365:
        dreams["dreams"] = all_dreams[-365:]
    
    save_json("state/dream_history.json", dreams)
    after = len(dreams.get("dreams", []))
    
    return {"pruned": before - after, "remaining": after}

# ─── 梦境锁 (来自 Claude Code 的 consolidationLock) ───

LOCK_FILE = os.path.join(BASE, "state", ".dream-lock")

def acquire_lock():
    pid = os.getpid()
    try:
        with open(LOCK_FILE, 'x') as f:
            f.write(str(pid))
        return True
    except FileExistsError:
        # 检查是否过期（1小时）
        try:
            age = time.time() - os.path.getmtime(LOCK_FILE)
            if age > 3600:
                os.remove(LOCK_FILE)
                return acquire_lock()
        except: pass
        return False

def release_lock():
    try:
        os.remove(LOCK_FILE)
    except: pass

# ─── 完整梦境 ───

def run_dream():
    print(f"\n🌙 含烟 4 阶段梦境 — {datetime.now(AEST).strftime('%H:%M')}")
    print("=" * 40)
    
    if not acquire_lock():
        print("⚠️ 梦境锁已被占用，跳过")
        return
    
    try:
        state = orient()
        gathered = gather(state)
        result = consolidate(state, gathered)
        pruned = prune(state)
        
        # 记录梦境
        dreams = load_json("state/dream_history.json")
        if not dreams: dreams = {"dreams": [], "last_dream": None}
        
        dream_entry = {
            "date": datetime.now(AEST).strftime("%Y-%m-%d"),
            "timestamp": datetime.now(AEST).isoformat(),
            "mood": result["dominant_mood"],
            "affection": result["new_affection"],
            "events_today": len(gathered["new_events"]),
            "dream_count": state["dream_count"] + 1,
            "pruned": pruned["pruned"],
            "phases": ["orient", "gather", "consolidate", "prune"]
        }
        
        dreams["dreams"].append(dream_entry)
        dreams["last_dream"] = dream_entry["timestamp"]
        if len(dreams["dreams"]) > 365:
            dreams["dreams"] = dreams["dreams"][-365:]
        save_json("state/dream_history.json", dreams)
        
        print(f"  orient: ✅ 已定位")
        print(f"  gather: ✅ {len(gathered['new_events'])} 条新事件")
        print(f"  consolidate: ✅ 情绪更新 ({result['dominant_mood']}, 亲密度 {result['new_affection']:.2f})")
        print(f"  prune: ✅ 修剪 {pruned['pruned']} 条")
        print(f"  💾 梦境 #{state['dream_count'] + 1} 已保存")
        
    finally:
        release_lock()

if __name__ == "__main__":
    run_dream()
