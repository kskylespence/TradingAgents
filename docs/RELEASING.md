# Releasing the fork

This document describes how `kskylespence/TradingAgents` (the
"HedgeFund" fork) cuts a new version, syncs from upstream
`TauricResearch/TradingAgents`, and handles the occasional out-of-band
hotfix. The fork tags a new version on **every Coolify deploy** — the
deployed image is the meaningful release artifact, so each
production push gets a real version string and changelog entry.

The fork uses PEP 440 local segments to layer its own counter on top of
upstream's version: `<upstream-base>+hf.<N>`. The `+hf.` segment makes
the version installable by pip but unpublishable to PyPI by design
(see [Why this scheme?](#why-this-scheme) at the bottom).

## Version ↔ tag ↔ upstream reference table

| Fork version (`/api/health`) | Git tag       | Upstream base                  |
|------------------------------|---------------|--------------------------------|
| 0.2.5+hf.1                   | v0.2.5-hf.1   | TauricResearch v0.2.5          |
| 0.2.5+hf.2                   | v0.2.5-hf.2   | TauricResearch v0.2.5          |
| 0.6.0+hf.1                   | v0.6.0-hf.1   | TauricResearch v0.6.0          |
| 0.7.1+hf.1                   | v0.7.1-hf.1   | TauricResearch v0.7.1          |
| 0.7.1+hf.2                   | v0.7.1-hf.2   | TauricResearch v0.7.1          |
| 0.7.1+hf.3                   | v0.7.1-hf.3   | TauricResearch v0.7.1          |
| 0.7.1+hf.4                   | v0.7.1-hf.4   | TauricResearch v0.7.1          |
| 0.7.1+hf.5                   | v0.7.1-hf.5   | TauricResearch v0.7.1          |
| 0.7.1+hf.6                   | v0.7.1-hf.6   | TauricResearch v0.7.1          |
| 0.7.1+hf.7                   | v0.7.1-hf.7   | TauricResearch v0.7.1          |
| 0.7.1+hf.8                   | v0.7.1-hf.8   | TauricResearch v0.7.1          |
| 0.7.1+hf.9                   | v0.7.1-hf.9   | TauricResearch v0.7.1          |
| 0.7.1+hf.10                  | v0.7.1-hf.10  | TauricResearch v0.7.1          |

Note the asymmetry: the **version string** uses `+` (PEP 440 local
segment delimiter), the **git tag** uses `-` (`+` is not a legal git
ref character). The two are intentionally one-to-one — `v` prefix and
`+` → `-` is the only transform.

**Exactly one file carries the `+hf.N` string:** `web/backend/app/__init__.py`
(`__version__ = "..."`). The web backend's `/api/health` endpoint reports it,
so the running Coolify build can be verified against the tag.

The root `pyproject.toml` has **no** version of its own since upstream v0.6.0.
It reads `tradingagents.__version__` (`[tool.setuptools.dynamic]`), which is
upstream's plain `X.Y.Z`. Do not put `+hf.N` there: upstream's
`tests/test_version.py` rejects it, and editing that test would make every
upstream sync conflict. That version changes only when an upstream sync brings
a new one in. The two are related by one rule: the web version's base
(`0.6.0` in `0.6.0+hf.1`) must equal `tradingagents.__version__`.
`tests/test_fork_version.py` fails if they drift.

## 1. Cutting a fork release (the deploy workflow)

This is the workflow you run before every Coolify deploy. Assumes a
clean working tree on `main` with `origin` pointing at the fork.

### 1.1 Determine the next version

Look at the most recent `v*-hf.*` tag:

```powershell
git describe --tags --abbrev=0 --match "v*-hf.*"
```

```bash
git describe --tags --abbrev=0 --match 'v*-hf.*'
```

- If the upstream base hasn't moved since that tag, increment `+hf.N`
  by one (e.g. `0.2.5+hf.1` → `0.2.5+hf.2`).
- If the upstream-merge workflow (section 2) has run since the last
  cut and bumped the upstream base, reset the counter: `0.2.5+hf.4`
  → `0.3.0+hf.1`.

For the rest of this section, assume the new version is
`0.2.5+hf.2`, which corresponds to tag `v0.2.5-hf.2`.

### 1.2 Draft the changelog section with git-cliff

`cliff.toml` at the repo root is configured to group conventional
commits into the same headings `CHANGELOG.fork.md` uses. Draft into a
scratch file rather than the changelog directly — the bullets always
need hand-editing before they read like prose.

```powershell
git cliff --unreleased --tag v0.2.5-hf.2 > $env:TEMP\fork-draft.md
```

```bash
git cliff --unreleased --tag v0.2.5-hf.2 > /tmp/fork-draft.md
```

Open the draft and rewrite each bullet to match the voice of existing
`CHANGELOG.fork.md` entries: bold the feature name with a period,
then a sentence or two on the *why*, not just the *what*. Prefer
"Coolify build originally failed when X" over "fix Coolify build."

### 1.3 Update `CHANGELOG.fork.md`

Three edits, in order:

1. Rename the current `## [Unreleased]` heading to
   `## [0.2.5+hf.2] — YYYY-MM-DD` (today's date), and replace its
   contents with the hand-edited bullets from the draft.
2. Re-create an empty `## [Unreleased]` block at the top with all
   five subheadings present (`### Added`, `### Changed`, `### Fixed`,
   `### Removed`, `### Security`). The five empty subheadings are
   load-bearing — keeping them present means the next contributor
   never has to guess which heading to add a line under.
3. Add the compare link at the bottom of the file:

   ```
   [0.2.5+hf.2]: https://github.com/kskylespence/TradingAgents/compare/v0.2.5-hf.1...v0.2.5-hf.2
   ```

   And update the existing `[Unreleased]` link to compare against the
   new tag:

   ```
   [Unreleased]: https://github.com/kskylespence/TradingAgents/compare/v0.2.5-hf.2...HEAD
   ```

### 1.4 Bump the version string

Only `web/backend/app/__init__.py` changes (see the note under the table
above). `tests/test_fork_version.py` checks its base against
`tradingagents.__version__`.

```python
__version__ = "0.2.5+hf.2"
```

### 1.5 Run CI locally, then commit, tag, push

Run `scripts/ci-local.sh` ([section 4](#4-run-ci-locally-before-every-push))
first; the pre-push hook runs it again on the push. A push is for a branch you already know is green.

```powershell
git add CHANGELOG.fork.md web/backend/app/__init__.py
git commit -m "chore(release): 0.2.5+hf.2"
git tag v0.2.5-hf.2
git push origin main --tags
```

```bash
git add CHANGELOG.fork.md web/backend/app/__init__.py
git commit -m "chore(release): 0.2.5+hf.2"
git tag v0.2.5-hf.2
git push origin main --tags
```

The `chore(release):` prefix is what `cliff.toml` uses to exclude the
release commit itself from the *next* draft. Don't change it.

### 1.6 Trigger Coolify redeploy

Auto-deploy on push is off: the `git push` above does not start a build
(checked at the 0.7.1+hf.1 deploy, when two pushes to `main` queued
nothing). Start it yourself, either with the `coolify` MCP `deploy` tool
(the application's UUID comes from `search_resources`) or with the
Deploy button in the Coolify dashboard. Coolify builds the Dockerfile from
the tip of `main`, so push before you deploy.
The build happens on the VPS and spends no GitHub Actions minutes.

### 1.7 Verify the deployed build matches the tag

Once Coolify reports the deploy as healthy, hit `/api/health` and
confirm the `version` field matches what you just tagged:

```powershell
curl https://<coolify-host>/api/health | ConvertFrom-Json | Select-Object -ExpandProperty version
# expect: 0.2.5+hf.2
```

```bash
curl -s https://<coolify-host>/api/health | jq -r .version
# expect: 0.2.5+hf.2
```

If the returned version doesn't match the tag, Coolify is either
serving a stale image or built from the wrong ref. Check the Coolify
deployment logs before assuming the version files are wrong locally.

## 2. Syncing from upstream

Two sub-workflows: catching up to `upstream/main` between upstream
releases, and absorbing a tagged upstream release. Both end with new
commits on the fork's `main` that are folded into the *next* fork cut
(section 1) — syncing does not by itself produce a release.

### 2.1 Catching up to `upstream/main`

When upstream lands work but hasn't tagged a release:

1. Fetch and inspect what's incoming:

   ```powershell
   git fetch upstream
   git log --oneline HEAD..upstream/main
   ```

   ```bash
   git fetch upstream
   git log --oneline HEAD..upstream/main
   ```

2. Squash-merge so the entire upstream pull becomes a single commit
   on the fork's history. This keeps `git log --oneline` on the fork
   readable, and the squash-commit shows up in `cliff.toml`'s
   `Upstream` group as one line rather than dozens.

   ```bash
   git merge --squash upstream/main
   git commit -m "chore(upstream): sync to upstream/main @ <short-sha>"
   ```

   Replace `<short-sha>` with the 7-character SHA of
   `upstream/main`'s tip. The `chore(upstream)` prefix routes the
   commit to the `Upstream` section of the next draft.

3. Resolve any conflicts. Two ground rules:

   - **`CHANGELOG.md` should never conflict.** It's an unchanged
     mirror of upstream's changelog and only upstream edits it. If a
     conflict appears, something has gone wrong locally — take
     upstream's version verbatim:

     ```bash
     git checkout --theirs CHANGELOG.md
     git add CHANGELOG.md
     ```

   - **`CHANGELOG.fork.md` would only conflict if upstream added a
     file by that name** (extremely unlikely). If it does, keep ours:

     ```bash
     git checkout --ours CHANGELOG.fork.md
     git add CHANGELOG.fork.md
     ```

4. Run the test suite and fix anything that broke from the sync.
   Common breakage surfaces: capability-table rows for newly-added
   models, default-config keys that upstream renamed, and analyst
   wiring in `graph/setup.py`.

   ```powershell
   pytest
   ```

5. Append a line to `CHANGELOG.fork.md` under `[Unreleased]`,
   creating an `### Upstream` subheading if one doesn't exist yet:

   ```markdown
   ### Upstream

   - **Synced with upstream/main @ <short-sha>** — <one-line summary
     of what came in, e.g. "new DeepSeek-V4 model rows + a fix for
     Anthropic tool-choice on Opus 4.7."
   ```

### 2.2 Absorbing a tagged upstream release

When upstream tags a new release (e.g. `v0.2.6`):

1. Same procedure as above, but merge the tag instead of `main`:

   ```bash
   git fetch upstream --tags
   git merge --squash v0.2.6
   git commit -m "chore(upstream): sync to upstream v0.2.6"
   ```

2. The counter resets the moment the upstream base moves forward, so set
   `web/backend/app/__init__.py` to `0.2.6+hf.1` in the sync itself.
   `tests/test_fork_version.py` fails until it matches the new
   `tradingagents.__version__`. Do not touch the root `pyproject.toml`
   version: it comes from upstream. The tag, the changelog rename and the
   deploy still happen in section 1.

3. *Recommended:* also record the tag in the history, so `git describe` and
   the next sync's merge base point at it. Use `-s ours`, not a plain merge:
   the squash already took everything from the tag, and a plain
   `--no-ff` merge re-conflicts on every hunk where the fork kept its own side.
   First prove nothing from the tag is missing: the only differences from
   the tag should be fork changes.

   ```bash
   git diff --stat v0.2.6 HEAD -- tradingagents cli   # fork-owned changes only
   git merge -s ours --no-ff v0.2.6 -m "chore(upstream): merge tag v0.2.6"
   git merge-base HEAD v0.2.6                          # must print the tag's commit
   ```

   This adds a second commit but makes `git describe --match 'v*'`
   on the fork resolve back to the upstream tag, which is useful
   when diagnosing "what upstream version is this fork actually
   based on?"

4. Regenerate `requirements.lock` (section 2.3). Upstream releases
   add and drop dependencies; a stale lock either fails the Docker
   build or ships without a package the new code imports.

### 2.3 Regenerate the lockfile

The Docker image installs exact versions from `requirements.lock`, with
every wheel's sha256 checked (`pip install --require-hashes`), then the
two local packages with `--no-deps`. `pyproject.toml` and
`web/backend/pyproject.toml` only declare floors. Regenerate the lock
after changing either pyproject, after an upstream sync, and whenever
`pip-audit` reports an advisory:

```bash
uv pip compile --universal --python-version 3.12 --generate-hashes \
  --no-emit-package tradingagents --no-emit-package tradingagents-web-backend \
  --custom-compile-command 'see docs/RELEASING.md "Regenerate the lockfile"' \
  pyproject.toml web/backend/pyproject.toml requirements-build.in -o requirements.lock
uvx pip-audit -r requirements.lock --require-hashes --disable-pip   # expect: No known vulnerabilities found
```

`--universal` makes one lock valid on both the Linux build host and a
developer's Mac. Runtime dependencies plus the setuptools build backend
(`requirements-build.in`, so the local packages build with
`--no-build-isolation` and nothing is fetched unpinned); the dev extras
are installed separately for tests.

## 3. Hotfix workflow

Occasionally a fix needs to land on `main` without an immediate
Coolify deploy — for example, a docs-only correction, a CI fix, or a
backport queued for the next deploy window. The workflow is identical
to section 1 with two differences:

1. **Skip step 1.6.** Don't redeploy. The cut exists so the fix lands
   on `main` with a real version, but Coolify keeps serving the
   previous tag until the next planned deploy.

2. **Document the deferral in the commit message body**, so the
   "release cut without deploy" intent is recorded:

   ```powershell
   git commit -m "chore(release): 0.2.5+hf.3

   Hotfix: <short description>. Not deployed — next scheduled deploy
   will pick this up alongside <expected next bundle>."
   ```

The verification step (1.7) becomes "verify on next deploy" — note
the hotfix version in your deploy plan so 1.7 runs against the
*latest* tag when the actual deploy happens.

Hotfix cuts still update the web version and still tag. The whole
point of the scheme is that every push to `main` is reproducible from
a tag; skipping the tag would break that.

## Why this scheme?

PEP 440 [local version identifiers](https://peps.python.org/pep-0440/#local-version-identifiers)
(the `+segment` syntax) are pip-installable but rejected by PyPI by
design — exactly what a downstream fork wants. A fork that publishes
`0.2.5+hf.2` to PyPI would be both a license-and-trademark mess and a
namespace pollution risk for upstream users; making the version
literally unpublishable removes the temptation and the foot-gun. The
same pattern is used by PyTorch (`+cpu`, `+cu118` build tags) and by
Forgejo's downstream Gitea fork. The `hf` suffix is short for
"HedgeFund," the working-tree folder name this repo lives under,
chosen for being unambiguous against `+local` or `+fork` (both of
which collide with conventions used by other tooling).

The per-deploy cadence pairs naturally with the `+hf.N` counter: the
deploy *is* the release, the tag is the audit trail, and `/api/health`
on the running container is the verification step. Upstream's
semver-on-tags discipline still governs the `<upstream-base>` portion
of the version. Since upstream v0.6.0 the installed `tradingagents`
package reports that plain base (`0.6.0`) and only the web backend adds
`+hf.N`, so the unpublishable suffix now guards the deployed app rather
than the library.

## 4. Run CI locally before every push

GitHub Actions minutes are paid for, so CI does not run on GitHub any more:
`ci.yml` starts only by hand. The same jobs run on this machine:

```bash
scripts/ci-local.sh
```

It needs `uv`, Node 24 with npm, and Docker Desktop running, and takes about
six minutes. It runs, in fresh environments under `$TMPDIR/tradingagents-ci`:

1. the root suite on py3.11, 3.12, 3.13 and 3.14 (root package only, `TZ=UTC`),
   and once more on 3.12 with `TZ=America/New_York`;
2. the web backend suite (root and backend installed, py3.12);
3. the frontend exactly as CI: `npm ci`, `npm run lint`, `npm test`, `npm run build`;
4. `pip-audit` on `requirements.lock` and `npm audit --audit-level=moderate`;
5. `docker build` from the lock, then the image's two version strings;
6. a fresh install with no dev extras, imported from outside the repo;
7. `ruff check .` with the latest ruff, as CI installs it.

Each step ends **PASS**, **FAIL** or **DID-NOT-RUN**, with its log in
`$TMPDIR/tradingagents-ci/logs/`. A missing tool is a FAIL and every step it
blocks is DID-NOT-RUN; the script exits 0 only when every step ran and passed.
A pytest step also fails when it reports no passed tests. Read the counts in the
logs, not just the verdict. Expected skips have reasons you can name: the
Bedrock test needs `pip install -e '.[bedrock]'`, and
`test_run_service_error_format.py` needs fastapi, so it runs in the main venv,
not the root-only ones. After an upstream sync also import every module,
because grep misses lazy imports (`docs/UPSTREAM-MERGE.md`).

**The pre-push hook runs it for you.** Enable it once per clone:

```bash
git config core.hooksPath .githooks
```

`.githooks/pre-push` runs `scripts/ci-local.sh` before a push to `main`, a
`vX.Y.Z` branch or a tag (what CI used to cover). It refuses the push if the
working tree has uncommitted changes, since the run would test something other
than what is pushed. Pushes of other branches skip it.

When you add a job to `ci.yml`, add the same step to the script. Run `ci.yml`
on GitHub (`gh workflow run ci.yml --ref <ref>`) only for something the local
run cannot give, such as the Linux runner itself.

Nothing runs on a schedule and Dependabot is removed, so nothing alerts you
when an advisory is published against a locked dependency, and nothing proposes
updates. Run the script (or just its two audits) before each release cut and
now and then in between. At each release, refresh by hand:

- the lock, with `--upgrade` added to the §2.3 command;
- the frontend's exact pins (`npm outdated` in `web/frontend`; keep
  `@types/node` on the Node major the image runs);
- the action SHAs in `ci.yml` and `docker-publish.yml`: look up each action's
  latest release commit on GitHub and keep the `# vX.Y.Z` comment.

The pyproject floors follow a different rule: each is the lowest release with
no known advisory. To check them, write each `>=` floor as an `==` pin in a
scratch file and run `uvx pip-audit --no-deps --disable-pip -r <file>`.

Pushing a release tag does not build a Docker image either: Coolify builds
the Dockerfile from git on the VPS. If Coolify is switched to pull from GHCR
(`DEPLOY.md`, "Prebuilt image"), build and push the image from this machine
with `scripts/publish-image.sh` rather than the `docker-publish.yml` workflow.
