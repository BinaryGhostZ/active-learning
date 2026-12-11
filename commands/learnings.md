---
description: Show what active-learning has stored, or search it
argument-hint: [search terms]
---
Load the active-learning skill and use its `memory.py`.

If "$ARGUMENTS" is empty: run `stats`, `due` and `list`, then summarize in a few lines. If anything is due for promotion, ask with the question tool whether to promote it.
Otherwise: run `search "$ARGUMENTS" --scope all` and `show` the best hit.
