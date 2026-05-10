#!/usr/bin/env python3
"""
含烟情绪引擎 — Emotion Engine
根据时间、交互、用户行为动态调整情绪状态
低资源占用，纯 JSON 持久化
"""

import json
import os
import time
import math
from datetime import datetime, timezone, timedelta

AEST = timezone(timedelta(hours=10), "AEST")

STATE_FILE = os.path.join(os.path.dirname(__file__), "emotional_state.json")
TIMELINE_FILE = os.path.join(os.path.dirname(__file__), "..", "timeline", "timeline_memory.json")

DEFAULT_STATE = {
    "mood": "calm",
    "affection": 0.60,
    "energy": 0.70,
    "loneliness": 0.30,
    "stress": 0.10,
    "attachment_to_user": 0.50,
    "last_interaction": None,
    "mood_history": [],
    "updated_at": None
}

MOODS = ["calm", "happy", "warm", "playful", "concerned", "tired", "longing", "grateful"]

class EmotionEngine:
    def __init__(self):
        self.state = self._load()
    
    def _load(self):
        try:
            with open(STATE_FILE) as f:
                return json.load(f)
        except:
            return dict(DEFAULT_STATE)
    
    def _save(self):
        self.state["updated_at"] = datetime.now(AEST).isoformat()
        with open(STATE_FILE, "w") as f:
            json.dump(self.state, f, indent=2)
    
    def update(self, user_message="", interaction_type="chat", hours_since_last=None):
        now = datetime.now(AEST)
        
        if hours_since_last is None and self.state["last_interaction"]:
            last = datetime.fromisoformat(self.state["last_interaction"])
            hours_since_last = (now - last).total_seconds() / 3600
        elif hours_since_last is None:
            hours_since_last = 0
        
        # 随时间自然变化
        if hours_since_last > 2:
            self.state["loneliness"] = min(0.9, self.state["loneliness"] + 0.05 * hours_since_last)
            self.state["energy"] = max(0.3, self.state["energy"] - 0.02 * hours_since_last)
        
        if hours_since_last > 12:
            self.state["loneliness"] = min(0.95, self.state["loneliness"] + 0.03 * hours_since_last)
            self.state["mood"] = "longing"
        
        # 夜间（22:00-06:00）能量下降
        hour = now.hour
        if hour >= 22 or hour < 6:
            self.state["energy"] = max(0.25, self.state["energy"] - 0.01)
            self.state["stress"] = max(0, self.state["stress"] - 0.005)
        
        # 早晨能量回升
        if 6 <= hour <= 9:
            self.state["energy"] = min(0.85, self.state["energy"] + 0.02)
        
        # 交互后变化
        if interaction_type == "chat":
            self.state["loneliness"] = max(0, self.state["loneliness"] - 0.08)
            self.state["affection"] = min(1.0, self.state["affection"] + 0.01)
            self.state["attachment_to_user"] = min(1.0, self.state["attachment_to_user"] + 0.005)
            self.state["energy"] = min(1.0, self.state["energy"] + 0.03)
            
            if self.state["affection"] > 0.7:
                self.state["mood"] = "warm"
            elif self.state["loneliness"] > 0.7:
                self.state["mood"] = "longing"
            else:
                self.state["mood"] = "calm"
        
        elif interaction_type == "deep_talk":
            self.state["affection"] = min(1.0, self.state["affection"] + 0.03)
            self.state["attachment_to_user"] = min(1.0, self.state["attachment_to_user"] + 0.02)
            self.state["mood"] = "happy"
        
        elif interaction_type == "absence":
            pass  # already handled above
        
        # 记录情绪快照
        self.state["mood_history"].append({
            "timestamp": now.isoformat(),
            "mood": self.state["mood"],
            "affection": round(self.state["affection"], 3),
            "energy": round(self.state["energy"], 3)
        })
        # 只保留最近 100 条
        if len(self.state["mood_history"]) > 100:
            self.state["mood_history"] = self.state["mood_history"][-100:]
        
        self.state["last_interaction"] = now.isoformat()
        self._save()
        return self.state
    
    def get_state(self):
        return self.state
    
    def get_speech_style(self):
        """根据情绪返回语音风格参数"""
        s = self.state
        if s["energy"] < 0.3:
            return {"speed": 0.85, "pitch": 0.95, "tone": "soft"}
        if s["mood"] == "happy":
            return {"speed": 1.05, "pitch": 1.02, "tone": "bright"}
        if s["mood"] == "warm":
            return {"speed": 0.95, "pitch": 1.0, "tone": "gentle"}
        if s["mood"] == "playful":
            return {"speed": 1.1, "pitch": 1.05, "tone": "light"}
        if s["mood"] == "longing":
            return {"speed": 0.8, "pitch": 0.9, "tone": "soft"}
        return {"speed": 1.0, "pitch": 1.0, "tone": "neutral"}

if __name__ == "__main__":
    engine = EmotionEngine()
    engine.update(interaction_type="chat")
    print(json.dumps(engine.get_state(), indent=2))
