# Agent instructions

A command-line tool, `cv`, that turns a YAML file into a one-page CV (HTML, PDF and Markdown). `docs/cv.yaml` is Clovis Mugaruka's CV: the base of the project and its only example.

| Where | What |
|---|---|
| `src/my_cv/schema.py` | What a CV file may contain, and how it's loaded |
| `src/my_cv/themes/` | One HTML and CSS template per design |
| `src/my_cv/markdown.html.j2` | The unstyled page the Markdown is written from |
| `src/my_cv/fonts/` | Bundled fonts and their licenses |
| `src/my_cv/ats.html.j2` | The one-column page that `cv build --ats` prints |
| `src/my_cv/render.py` | Rendering, and writing the output files |
| `src/my_cv/pdf.py` | Printing, Markdown, preview and the overflow check |
| `src/my_cv/cli.py` | The `cv init` and `cv build` commands |
| `src/my_cv/starter.yaml` | The file `cv init` writes: required keys, and every section as a commented-out example |

Run `make` to list the commands; `make all` builds the base CV and runs the tests; `make lint` runs the pre-commit checks, some of which edit files, so reread what you changed. Manage dependencies with `uv add` and `uv remove` (`--dev` for test tools), and keep `uv.lock` in step; don't use `pip`.

Follow `STYLES.md` for code and writing style. `README.md` describes the commands and every YAML key; keep it in step with the code.

## Tool rules
- Never delete, replace or rename `docs/cv.yaml` or its outputs, `docs/cv.html`, `docs/cv.pdf`, `docs/cv.ats.pdf`, `docs/cv.md` and `docs/cv.png` (the preview, written by `make build`); a build updates the outputs. Another person's CV is added beside them under its own name (`cv init`).
- `docs/cv.yaml` is the source. Never edit `cv.html`, `cv.pdf`, `cv.ats.pdf`, `cv.md` or `cv.png` by hand: they're generated.
- `cv init` writes a blank starter (`src/my_cv/starter.yaml`), never a copy of the base CV, and never overwrites a file; a failed build leaves earlier outputs as they were.
- A build of any other CV fails while its `contact.email` is still the base CV's or the starter's placeholder.
- Content lives in YAML and the design in the template. Only `name`, `headline` and `contact.email` are required, and an absent section leaves no heading.
- The tool never sorts lists, and never shrinks, clips or drops content to make it fit.

## Layout rules
- One A4 page, no photo. The `base` design has two columns and a green accent. The `--ats` copy is the exception: one A4 page, one column, same content.
- Keep text at 8.5pt or larger. If content overflows, tighten spacing or cut content.
- Keep text extractable in reading order: no wide letter-spacing, and no positioned elements around text.
- `<main>` comes before `<aside>` in the template so it is read first.
- Work history dates use three aligned columns: start, dash, end.
- Keep the `data-fit` attributes in the template (both columns, the contact lines, the dates and the project stacks); the build uses them to catch overflow.

## Clovis's CV
These content rules apply to `docs/cv.yaml`, not to other people's CVs.

- Never auto-correct names. If the spelling check flags a correct one, add it to `_typos.toml`.
- Don't invent achievements, metrics, technologies or leadership experience. Ask Clovis when a fact is missing.
- Employers, job titles and dates follow the history Clovis confirmed: his LinkedIn history, except that Cellulant started in November 2011 and he freelanced from June 2020 to April 2021.
- Header contacts are email, `www.clovisphere.com` and the GitHub profile, with no LinkedIn link. Links to individual projects are fine.
- The freelance role names no programming languages.
- No Strengths section: Clovis's CV leaves `strengths` out (the tool still supports it for other CVs).
- Skill lists and project stacks are Clovis's choices. Don't extend them from websites, repositories or anywhere else unless he asks you to.
- Client work is undated, in this order: ChezaCash, Alice, OneLynk. Each has a grey technology line. Alice is client work and also open source.
- Leave out attendee counts, the Craft Silicon internship, jokes and emojis. (Emojis are welcome in the README, not in the CV.)

## Branches and releases
- `development` is the default branch and `main` is the release branch. Both are protected on GitHub: pull request or the owner's own push to `development` only, CI (`Lint and test`) must pass, no force-push or deletion. `development` stays linear; `main` allows merge commits. `main` also needs a pull request from `development`, with no bypass, merged with a merge commit so the two share commits: a rebase or squash gives `main` new SHAs and the next release conflicts. A GitHub ruleset on `main` allows only the merge-commit method, so the other buttons aren't offered.
- Name a branch `<type>/<slug>`: a Conventional Commits type and lowercase words joined by hyphens (`feat/dark-sidebar`). Title a pull request like a commit message, and merge it into `development` with a rebase.
- Only `main` and `development` stay. Delete every other branch, locally and on origin, once its pull request is merged into `development` (GitHub deletes the remote one on merge; `make tidy` deletes the rest, and only branches whose merged pull request had exactly their tip). Never leave a merged branch behind.
- When `main` moves and CI passes, `.github/scripts/release` publishes the next version from the commits since the last tag (`!` → major, `feat` → minor, `fix`/`perf` → patch; `docs`, `chore`, `ci` and the like release nothing). Never tag or create releases by hand.

## Workflow
1. For a change to the tool, the layout or a content rule, change the tests first and watch them fail (content rules are in `tests/integration/test_clovis.py`). A wording edit needs no new test: don't add tests that repeat `docs/cv.yaml` back.
2. Make the change: content in `docs/cv.yaml`, design in the template.
3. Run `make all`. Tests alone don't update `docs/cv.html`, `docs/cv.pdf`, `docs/cv.md` or `docs/cv.png`.
4. Look at `docs/cv.png` before reporting that the work is done.

## Testing

**Unit, integration and end-to-end tests are a must.** They're there to catch real
mistakes: a large suite doesn't by itself make a solid app.

- **Every test earns its place.** Before writing one, name the mistake in the product that
  would make it fail. If there's none, don't write it. Never add tests to raise a count or a
  coverage number, or ones that only repeat the code or a settings file back.
- **Assert on behaviour that can fail:** what a person or another system would see. A test
  that has never failed for the right reason proves nothing. A check that something failed
  also checks why.
- **A flaky test is a bug.** Find the cause, reproduce it on demand, then fix it. Never rerun
  or retry until it passes, and never skip it. Wait for what you need to happen, never for
  an amount of time.
- When you work near a test that can't fail, or that fails by chance, fix or remove it.
- A change isn't done until its behaviour, including how it fails, is tested and all three
  levels pass.
- Write the failing test first. A bug fix starts with a test that reproduces it.
- A test that can't reach what it needs fails; never skip it silently.
- The table below says what each level must cover.

Each level has its own folder; `make test` runs all three, and `make test LEVEL=unit` (or `integration`, `e2e`) runs one.

| Level | Where | Must cover |
|---|---|---|
| Unit | `tests/unit/` | Logic without a browser or process: YAML loading and every way it rejects input, HTML rendering and escaping, favicon initials, filename prefixes |
| Integration | `tests/integration/` | Real Chromium and the real file system: one page and minimum type size, nothing dropped, literal text, overflow naming its area, all-or-nothing outputs, PDF and Markdown agreement and links, command behaviour, and base CV rules that can catch a real mistake (it exists and builds, exact employer names, date alignment, reading order, no dates on client work) |
| End to end | `tests/e2e/` | What a person runs, as separate processes: `cv init`, edit, `cv build`; failures give a message and a non-zero exit with no traceback; `make build CV=… PREVIEW=…` builds a CV and leaves `docs/` alone |
