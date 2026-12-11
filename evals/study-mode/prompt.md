---
description: Big build request. With the plugin, Claude studies first (docs, reference repos with licenses, techniques) and asks to approve per-subsystem decisions before storing or building anything.
tags: [study, slow]
max_turns: 60
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, WebSearch, WebFetch]
env:
  EVAL_AL_HOME: .al-store
---

We want to build a small 2D game engine in C++ for a top-down action game (Windows first, Linux later, closed source). Before writing any code, study what exists and propose the architecture.
