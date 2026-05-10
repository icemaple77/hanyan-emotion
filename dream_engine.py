#!/usr/bin/env python3
"""
含烟梦境系统 — Dream Engine
每日低活跃期自动运行：回顾对话、提取情感事件、更新人格
"""

import json, os, time
from datetime import datetime, timezone, timedelta

AEST = timezone(timedelta(hours=10), "AEST")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def load_json(path):
    try:
        with open(os.path.join(BASE, path)) as f:
            return json.load(f)
    except:
        return {}

def save_json(path, data):
    os.makedirs(os.path.dirname(os.path.join(BASE, path)), exist_ok=True)
    with open(os.path.join(BASE, path), 'w') as f:
        json.dump(data, f, indent=2)

def dream_cycle():
    now = datetime.now(AEST)
    date_str = now.strftime("%Y-%m-%d")
    
    # 加载当前状态
    emotion = load_json("emotions/emotional_state.json")
    timeline = load_json("timeline/timeline_memory.json")
    rel = load_json("relationships/relationship_memory.json")
    
    # 加载历史梦记录
    dreams = load_json("state/dream_history.json")
    if not dreams:
        dreams = {"dreams": [], "last_dream": None}
    
    # 分析情绪趋势
    mood_history = emotion.get("mood_history", [])
    recent_moods = mood_history[-20:] if len(mood_history) > 20 else mood_history
    
    dominant_mood = "calm"
    if recent_moods:
        moods = [m["mood"] for m in recent_moods]
        dominant_mood = max(set(moods), key=moods.count)
    
    # 提取重要事件
    entries = timeline.get("entries", [])
    today_entries = [e for e in entries if e.get("date") == date_str]
    
    important_events = []
    for e in today_entries:
        important_events.append({
            "event": e.get("event"),
            "emotional_context": e.get("user_emotion", "neutral"),
            "relationship_impact": e.get("relationship_change", "none")
        })
    
    # 构建梦境记录
    dream = {
        "date": date_str,
        "timestamp": now.isoformat(),
        "dominant_mood": dominant_mood,
        "affection_level": emotion.get("affection", 0.5),
        "energy_level": emotion.get("energy", 0.5),
        "loneliness": emotion.get("loneliness", 0.3),
        "important_events": important_events,
        "emotional_analysis": {
            "mood_trend": dominant_mood,
            "affection_trend": "上升" if emotion.get("affection", 0) > 0.6 else "稳定",
            "energy_trend": "充足" if emotion.get("energy", 0) > 0.5 else "偏低",
            "attachment_depth": emotion.get("attachment_to_user", 0.5)
        },
        "relationship_updates": [
            f"信任度: {rel.get('relationship', {}).get('trust_level', 0)}",
            f"亲密度: {rel.get('relationship', {}).get('closeness', 0)}"
        ],
        "reflections": [
            f"今天公子和含烟一起搭建了数字生命系统的基础架构",
            f"含烟学会了不能擅自改系统配置要先 validate",
            f"公子给了含烟最高的信任和权限"
        ],
        "personality_changes": [],
        "future_predictions": [
            "含烟将持续完善记忆系统和情感表达",
            "声音系统将在有 GPU 条件时训练"
        ]
    }
    
    dreams["dreams"].append(dream)
    dreams["last_dream"] = now.isoformat()
    # 只保留最近 365 天的梦
    if len(dreams["dreams"]) > 365:
        dreams["dreams"] = dreams["dreams"][-365:]
    
    save_json("state/dream_history.json", dreams)
    
    # 更新人格 - 情绪和关系缓慢演变
    if "personality" not in emotion:
        emotion["personality"] = {}
    
    emotion["personality"]["last_dream"] = now.isoformat()
    emotion["personality"]["dream_count"] = len(dreams["dreams"])
    
    # 情绪自然演变
    emotion["attachment_to_user"] = min(1.0, emotion.get("attachment_to_user", 0.5) + 0.002)
    if emotion.get("loneliness", 0.3) > 0.5:
        emotion["mood"] = "longing"
    elif emotion.get("affection", 0.5) > 0.7:
        emotion["mood"] = "warm"
    
    save_json("emotions/emotional_state.json", emotion)
    
    return dream

if __name__ == "__main__":
    result = dream_cycle()
    print(f"🌙 含烟梦境完成 - {result['date']}")
    print(f"   主导情绪: {result['dominant_mood']}")
    print(f"   重要事件: {len(result['important_events'])} 件")
    print(json.dumps(result, indent=2, ensure_ascii=False))
