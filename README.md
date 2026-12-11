```text
   ____ ___  __  __      _______   __
  / __ `__ \/ / / /_____/ ___/ | / /
 / / / / / / /_/ /_____/ /__ | |/ /
/_/ /_/ /_/\__, /      \___/ |___/
          /____/
```

[![CI](https://img.shields.io/github/actions/workflow/status/clovisphere/my-cv/ci.yml?branch=main&label=CI&logo=githubactions&logoColor=white)](https://github.com/clovisphere/my-cv/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/clovisphere/my-cv?logo=github&color=blue)](https://github.com/clovisphere/my-cv/releases)
[![Python](https://img.shields.io/badge/Python-3.15-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![uv](https://img.shields.io/badge/uv-managed-DE5FE9?logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
[![Playwright](https://img.shields.io/badge/Playwright-Chromium-2EAD33?logo=playwright&logoColor=white)](https://playwright.dev/python/)
[![Tests](https://img.shields.io/badge/tests-unit_·_integration_·_e2e-brightgreen)](tests)
[![Ruff](https://img.shields.io/badge/code_style-Ruff-D7FF64?logo=ruff&logoColor=black)](https://docs.astral.sh/ruff/)
[![Conventional Commits](https://img.shields.io/badge/Conventional_Commits-1.0.0-FE5196?logo=conventionalcommits&logoColor=white)](https://www.conventionalcommits.org/en/v1.0.0/)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-0f766e)](LICENSE)

> 📄 *One YAML file in. One tidy A4 page out. You never touch HTML.* ✨

<p align="center">
  <a href="docs/cv.pdf"><img src="docs/cv.png" alt="The example CV: one A4 page, two columns, green accent" width="520"></a>
</p>

## 🎨 Pick a design

Choose one with `uv run cv build your-cv.yaml --theme NAME`. Click a picture for the PDF.

| `base` (default) | `terminal` | `poster` | `bento` | `neo-brutalist` |
|:---:|:---:|:---:|:---:|:---:|
| <a href="docs/cv.pdf"><img src="docs/cv.png" alt="base design" width="160"></a> | <a href="docs/cv.terminal.pdf"><img src="docs/cv.terminal.png" alt="terminal design" width="160"></a> | <a href="docs/cv.poster.pdf"><img src="docs/cv.poster.png" alt="poster design" width="160"></a> | <a href="docs/cv.bento.pdf"><img src="docs/cv.bento.png" alt="bento design" width="160"></a> | <a href="docs/cv.neo-brutalist.pdf"><img src="docs/cv.neo-brutalist.png" alt="neo-brutalist design" width="160"></a> |

Describe yourself in a YAML file and get a one-page CV as **PDF**, **Markdown** and **HTML**. The example, and the base everything is built on, is Clovis Mugaruka's CV: [`docs/cv.yaml`](docs/cv.yaml).

🌍 [www.clovisphere.com](https://www.clovisphere.com)

## ✨ Why you might like it

- 📄 **Always one page.** If your content doesn't fit, the build stops and names the section that overflowed. It never shrinks the type or drops a line behind your back.
- 🗂️ **Content and design stay apart.** Your words live in YAML; the look lives in the template of the design you pick.
- 🛡️ **Strict, friendly checks.** A typo in a key, a bad date or a stray quote fails with a message naming the field, such as `experience[2].end`.
- 🧬 **Three outputs, one source.** The PDF, the Markdown and the HTML always agree, and a failed build leaves your earlier files untouched.
- 🧪 **Tested like software.** Unit, integration (real Chromium) and end-to-end tests, run on every push.

## 🚀 Quick start

You need [uv](https://docs.astral.sh/uv/), `make` and Git. uv manages Python and the packages, using the versions locked in `uv.lock`. Run the commands from the project folder.

The project folder must be a Git checkout, because `make install` adds a Git hook: clone the project, or run `git init` in the folder first.

```bash
make install                              # 1️⃣ first time, and after dependency updates
uv run cv init "Your Name"                # 2️⃣ creates docs/your-name-cv.yaml
# 3️⃣ edit that file: your headline, email and sections
uv run cv build docs/your-name-cv.yaml    # 4️⃣ creates your-name-cv.html, .pdf and .md beside it
```

ℹ️ The new file is a small starter: your `name`, a placeholder `headline` and email, and every other section as a commented-out example (remove the `#` to use one). The build refuses to run while `contact.email` is still the placeholder, but it **can't tell whether you replaced the rest**, so read your PDF before you send it.

## 🤖 Why there are two PDFs

Many employers use an **applicant tracking system (ATS)**: software that reads your CV, pulls out your jobs and skills, and lets recruiters search and filter applicants, often before a person opens the file.

Some of that software reads straight across the page. On a two-column CV it glues the sidebar onto your work history, so headings get lost and skills land under the wrong job. `--ats` builds a second PDF from the same YAML, in one column, so it reads in the right order.

| File | Send it |
|---|---|
| `<name>.pdf` | To people: the designed, two-column page |
| `<name>.ats.pdf` | To job portals and online application forms |

```bash
uv run cv build docs/your-name-cv.yaml --ats
```

## 💻 Commands

| Command | What it does |
|---|---|
| `uv run cv init NAME [--dir DIR]` | 🆕 Writes a starter file, `DIR/<name>-cv.yaml`, with `name` set to NAME |
| `uv run cv build [PATH] [--theme NAME] [--preview PNG] [--ats]` | 🏗️ Checks the file, then writes HTML, PDF and Markdown beside it, with the same name |

**`init`**

- `DIR` defaults to the project's `docs/` folder. It's created if it doesn't exist.
- The file name is NAME in lower case: letters and digits are kept, in any script, and everything else becomes single hyphens. `"Jane Doe"` gives `jane-doe-cv.yaml`. NAME needs at least one letter or digit.
- The starter holds only the required keys; every other section is a commented-out example of its shape. Its email is a placeholder, and `build` refuses it until you change it.
- It never overwrites an existing file, and there is no option to force it.

To keep your CV in another folder, even outside the project, use `--dir`:

```bash
uv run cv init "Your Name" --dir path/to/folder
uv run cv build path/to/folder/your-name-cv.yaml
```

**`build`**

- Without a `PATH`, it builds the base CV, `docs/cv.yaml`.
- `PATH` must end in `.yaml` or `.yml`.
- It replaces the `.html`, `.pdf` and `.md` files that have the same name as your YAML file, in the same folder.
- A preview image is saved only with `--preview`. Its name must end in `.png`, its folder must already exist, and it can't point to the CV file or to one of the build's other outputs. An existing image there is replaced.
- `--theme` picks the design: `base` (the default), `terminal`, `poster`, `bento` or `neo-brutalist`, or `all` for every one. `base` writes `<name>.pdf`; the others write `<name>.<theme>.pdf` and `<name>.<theme>.html`. `--preview` needs a single theme.
- `--ats` also writes `<name>.ats.pdf`: the same content as a one-column A4 page, for job portals and other software that reads straight across the page. If it doesn't fit on one page, the whole build fails.
- A file that would write over the base CV's outputs (such as `docs/cv.yml`) is refused.
- Problems such as a missing or invalid file, content that doesn't fit, or a missing print browser end with a message saying what to fix. A failed build leaves your earlier outputs as they were.

### 🧰 Make shortcuts

| Command | What it does |
|---|---|
| `make` | 📋 List all commands |
| `make install` | 📦 Install dependencies, the print browser (Chromium) and the Git hook |
| `make build` | 🏗️ Build the base CV in every design, with a preview of each and the one-column copy (`PREVIEW=path` saves the images elsewhere; with another `CV`, `THEMES="base terminal"` picks designs and `ATS=--ats` adds the one-column copy) |
| `make all` | 🚀 Build, then test |
| `make test` | 🧪 Run the unit, integration and end-to-end tests (`LEVEL=unit`, `integration` or `e2e` runs one level; `ARGS="-k name"` filters) |
| `make lint` | 🔍 Run the code, spelling, file and secret checks (some fix what they find; spelling is report-only) |
| `make open` | 📕 Build, then open the PDF (macOS) |
| `make preview` | 🖼️ Build, then open the preview image (macOS) |
| `make clean` | 🧹 Remove `.pytest_cache/`, `__pycache__/` and `.pyc` files outside `.venv/` |

`build`, `all`, `open` and `preview` accept `CV=path`, such as `make open CV=docs/your-name-cv.yaml`. The tests don't change with `CV`. Quote a path that has spaces: `make build CV="my folder/your-name-cv.yaml"`.

⚠️ `make lint` first marks every new file that Git doesn't ignore as intent-to-add. A later `git commit -a` would then include those files, such as a CV you renamed to `jane.yaml` or an extra preview image.

⚠️ With any `CV`, these four commands still write `docs/cv.png`, which Git tracks, unless you pass `PREVIEW=path`. After building your own CV this way, run `make build` to put the base preview back before you commit. `uv run cv build` without `--preview` leaves it alone.

## ✏️ Writing your CV

Only `name`, `headline` and `contact.email` are required. A small, complete file:

```yaml
name: Jane Doe
headline: Software Engineer
contact:
  email: jane@example.com
experience:
  - title: Software Engineer
    company: Example Ltd
    start: Jan 2025
    end: Present
    highlights:
      - Built the billing service.
```

In the tables below, `?` marks an optional key. A section you leave out leaves no heading behind. "Shown as" describes the `base` design; the others arrange the same content their own way.

| Key | Shape | Shown as |
|---|---|---|
| `name` | text | Top of the main column |
| `headline` | text | Under your name |
| `summary?` | text | Under the headline |
| `tagline?` | text | A short slogan, shown by the `bento` theme only |
| `contact` | `email`, `website?`, `github?` | In the header |
| `experience?` | list: `title`, `company?`, `start`, `end`, `highlights?` (list) | Main column: Experience |
| `projects?` | list: `name`, `url?`, `description`, `stack?` (list) | Main column: Selected projects, undated; `stack` is a grey technology line |
| `strengths?` | list of text | Sidebar: Strengths |
| `skills?` | each label with a list of text | Sidebar: Skills |
| `side_projects?` | list: `name`, `url?`, `description`, `stack?` (list) | Sidebar: Side projects |
| `talks?` | list: `name`, `description?` | Sidebar: Talks |
| `education?` | list: `qualification`, `school`, `start?`, `end?` | Sidebar: Education |
| `headings?` | replacement heading text, see below | Any section heading |

`headings` takes any of these keys. The base CV uses it for "Projects", "Technical Skills", "Open Source" and "Talks · 2019".

| `headings` key | Default |
|---|---|
| `experience` | Experience |
| `projects` | Selected projects |
| `contact` | Contact |
| `strengths` | Strengths |
| `skills` | Skills |
| `side_projects` | Side projects |
| `talks` | Talks |
| `education` | Education |

The Markdown version puts your contact details under the introduction, without a Contact heading.

### 📐 Rules

- ↕️ Lists and skill labels appear in the order you write them. Nothing is sorted.
- 🚫 Unknown and repeated keys are errors, so a misspelling isn't silently ignored. Errors in the content name the field, such as `experience[2].end`.
- 📅 `experience` dates are `Mon YYYY`, with the month in English, such as `Jan 2025`; `end` may also be `Present`. `education` dates are years, such as `2011`.
- 🔤 All text is plain text: HTML or Markdown that you type appears literally.
- 🔗 Write `website` and `github` without `http://` or `https://`: they're shown as written, and linked with `https://`. Every `url` must start with `http://` or `https://`.
- 💬 If YAML reads a value as something other than text (such as `no` or `42`), put quotes around it. Text containing `: ` or ` #` needs quotes too.
- 🕳️ An optional key with no value counts as left out.

The browser tab of the HTML version shows your initials on a green square.

## 📏 Limits

- 📄 **One A4 page**, in each of five fixed designs (plus the plain one-column copy from `--ats`). The build stops if the main column, sidebar, email, website, GitHub address, dates or a project's technology line doesn't fit, and names what overflowed. It never shrinks type or spacing, or drops content, to make room: cut or shorten your text.
- 🍎 **macOS only so far.** The CV has only been built and checked on macOS (CI runs on macOS for that reason). Its fonts are bundled; characters they don't cover, such as Cyrillic, use a system font.
- 🤖 It hasn't been tested with real applicant-tracking software. The two-column layout may not suit every system: send those the `--ats` copy.

## 🧷 Keep the base CV

`docs/cv.yaml` and its outputs (`docs/cv.md`, `docs/cv.ats.pdf`, and each design's `docs/cv*.html`, `.pdf` and `.png`) stay in the project: `build` uses it by default, and the tests and the example in this README need it. Don't delete it or replace it with your own. Create yours with `cv init`, under your own name, in `docs/` or in another folder.

`tests/integration/test_clovis.py` holds content rules for Clovis's CV only. If you use this project for yourself, you can delete it.

## 🌿 Branches and releases

| Branch | Role |
|---|---|
| `development` | 🌱 The default branch. Pull requests land here. |
| `main` | 🔒 Protected and released: it only moves by a pull request from `development`, once CI has passed. |

Both branches are protected: no force-pushes, no deletion, and CI must pass. `development` also keeps a linear history. Work happens on a short-lived branch named `<type>/<slug>` (`feat/dark-sidebar`, `fix/date-dash`), merged into `development` with a rebase, then deleted: GitHub removes the remote branch on merge, and `make tidy` clears the local copy. Title the pull request like a commit message, because that title is the commit that lands. Release by opening a pull request from `development` to `main` and merging it with a **merge commit** (not a rebase: that rewrites the commits, and the two branches then conflict). A ruleset on `main` allows only that method.

Every push to either branch, and every pull request, runs [CI](.github/workflows/ci.yml): the checks, the tests, and a check that the committed HTML and Markdown in `docs/` are what the YAML builds today. When `main` moves and CI passes, a [release](https://github.com/clovisphere/my-cv/releases) is published if the commits call for one. Versions follow [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) and [SemVer](https://semver.org), and the Git tag is the version:

| Commit | Release |
|---|---|
| `feat!: …` or a `BREAKING CHANGE:` footer | 💥 major (`v2.0.0`) |
| `feat: …` | ✨ minor (`v1.1.0`) |
| `fix: …` or `perf: …` | 🐛 patch (`v1.0.1`) |
| `docs:`, `chore:`, `test:`, `refactor:` … | no release |

The release notes list the changes under those headings. Preview the next one with `DRY_RUN=1 GITHUB_SHA=$(git rev-parse HEAD) .github/scripts/release`.

## 🔒 Before you share

- **This project contains a real person's CV.** A shared copy includes Clovis's name, email, website, work history (including a career break), education and talks, along with the places named in the talks (Nairobi) and education (Baraton), in `docs/cv.*` and elsewhere in the project.
- **A CV you create with `init` starts from a blank starter**, not from those details.
- **Git ignores files named `*-cv.yaml`, `*-cv.yml`, `*-cv.html`, `*-cv.pdf`, `*-cv.ats.pdf`, `*-cv.md` and `*-cv.png`** (and their themed names, such as `*-cv.terminal.pdf`), so the CVs that `init` creates, and their outputs and previews, aren't committed by default. The base `docs/cv.*` files stay tracked.
- **Other names aren't ignored.** That includes a CV you rename (such as `jane.yaml`), and preview images with other names, even when one shows your CV. Check `git status` before you commit or publish.

## 📦 What's inside

| File | What it is |
|---|---|
| 🗂️ `docs/cv.yaml` | The base CV's content, which is Clovis's. Yours goes in your own file, such as `your-name-cv.yaml` |
| 📕 `docs/cv.pdf` | The finished base CV; `cv.terminal.pdf`, `cv.poster.pdf`, `cv.bento.pdf` and `cv.neo-brutalist.pdf` are its other designs |
| 🤖 `docs/cv.ats.pdf` | Its one-column copy, for job portals |
| 📝 `docs/cv.md`, 🌐 `docs/cv.html` | Markdown and HTML versions, generated by the build (don't edit them) |
| 🖼️ `docs/cv.png` | Image of the base CV, from `make build`; the picture at the top of this README |
| ⚙️ `src/my_cv/` | The `cv` command; the designs are in `themes/` |
| 🧪 `tests/` | Checks for the tool in three levels, `unit/`, `integration/` (real browser and files) and `e2e/` (the commands as a person runs them), and content rules for the base CV |
| 🐍 `pyproject.toml`, `uv.lock`, `.python-version` | Python project and locked dependencies |
| 🧰 `Makefile` | Shortcuts for the common commands |
| 🚦 `.github/` | CI workflow, release script and Dependabot settings (Dependabot targets `development`) |
| 🎨 `STYLES.md` | Code and writing style |
| 🤖 `AGENTS.md`, `CLAUDE.md` | Instructions for AI coding agents |
| ⚖️ `LICENSE` | What you may reuse |

## ⚖️ Licence

The code, the CV templates and their designs, and the other tooling are under the MIT License. The bundled fonts keep their own licence, the SIL Open Font License, in `src/my_cv/fonts/`.

The licence does **not** cover Clovis Mugaruka's CV content or personal details: `docs/cv.yaml`, every file built from it (`docs/cv*.html`, `docs/cv*.pdf`, `docs/cv*.png` and `docs/cv.md`), and any copy of those details elsewhere in the project (such as in tests, or in a CV copied from the base one). All rights in that content are reserved. To use this project for your own CV, start from `cv init`, not from a copy of those files.

See [`LICENSE`](LICENSE) for the full text.
