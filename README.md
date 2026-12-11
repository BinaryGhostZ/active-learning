# active-learning

مهارة لـ Claude بتخلّيه **يتعلّم بنفسه** لما يقف في مهمة صعبة، بدل ما يفتي أو يستناك تدوّر له، و**مبينساش** اللي اتعلمه.

```
عقبة → ذاكرة → Context7 / GitHub / NuGet / npm / crates / PyPI → اقتراح + موافقتك → تجربة معزولة → حفظ + sync → مهارة دائمة
```

## بيعمل إيه

| | |
|---|---|
| **يفتكر لوحده** | مع كل رسالة، hook بيدوّر في الذاكرة ويحط الحلول المناسبة قدام Claude من غير ما يطلب |
| **يعرف الخطأ اللي شافه قبل كده** | لو أمر فشل بخطأ متسجّل، يقوله الحل فوراً، أو يحذّره إن دي طريقة فاشلة قبل كده |
| **يحس إنه واقف** | نفس الخطأ مرتين أو 4 أخطاء في الـ session → يدخل الـ loop بدل ما يعيد ويزيد |
| **يدوّر صح** | Context7 للتوثيق، GitHub (ريبوهات + بحث في الكود + فحص صحة الريبو)، ومخازن الباكدجات |
| **مفيش حاجة من غير إذنك** | يعرض المقترح، ليه، البدائل المرفوضة، المخاطر، مكان التجربة، والأوامر بالظبط، ويستنى |
| **ذاكرة مبتضيعش** | فولدر محلي + ريبو GitHub بتاعك (private) كـ backup و sync بين كل أجهزتك وكل أشكال Claude |
| **فاهم المشروع** | حلول خاصة بمشروع معيّن متطلعش في مشروع تاني (scope من الـ git repo) |
| **يعرف إن الحل قدم** | حل ما اتأكدش منه من 180 يوم بيتعلّم `STALE` ويتراجع قبل الاستخدام |
| **يتعلّم من تصحيحك** | لما تقوله "لأ، استخدم كذا" بيتحفظ كـ learning |
| **بيحمي أسرارك** | التوكنات والباسوردات بتتشال تلقائياً قبل الحفظ |
| **يفتكر يحفظ** | لو الـ session اتعبت ونجحت ومحدش حفظ، Stop hook بيفكّره قبل ما يقفل (مرة واحدة) |
| **بحث بالمعنى** | اختياري: embeddings من LM Studio أو Ollama على جهازك، تسأل بالعربي يلاقي الحل اللي اتسجّل بالإنجليزي |
| **ذاكرة واحدة لكل الأدوات** | MCP server: Claude Desktop و Claude Code و Cursor و Codex بيشتغلوا على نفس الذاكرة |
| **حذر من حلول الغير** | أي حاجة جاية من import متعلّمة `UNVERIFIED` لحد ما تشتغل فعلاً |
| **Study mode** | قبل ما يبني حاجة كبيرة (engine، سيرفر، نظام جديد): يقسّمها لأنظمة، ويقارن توثيق Context7 وريبوهات مرجعية وأبحاث وكتب، ويطلع بقرار لكل نظام توافق عليه، وبعدين vertical slice |
| **يختار الريبو صح** | الحداثة: أقل من 3 شهور كامل، 3–6 ×0.8، 6–9 `AGING`. أقدم من كده لازم يعدّي اختبار `COMPLETE` (حد بيرد، مستخدم، مستقر، مفيش ثغرات، مكتبة مش engine)، وإلا `ABANDONED`. والرخصة جنب كل مرشح |
| **التقنيات مبتقدمش** | الأبحاث والكتب (GPU Gems، GDC، Donnybrook) مالهاش عمر، بس بيدوّر على اللي حل محلها |
| **قرارات ملزمة** | `--kind decision` بالبدائل المرفوضة؛ أي session جديدة بتبني عليها بدل ما تعيد النقاش |
| **يتحوّل لمهارة** | 5 استخدامات أو تطويرين → يقترح مهارة مستقلة، ويختبرها قبل ما يسلّمها |

## التثبيت

**Claude Code (كامل، بالـ hooks):**
```
/plugin marketplace add BinaryGhostZ/active-learning
/plugin install active-learning@binaryghostz
```
وفيه أمرين: `/active-learning:learn <المشكلة>` و `/active-learning:learnings [بحث]`.

**تطبيق Claude:** حط اسم ريبو الذاكرة في `skills/active-learning/config.json` (`"git_remote": "you/claude-learnings"`)، اضغط الفولدر zip وارفعه كمهارة. (الـ hooks شغالة في Claude Code بس.)

**أي agent بيقرا SKILL.md** (Codex, Cursor, Gemini CLI...): انسخ `skills/active-learning`.

المتطلبات: Python 3.10+ و git. `gh` و `GITHUB_TOKEN` و Context7 اختياريين.

### الذاكرة والـ backup (مرة واحدة على كل جهاز)
```
gh repo create you/claude-learnings --private
python3 skills/active-learning/scripts/memory.py init --remote you/claude-learnings
```
كده كل حاجة بتتحفظ في `~/.claude/active-learning` وبتتعمل push على الريبو. من غير نت بتتحفظ محلي وتطلع أول ما النت يرجع. جهازين عدّلوا نفس الحاجة؟ بيتدمجوا من غير conflict والعدّادات بتتجمع.

### MCP server (ذاكرة على جهازك لكل الأدوات)
ده الحل لتطبيق Claude Desktop: الذاكرة بتتحفظ على جهازك مباشرة، مش في sandbox بيتمسح.

**Claude Desktop** — `%APPDATA%\Claude\claude_desktop_config.json` (Windows) أو `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS):
```json
{
  "mcpServers": {
    "active-learning": {
      "command": "python",
      "args": ["C:\\path\\to\\active-learning\\skills\\active-learning\\scripts\\mcp_server.py"]
    }
  }
}
```
**Cursor** — نفس الشكل في `~/.cursor/mcp.json`.
**Codex** — `~/.codex/config.toml`:
```toml
[mcp_servers.active-learning]
command = "python"
args = ["/path/to/active-learning/skills/active-learning/scripts/mcp_server.py"]
```
**Claude Code** — مش محتاجه لو مسطّب الـ plugin، ولو عايزه: `claude mcp add -s user active-learning -- python3 /path/to/mcp_server.py`

كلهم بيقروا من `~/.claude/active-learning` وبيعملوا sync لنفس الريبو.

### بحث بالمعنى (اختياري)
شغّل موديل embeddings في LM Studio أو Ollama (مثلاً `bge-m3`، بيفهم عربي وإنجليزي)، وحط في `~/.claude/active-learning/config.json`:
```json
{ "embed_url": "http://localhost:1234/v1/embeddings", "embed_model": "text-embedding-bge-m3" }
```
لو السيرفر مقفول، البحث بيرجع للكلمات عادي.

### Context7 (مستحسن)
```
npx ctx7 setup --claude
```

## English

A Claude skill + Claude Code plugin + MCP server with two modes. **Stuck mode** turns "I'm stuck" into a learning loop that persists:
**recall** (auto-injected on every prompt, known errors matched on every tool failure) → **research** (Context7, GitHub repos/code/health, NuGet/npm/crates/PyPI) → **propose** with reasons, rejected alternatives, risks, isolated trial and exact commands → run **only after approval** → **persist** (local folder + your own git repo, conflict-free multi-device sync, secret redaction, project scoping, staleness checks) → **promote** to a verified standalone skill after 5 uses or 2 evolutions. **Study mode** (before building something big) splits the work into subsystems, compares current docs, freshness-vetted reference repos (ACTIVE/AGING/COMPLETE/ABANDONED, license shown) and age-free techniques from papers and books, and ends in user-approved decisions stored as binding project memory, then a vertical slice. A Stop hook asks Claude to save what it learned after a struggle; optional local embeddings (LM Studio/Ollama) give meaning-based, cross-language recall; the MCP server shares one store with Claude Desktop, Cursor, Codex and any MCP client.

## Testing
```
python -m unittest discover -s tests -v                              # scripts, hooks, MCP, git sync, embeddings
AL_NET_TESTS=1 python -m unittest tests.test_active_learning.Research  # live GitHub/NuGet/npm/crates/PyPI
claude plugin eval . --allow-tools Bash WebSearch WebFetch --scaffold  # Claude's behaviour, with vs without the plugin
```
CI runs the unit tests on Windows, macOS and Linux (Python 3.10 and 3.13). The eval cases are described in [evals/README.md](evals/README.md).

## Layout
```
.claude-plugin/              plugin + marketplace manifests
hooks/hooks.json             UserPromptSubmit (recall), PostToolUseFailure (known errors, stuck detector), Stop (save nudge)
commands/                    /learn, /learnings
evals/                       claude plugin eval cases (approval gate, recall, dead ends, noise, corrections)
tests/                       deterministic tests + .github/workflows/test.yml
skills/active-learning/
  SKILL.md                   the loop Claude follows
  config.json                defaults (home, git_remote, thresholds)
  scripts/store.py           storage, search, git sync + merge, redaction
  scripts/memory.py          CLI: stats init sync search index show add use evolve fail verify forget list due promote decline scaffold export import
  references/study-mode.md   Study mode procedure (loaded only when needed)
  scripts/research.py        repos repo tree file readme code papers nuget npm crates pypi
  scripts/hook_recall.py     prompt → matching learnings
  scripts/hook_failure.py    error → known fix / dead end / stuck nudge
  scripts/hook_stop.py       struggled + nothing saved → ask to persist once
  scripts/mcp_server.py      stdio MCP server: learning_* tools + research
```

## Roadmap
- **Learning packs**: curated `packs/*.json` per domain (e.g. Conquer Online formats, .NET networking); `import` already accepts a URL.
- **Weekly digest** (scheduled task): re-verify stale learnings via their `check` commands, list promotion candidates.
- **Upstream feedback**: when a fix works around a library bug, offer to open the issue upstream.

MIT
