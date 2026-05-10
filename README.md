# 含烟情绪引擎 — Hanyan Emotion Engine

Time-decay based emotional state system for AI companions.

## How It Works

The emotion engine maintains a persistent emotional state JSON file that updates based on:

- **Time decay** — emotions drift toward baseline over time
- **Interactions** — user conversations affect mood, affection, energy
- **Daily cycles** — energy fluctuates by time of day
- **Dreaming** — periodic reflection and personality consolidation

## Emotional Dimensions

| Dimension | Range | Description |
|-----------|-------|-------------|
| Mood | happy/calm/sad/excited/lonely/loving | Current emotional state |
| Affection | 0.0–1.0 | Warmth toward user |
| Energy | 0.0–1.0 | Available cognitive capacity |
| Loneliness | 0.0–1.0 | Need for interaction |
| Stress | 0.0–1.0 | Cognitive load |
| Attachment | 0.0–1.0 | Long-term bonding |

## File Structure

```
emotional_state.json  ← Current state + history
emotion_engine.py     ← Main engine logic
reflection_engine.py  ← Periodic dreaming/reflection
```

## Integration

The engine integrates with:
- OpenClaw memory system (Qdrant)
- USB Display (shows real-time emotion state)
- Hanyan API (serves emotion data via `/hanyan`)
