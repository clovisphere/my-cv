# ==============================================================================
# 📄  my-cv: CV build commands. Run `make` to list them.
# ==============================================================================

.DEFAULT_GOAL := help

CV      ?= docs/cv.yaml
PREVIEW := docs/cv.png
# The base CV also gets the one-column PDF; ATS=--ats asks for it with any other.
ATS     ?= $(if $(filter docs/cv.yaml,$(CV)),--ats)
# The base CV is built in every design, any other in the default one; THEMES="base terminal" chooses.
THEMES  ?= $(if $(filter docs/cv.yaml,$(CV)),base terminal poster bento neo-brutalist,base)
# Recipes read CV from the shell, in quotes, so a path with spaces stays one argument.
export CV

# --------------------------
# 🧭 General
# --------------------------

.PHONY: help
## help: 🧭 Show this list.
help:
	@printf '%s\n' '   ____ ___  __  __      _______   __'
	@printf '%s\n' '  / __ `__ \/ / / /_____/ ___/ | / /'
	@printf '%s\n' ' / / / / / / /_/ /_____/ /__ | |/ /'
	@printf '%s\n' '/_/ /_/ /_/\__, /      \___/ |___/'
	@printf '%s\n' '          /____/'
	@printf '\n📄 %s\n' 'One page: YAML in, PDF, HTML and Markdown out.'
	@printf '%s\n\n' 'Usage: make <target>'
	@awk '/^## / { line = substr($$0, 4); at = index(line, ": "); \
		printf "  make %-10s %s\n", substr(line, 1, at - 1), substr(line, at + 2) }' $(MAKEFILE_LIST)

# --------------------------
# 🛠️ Setup
# --------------------------

.PHONY: install
## install: 📦 Install dependencies, the print browser and the Git hook.
install:
	@uv sync --locked
	@uv run --locked playwright install chromium
	@uv run --locked pre-commit install
	@echo "✅ Ready. Try: make all"

# --------------------------
# 📄 CV
# --------------------------

.PHONY: build
## build: 🏗️  Build docs/cv.yaml in every design, with previews (or CV=path, THEMES=names, PREVIEW=path).
build:
	@echo "🏗️  Building the CV..."
	@# The base preview is PREVIEW; each other design adds its name, as in cv.terminal.png.
	@for theme in $(THEMES); do \
		preview="$(PREVIEW)"; ats="$(ATS)"; \
		if [ "$$theme" != base ]; then preview="$${preview%.png}.$$theme.png"; ats=; fi; \
		uv run --locked cv build "$$CV" --theme "$$theme" --preview "$$preview" $$ats || exit 1; \
	done
	@echo "✅ Done"

# One recipe, not prerequisites, so the build always finishes first (even with make -j).
.PHONY: all
## all: 🚀 Build the CV, then test it.
all:
	@$(MAKE) --no-print-directory build
	@$(MAKE) --no-print-directory test

.PHONY: open
## open: 📕 Build the CV and open the PDF (macOS).
open: build
	@open "$${CV%.*}.pdf"

.PHONY: preview
## preview: 👀 Build the CV and open the preview image (macOS).
preview: build
	@open "$(PREVIEW)"

# --------------------------
# 🧪 Testing
# --------------------------

LEVELS := unit integration e2e

.PHONY: test
## test: 🧪 Run the unit, integration and e2e tests. LEVEL=unit runs one level; ARGS="-k align" narrows.
test:
	$(if $(filter-out $(LEVELS),$(LEVEL)),$(error LEVEL must be one of: $(LEVELS)))
	@echo "🧪 Running $(or $(LEVEL),all) tests..."
	@uv run --locked pytest -q $(addprefix tests/,$(LEVEL)) $(ARGS)

.PHONY: lint
## lint: 🔍 Run every pre-commit check on all files (some fix what they find).
lint:
	@# pre-commit only notices fixes in files Git knows of: --intent-to-add records new paths, not their content.
	@git ls-files --others --exclude-standard -z | xargs -0 git add --intent-to-add --
	@git ls-files --cached --others --exclude-standard -z | xargs -0 uv run --locked pre-commit run --show-diff-on-failure --files

# --------------------------
# 🧹 Cleanup
# --------------------------

.PHONY: tidy
## tidy: 🌿 Delete branches, local and on origin, whose pull request was merged into development.
tidy:
	@.github/scripts/tidy-branches

.PHONY: clean
## clean: 🧹 Remove caches (keeps the CV files and .venv/).
clean:
	@echo "🧹 Cleaning up..."
	@find . \( -name ".pytest_cache" -o -name "__pycache__" -o -name "*.pyc" \) -not -path "./.venv/*" -prune -exec rm -rf {} +
