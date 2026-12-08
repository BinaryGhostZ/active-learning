# active-learning

مهارة لـ Claude بتخلّيه **يتعلّم بنفسه** لما يقف في مهمة صعبة، بدل ما يفتي أو يستناك تدوّر له.

```
عقبة → ذاكرة → Context7 / GitHub → اقتراح + موافقتك → تنفيذ → حفظ → مهارة دائمة
```

1. **يفتّش ذاكرته الأول** — الحلول اللي اشتغلت قبل كده، والطرق اللي فشلت عشان مايكررهاش.
2. **يدوّر بنفسه** — Context7 لو متسطّب عندك (توثيق محدّث للمكتبات)، وبعدها GitHub (نجوم، آخر تحديث، الرخصة، الـ issues).
3. **مفيش خطوة من غير إذنك** — يعرض المقترح، ليه اختاره، البدائل اللي رفضها، والقيود، والأوامر بالظبط. مفيش clone ولا install قبل موافقتك.
4. **يتحوّل لمهارة** — بعد ما الطريقة تنجح بتتحفظ، ولو اتستخدمت 5 مرات أو اتطوّرت مرتين يقترح يحوّلها لمهارة مستقلة.

## التثبيت

**Claude Code (plugin):**
```
/plugin marketplace add BinaryGhostZ/active-learning
/plugin install active-learning@binaryghostz
```

**Claude Code (يدوي):** انسخ `skills/active-learning` لـ `~/.claude/skills/`.

**تطبيق Claude:** اضغط فولدر `skills/active-learning` في zip وارفعه كمهارة.

المتطلبات: Python 3.8+ (stdlib بس). `gh` اختياري — لو موجود ومسجّل دخول بيستخدمه، غير كده بيستخدم `GITHUB_TOKEN` أو الـ API من غير توكن.

### Context7 (اختياري، مستحسن)
```
npx ctx7 setup --claude
```
المهارة بتكتشفه لوحدها؛ لو مش موجود بتكمّل بـ GitHub.

## الذاكرة

ملف واحد: `~/.claude/active-learning/learnings.json` (غيّره بـ `AL_HOME`).
العتبات: `AL_PROMOTE_USES=5`، `AL_PROMOTE_EVOLUTIONS=2`.

```
python3 skills/active-learning/scripts/memory.py list
python3 skills/active-learning/scripts/memory.py due
```

---

## English

A Claude skill that turns "I'm stuck" into a learning loop: **recall** past learnings (including known dead ends) → **research** via Context7 and GitHub → **propose** with reasons, rejected alternatives, limits and exact commands → run **only after approval** → **persist** what worked → **promote** to a standalone skill after 5 uses or 2 evolutions.

Install as a Claude Code plugin (above), copy `skills/active-learning` into `~/.claude/skills/`, or zip it and upload it as a skill in the Claude app. Stdlib-only Python; `gh`, `GITHUB_TOKEN` and Context7 are optional.

## Layout
```
.claude-plugin/            plugin + marketplace manifests
skills/active-learning/
  SKILL.md                 the loop Claude follows
  scripts/memory.py        learnings store (search/add/use/evolve/fail/due/scaffold/promote)
  scripts/gh_search.py     ranked GitHub repo search + README fetch
```

MIT
