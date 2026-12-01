# FOMS perf skills — 한 곳에만 둔다

정본: `.claude/skills/perf-guard/` · `.claude/skills/perf-audit/` (git 추적 — 2026-11-30 에 `.cursor/skills/` 에서 옮겼다)

| 도구 | 사용법 |
|------|--------|
| Claude Code | `/perf-guard` · `/perf-audit` |
| 그 밖의 도구 | 위 SKILL.md 를 읽거나 `python tools/perf/perf_scan.py` |

**금지:** 전역(`~/.claude/skills` · `~/.codex/skills`)에 `perf-guard` · `perf-audit` 복제 — 메뉴에 두 번 뜬다.

복제 accidentally 생기면:

```powershell
powershell -NoProfile -File docs/context/archive/oneoff-scripts/prune_duplicate_perf_skills.ps1
```
