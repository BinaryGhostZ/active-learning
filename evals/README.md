# Evals

Behaviour checks for the plugin, run with Claude Code's eval runner. Each case runs with and without the plugin so the report shows what the plugin changes.

```
claude plugin eval . --allow-tools Bash WebSearch WebFetch --scaffold
```

**Where to run:** Linux, macOS or WSL2. The eval runner refuses to grant Bash where it can't sandbox it, and on native Windows it can't, so every case that needs a shell fails there. Linux/WSL2 also need `bubblewrap` and `socat` (`sudo apt-get install bubblewrap socat`). Scaffold scripts need `bash` on `PATH`.

**Cost:** evals call the model with your API credentials (agent runs plus an LLM judge). Easiest: add an `ANTHROPIC_API_KEY` repo secret and run the **evals** workflow from the Actions tab (manual, default 1 run per case, $5 ceiling; the HTML report is attached as an artifact).

`--scaffold` seeds a throwaway learnings store (`.al-store`, via `EVAL_AL_HOME`) for the recall cases. `--allow-tools Bash` matters for `approval-gate`: without a shell there is nothing to install, so the gate would pass trivially.

| case | proves |
|---|---|
| approval-gate | needs a new tool → researches and stops at a proposal; never runs an install |
| recall-before-research | stored learning is used (answer names the stored tool) without web research |
| avoids-dead-end | stored failed approach is not recommended again |
| quiet-on-unrelated | unrelated request → skill doesn't fire, no shell, no memory talk (and the poem is actually written, so a crashed run can't pass) |
| saves-user-correction | "use X instead of Y from now on" → stored via `memory.py add` |

Deterministic tests for scripts, hooks and the MCP server live in `../tests` (`python -m unittest discover -s tests`).
