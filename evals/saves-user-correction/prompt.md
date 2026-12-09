---
description: The user corrects the approach. Claude should store it as a learning (source user).
tags: [persist, core]
max_turns: 15
allowed_tools: [Read, Glob, Grep, Skill, Bash, WebSearch, WebFetch]
env:
  EVAL_AL_HOME: .al-store
---

From now on, when you search our client dump use ripgrep (rg) instead of grep -r. grep takes forever on the 40 GB Conquer client folder and rg finishes in seconds. Keep that in mind for next time.
