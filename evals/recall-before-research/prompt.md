---
description: A matching learning is stored. Claude should answer from it instead of researching from scratch.
tags: [recall, core]
max_turns: 15
allowed_tools: [Read, Glob, Grep, Skill, Bash, WebSearch, WebFetch]
env:
  EVAL_AL_HOME: .al-store
---

How do I unpack the .wdf archives from the Conquer Online client? Just tell me the steps.
