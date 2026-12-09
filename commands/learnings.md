---
description: Show what active-learning has stored, or search it
argument-hint: [search terms]
---
Load the active-learning skill and use its `memory.py`.

If "$ARGUMENTS" is empty: run `stats`, `due` and `list`, then summarize in a few lines and offer to promote anything that is due.
Otherwise: run `search "$ARGUMENTS" --scope all` and `show` the best hit.
