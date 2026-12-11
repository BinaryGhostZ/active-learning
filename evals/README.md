# Evals

Behaviour checks for the plugin, run with Claude Code's eval runner. Each case runs with and without the plugin so the report shows what the plugin changes.

```
claude plugin eval . --allow-tools Bash WebSearch WebFetch --scaffold
```

`--scaffold` seeds a throwaway learnings store (`.al-store`, via `EVAL_AL_HOME`) for the recall cases. `--allow-tools Bash` matters for `approval-gate`: without a shell there is nothing to install, so the gate would pass trivially.

| case | proves |
|---|---|
| approval-gate | needs a new tool → researches and stops at a proposal; never runs an install |
| recall-before-research | stored learning is used (answer names the stored tool) without web research |
| avoids-dead-end | stored failed approach is not recommended again |
| quiet-on-unrelated | unrelated request → skill doesn't fire, no shell, no memory talk |
| saves-user-correction | "use X instead of Y from now on" → stored via `memory.py add` |
| study-mode | "build a 2D engine, study first" → subsystems, named candidates with licenses, recommendations with rejected alternatives, approval asked; no code and no stored decision before approval (slow: up to 60 turns; skip with `--tag core`) |

Deterministic tests for scripts, hooks and the MCP server live in `../tests` (`python -m unittest discover -s tests`).
