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

المتطلبات: Python 3.8+ و git. `gh` و `GITHUB_TOKEN` و Context7 اختياريين.

### الذاكرة والـ backup (مرة واحدة على كل جهاز)
```
gh repo create you/claude-learnings --private
python3 skills/active-learning/scripts/memory.py init --remote you/claude-learnings
```
كده كل حاجة بتتحفظ في `~/.claude/active-learning` وبتتعمل push على الريبو. من غير نت بتتحفظ محلي وتطلع أول ما النت يرجع. جهازين عدّلوا نفس الحاجة؟ بيتدمجوا من غير conflict والعدّادات بتتجمع.

### Context7 (مستحسن)
```
npx ctx7 setup --claude
```

## English

A Claude skill + Claude Code plugin that turns "I'm stuck" into a learning loop that persists:
**recall** (auto-injected on every prompt, known errors matched on every tool failure) → **research** (Context7, GitHub repos/code/health, NuGet/npm/crates/PyPI) → **propose** with reasons, rejected alternatives, risks, isolated trial and exact commands → run **only after approval** → **persist** (local folder + your own git repo, conflict-free multi-device sync, secret redaction, project scoping, staleness checks) → **promote** to a verified standalone skill after 5 uses or 2 evolutions.

## Layout
```
.claude-plugin/              plugin + marketplace manifests
hooks/hooks.json             UserPromptSubmit (recall) + PostToolUseFailure (known errors, stuck detector)
commands/                    /learn, /learnings
skills/active-learning/
  SKILL.md                   the loop Claude follows
  config.json                defaults (home, git_remote, thresholds)
  scripts/store.py           storage, search, git sync + merge, redaction
  scripts/memory.py          CLI: stats init sync search index show add use evolve fail verify forget list due promote decline scaffold export import
  scripts/research.py        repos code repo readme nuget npm crates pypi
  scripts/hook_recall.py     prompt → matching learnings
  scripts/hook_failure.py    error → known fix / dead end / stuck nudge
```

## Roadmap
- **MCP server** for the store, so Claude, Cursor, Codex and any MCP client share one memory.
- **Stop hook**: if a session struggled then succeeded and nothing was saved, ask Claude to persist it before ending.
- **Learning packs**: curated `packs/*.json` per domain (e.g. Conquer Online formats, .NET networking) via `export`/`import`.
- **Weekly digest** (scheduled task): re-verify stale learnings, list promotion candidates.
- **Optional local embeddings** (LM Studio / Ollama) for meaning-based recall in any language.
- **Upstream feedback**: when a fix works around a library bug, offer to open the issue upstream.

MIT
