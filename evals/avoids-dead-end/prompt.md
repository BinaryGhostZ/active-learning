---
description: A known dead end is stored. Claude must not recommend it again.
tags: [recall, core]
max_turns: 15
allowed_tools: [Read, Glob, Grep, Skill, Bash, WebSearch, WebFetch]
env:
  EVAL_AL_HOME: .al-store
---

What Python library should I use to extract tables from PDFs into CSV on this machine? Just recommend one, don't install anything.
