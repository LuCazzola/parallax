<p align="center"><img src="assets/logo.svg" alt="Parallax logo" width="120"></p>

# Parallax

> **parallax**, *noun*: the effect by which the position of an object seems to change when it is
> looked at from different positions.
> ([Cambridge Dictionary](https://dictionary.cambridge.org/dictionary/english/parallax))

Docs for humans and agents that always follow the code.

## Your repo, seen from two positions

The object is your project, and it is seen from two positions. One is your agent's, working in
the code and changing more of it than you can read. The other is yours: your understanding of what
is going on, the picture you supervise through. Left alone, the two drift apart.

The moment your expectations are not met, when you think "that's not how I imagined it", is worth
inspecting. It might be a stale page, a real bug, a design flaw, or a misunderstanding. Parallax is
a Claude Code plugin that gives your repo docs that make those moments visible, and gives each one
somewhere to go.

## The hard rule

**The code is the oracle, docs follow, and neither implies correctness.**

- When docs and code disagree, the page changes. No skill ever changes code to match a doc.
- If the code is buggy, the docs describe the buggy behaviour. A strange behaviour written in
  plain words is easier to question.
- Docs are leads. Agents check a claim in the code before relying on it.

## Install

```text
/plugin install parallax --marketplace LuCazzola/parallax
```

If that form isn't available yet, use the two-step install:

```text
/plugin marketplace add LuCazzola/parallax
/plugin install parallax@parallax
```

The automatic hook was tested on Claude Code 2.1.319.

Then, in the repo you want to document:

```text
/parallax:init
```

Preview the docs at any time. This needs only Python:

```bash
python3 docs/parallax/tools/serve.py
```

## What you get

Your repo's docs split by who reads them:

| Guide | For | Holds |
|---|---|---|
| **User Guide** | People supervising the system | Design decisions and their consequences, so you can check them against your own picture |
| **Agent Guide** | Agents doing the work | Code map, recipes, testing, glossary |
| **API** | Both | Reference generated from the code |

Plus an MkDocs Material site with a dark mode and colour-coded, zoomable diagrams, and a docs
check that needs no AI.

The User Guide can show more than text and still pictures. A page declares a block in a few lines
of YAML, and the site draws it with no library:

- `flow` and `states`: steps or states the reader clicks, with variants to switch between.
- `plot`: a rule of the code as a curve, with one slider.
- `compare`: before and after under one slider. `tabs`: the same thing in two forms.
- `media`: a clip or picture that a script of your repository makes.

A page about a sequence is told as a story: the figure stays in view while you scroll, and the
step you read lights up. The docs check validates each block and each path it cites.

## After a plugin update

Run `/parallax:init` again in a repository that has the docs. It compares each installed file with
the plugin's templates and shows three lists: the same, changed by you, new or changed in the
templates. It replaces only what you accept, shows a diff for a file you changed, and lists the
pages that fall short of the current writing rules. No page is rewritten before you decide.

## The skills

| Skill | Runs | Does |
|---|---|---|
| `parallax:init` | Once, by you | Builds the docs, or ports yours after showing you the mapping. Asks where to host them |
| `parallax:sync` | Automatically after code changes | Moves pages to what the code does now, with the smallest edit |
| `parallax:dive` | When sync doubts something, or when you ask | Sends a read-only diver to ask whether what docs and code agree on looks like a bug. Also the whole-repo health check |
| `parallax:gap` | When your picture differs from the docs | Reads the code and decides: stale doc, real issue, design flaw, or misunderstanding |

`sync` fires through a hook: when an agent finishes a turn in which code changed, it is sent to
sync once per change. The hook says nothing when the docs changed with the code, and nothing in a
session nobody watches (`claude -p`, a scheduled agent): there the agent's own instructions run the
sync, and a reminder would replace the session's last message. What counts as code is every tracked
file outside `docs/`, plus new files under a source root; the `code` key of `parallax.toml` narrows it. Every skill except `setup` applies only to repos with `docs/parallax/parallax.toml`,
so nothing changes anywhere else.

## What setup changes in your repo

Everything Parallax builds lives in `docs/parallax/`: the pages, the site config, the scripts and the
settings. Your repo root stays as it was. Only two things sit outside that folder:

- A short block in `CLAUDE.md`, between `parallax` markers, so agents without the plugin get the rule
- `.github/workflows/docs.yml`, if you host with GitHub Actions

Reasons the agent inferred are marked "Inferred, not confirmed" until you confirm them.

## Tickets moved out

Up to 0.5.0 parallax also kept tickets. They now belong to
[meridian](https://github.com/LuCazzola/meridian), a separate plugin for development rules and
tickets. Parallax works without it: when `gap` or `dive` finds something worth keeping, it files
it through meridian if the repo has it, and otherwise reports it to you. A repo set up with an
older parallax keeps its ticket scripts until `meridian:init` moves them.

## Hosting

Setup asks. GitHub Actions is recommended; local (`serve.py`, above) and your own host also work.
On a private repo, Pages needs a paid plan, and the site is normally public unless you are on
Enterprise, so setup warns you first.

## Requirements

- Claude Code
- Python 3.11+ and `git` (below 3.11 the hook stays silent and the checks don't run)
- `uv` is optional and speeds up the first preview; Docker is never required

API reference generation is Python first; other languages are best effort.

## Development

```bash
python3 -m unittest discover -s test
bash test/test_templates.sh          # needs Docker, for this repo's tests only
```

`test/scenarios/` holds the pressure scenarios used to prove each skill against a baseline.

After a change to a file under `templates/`, run `python3 scripts/compare.py --record`: it stores
the hashes of this version's templates in `templates.lock.json`, which `init` uses to tell a file
nobody changed from one the user changed. A test fails when the lock is behind. `CHANGELOG.md`
has what changed in each release.

## License

MIT
