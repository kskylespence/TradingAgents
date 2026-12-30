# Changelog (fork)

All notable changes to **[`kskylespence/TradingAgents`](https://github.com/kskylespence/TradingAgents)**
beyond the upstream baseline are documented here. For changes that came
in from upstream `TauricResearch/TradingAgents`, see the sibling
[`CHANGELOG.md`](./CHANGELOG.md) — that file is the unchanged upstream
mirror and is not edited by this fork.

Format: [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/).
Versioning: PEP 440 local segment `<upstream-version>+hf.<N>` (e.g.
`0.2.5+hf.1`). The `+hf.N` counter resets to `1` whenever the upstream
base version moves forward. See [`docs/RELEASING.md`](./docs/RELEASING.md)
for the per-deploy cut workflow.

## [Unreleased]

### Added

### Changed

### Fixed

### Removed

### Security

## [0.7.1+hf.10] — 2026-12-29

### Added

- **A run is refused when nobody has a price for the symbol.** A mistyped or
  delisted ticker ran to the end and got a report and a rating, at the full
  cost of a run. One price lookup now comes first, and the form says "No
  market data for this symbol". A price vendor that is down or slow does not
  stop a run. A date in the future is refused there too.
- **US class shares can be written with a dot:** `BRK.B` is read as `BRK-B`,
  for prices and for SEC filings.

### Changed

- **"Today" is the US market's date, on the server and in the form.** The
  server runs on UTC, so from 7 pm in New York (8 pm in summer) a run for that
  day counted as a past one, and the company profile, insider trades,
  prediction markets and Yahoo's statements were withheld from it. The form
  now offers New York's date, and moves on with it.
- **Global news is about the economy.** Yahoo was asked for loose matches to
  long strings of keywords and gave mostly single-company stories. It is now
  asked for eight short topics, and an article is taken from each in turn. A
  `global_news_queries` setting of your own needs short phrases too.
- **The agents are told that missing data is no argument.** With no usable
  data on the instrument, the two managers are told to rate it Hold and say so.
- **Yahoo's free cash flow is labelled "Levered".** It is after interest and
  debt payments. The usual figure, operating cash flow minus capital
  expenditure, is now given beside it: 149 billion for NVIDIA, not 77.

### Fixed

- **Bank and card company revenue is the total, where the filer gives one.** It
  was missing for JPMorgan, Wells Fargo, Morgan Stanley and Goldman Sachs, and
  only the fees for SoFi, American Express, Capital One and Ally. Where a bank
  tags only its fees (M&T, Huntington, Zions) the cell is now blank and the
  table says why. A second revenue figure in the same filing is named.
- **A statement line is in one currency, and says which.** For five Chinese
  companies that once filed in dollars, yuan amounts were labelled as dollars:
  Vipshop's revenue read seven times too high.
  Where a company adds dollar figures for its latest year, its own currency
  is used. A figure filed again later in another currency is left out as out of
  date.
- **A gap in SEC's data feed no longer passes for the latest quarter.** The
  feed can stop for one company while it goes on filing: Citigroup's ended ten
  months ago. A run for today then uses the next vendor, and a past run is
  told that these may not be the latest figures.
- **An average is not given before its window is full.** A stock with 60 days
  of prices showed a "200-day" average of those 60. It now reads "N/A (needs
  200 sessions, has 60)", and so for every indicator. A run dated more than
  three years back gets five years of prices before its own date.
- **A price row without a close is left out and named,** and the indicators no
  longer call that day a holiday.
- **An evening's prices are not kept all night.** On the server, prices fetched
  after 7 pm in New York were reused until the next midnight UTC, with a
  missing last row if Yahoo was late with it.
- **The Money Flow Index is on its usual scale of 0 to 100.** It was printed as
  a fraction beside advice that under 20 is oversold.
- **Company news is searched for when Yahoo's news feed fails,** not only when
  the feed is empty.
- **The memory log keeps one entry per decision,** whatever text a decision
  quotes. A decision whose rating could not be read, and whose outcome is not
  settled yet, gives way to a later one for the same symbol and day that can be.
- **A price target can no longer be "nan".**
- **A run's live page gets the final event at once.** If the run closed just
  after the page had caught up, the stream ended without it, and the page saw
  the result only after it had reconnected.

## [0.7.1+hf.9] — 2026-12-29

### Fixed

- **"Final trade decision" shows the Portfolio Manager's decision.** Since
  0.6.0+hf.1 it showed the Neutral Analyst's argument, and "Investment Plan"
  the Bear Researcher's: upstream moved the managers' texts to other fields,
  and the web app went on reading the old ones. The downloaded report was
  right throughout. Runs from those versions now show their stored decision;
  their Investment Plan is only in the server's own log files, so that card
  is gone.
- **Every agent that took part ends "Completed" on the run page.** The
  researchers and risk analysts stayed "In progress" for the same reason, and the three risk
  analysts were listed twice, under two names.
- **A run no longer records "Hold" when nobody said Hold.** The web app read
  the rating back from the decision's text and wrote "Hold" when it found no
  "Rating:" label, so a decision to go Overweight could be listed as a Hold.
  It now takes the rating the Portfolio Manager gave. When there is none that
  can be read, the run page and the history say "Needs review".
- **A rating without its label is read, when the layout leaves no doubt.**
  Some models answer "Overweight" where "Rating: Overweight" was asked for.
  That now counts when it is the first line, the Executive Summary follows it,
  and nothing later names a different call.

Runs finished before this version keep the rating they were stored with.

Before going back to 0.7.1+hf.8 or older, clear the new value, or the history
page fails there: `UPDATE runs SET rating = NULL WHERE rating = 'REVIEW'`.

## [0.7.1+hf.8] — 2026-12-26

### Fixed

- **Working Ollama Cloud models are no longer refused before a run.** The
  pre-run check let a model write one token, unless its name or the
  capability table marked it as one that thinks first. Nearly every model
  now does, so the check saw an empty answer and refused 26 of the 28 chat
  models on offer, with "not responding on Ollama Cloud". Every model now
  gets 200 tokens, and one that is still thinking when they run out counts
  as working.

## [0.7.1+hf.7] — 2026-12-25

### Fixed

- **A failed Yahoo statement, profile or news search is not repeated from
  memory.** `yfinance` keeps Yahoo's answers in memory, failed ones
  included, so these could stay unavailable after Yahoo had recovered. A
  request that fails now clears them, as a failed price request has since
  0.7.1+hf.6.
- **Yahoo news is searched for anew each time.** A search that worked was
  kept too, so a server that had been up for days could go on serving the
  news of its first search.
- **An error from Yahoo's news search is reported as an outage.**
  `yfinance` takes an error it can parse for a search that found nothing,
  so global news blamed the date window for it, and another configured
  news source would not have been tried.
- **One failed search no longer costs the whole global news report.** It
  is made of several searches, and an error page for one of them discarded
  what the others had found. It is now an outage only when none of them
  found anything, and after a second failure no more are tried.

## [0.7.1+hf.6] — 2026-12-25

### Changed

- **`yfinance` 1.8.0 to 1.9.0 in the lock.** Yahoo stopped sending some
  income statement rows under their old names, so Total Revenue, EPS and
  average shares had gone missing from its statements. 1.9.0 asks for
  them under the new ones. This reaches the statements that come from
  Yahoo because SEC EDGAR has none, such as those of TSM or 7203.T. US
  filers' statements come from SEC EDGAR and are unchanged. The Dividend
  Per Share row that comes with them is left out, because Yahoo mixes
  units, and half-year with full-year figures, in it.
  `stockstats` stays at 0.6.10.

### Fixed

- **A mistyped or delisted ticker is reported as one, not as a Yahoo
  outage.** `yfinance` raises the same errors for a symbol Yahoo does not
  know and for a request that failed. The price tools now ask Yahoo's
  chart endpoint which it was: its "Not Found" is reported as
  `NO_DATA_AVAILABLE`, which tells the agents the symbol may be wrong, and
  anything else is still an outage. Before, a delisted ticker was always
  called an outage, and a mistyped one was from the third lookup in a
  process. 1.9.0 would have made that every lookup.
- **An outage no longer reads as a missing ticker when Yahoo gives no
  reason.** An error in an unexpected shape was taken for a window without
  prices, so a real ticker could be called invalid or delisted. The same
  check now tells the two apart, and asks for the prices once more.
- **A failed price request is not repeated from memory.** `yfinance` keeps
  Yahoo's answers in memory, failed ones included, so a ticker could stay
  unavailable long after Yahoo had recovered. A failure now clears them.

## [0.7.1+hf.5] — 2026-12-25

### Changed

- **Locked dependencies refreshed.** `requirements.lock` is
  regenerated with `--upgrade`, the frontend pins move to their latest
  releases (`@types/node` stays on Node 24, the major the image builds
  with), and `actions/setup-node` moves to v7.2.0. Two data packages are
  held back because their new releases change what the analysts read and
  carry no security fix. `stockstats` stays at 0.6.10: from 0.6.14 its
  Bollinger bands use the population standard deviation, about 2.5%
  narrower on 20 days. `yfinance` stays at 1.8.0: 1.9.0 reports an unknown
  ticker as a Yahoo outage. The next `--upgrade` takes both, so decide on
  them then.

### Fixed

- **LLM calls work with the current OpenAI SDK.** The SDK now sends
  requests with `httpx2`, whose current release refuses an
  `httpx.Timeout`. The client passed one, so after a dependency refresh
  every model call would have failed before it was sent. It now passes
  `openai.Timeout`, which is always the class the installed SDK expects.
  New tests make a real request to a local server, because the old ones
  only read back the object they had set.

### Security

- **`orjson` replaced by `meteorjson`.** `orjson` has published memory
  safety advisories and no fixed release. The LangChain packages that
  used it (`langsmith`, `langgraph-sdk`) moved to `meteorjson`, a patched
  fork by Trail of Bits, so refreshing them removes `orjson` from the
  image. Trail of Bits says it will maintain the fork until 2027-05-31;
  check what LangChain uses before then.
- **The image installs a current `pip`.** The base image's installed copy
  is old. `pip` is now in `requirements-build.in`, so the first install
  replaces it with a locked, hash-checked release that moves with each lock
  refresh. The `setuptools`
  floor there rises to the first release with no known advisory.
- **`parse5` patched** in the frontend's test tools (a denial of service
  flaw). It is not part of the built site.

## [0.7.1+hf.4] — 2026-11-14

### Fixed

- **Pre-run model check answers before the proxy gives up.** The site
  sits behind Cloudflare, which drops a request whose response takes
  over 100 seconds (error 524). Since 0.7.1+hf.3 the check could wait up
  to 125 seconds, so on a slow day a user could see a Cloudflare error
  instead of a clear refusal, and the run could still start behind it.
  The check now waits at most 85 seconds per model (90 in all); runs
  still wait their full timeout. The hint under the Start button now
  says "up to a minute and a half".

## [0.7.1+hf.3] — 2026-11-14

### Changed

- **Pre-run model check waits as long as the run would** instead of
  giving each model two 15-second tries. It now uses the run's own read
  timeout for that model (120 seconds by default, longer for the slow
  reasoning models in the model table, and the
  `TRADINGAGENTS_LLM_READ_TIMEOUT` override applies to both), checks the
  quick and deep models at the same time, and stops 5 seconds after
  that timeout in all cases (a slow server error plus its retry could
  otherwise take twice as long). The old check refused models that were
  slow but working: on 2026-11-14 both default models took about 72
  seconds to answer, which a run accepts. A model that sends nothing for
  the full timeout is still refused, because it would fail the run too
  and a hung model would otherwise hold the single run slot for minutes
  (the 2026-05-22 hang).

### Fixed

- **New Analysis page fits a phone screen.** "Sign out" was cut off at
  the right edge and the date box ran past the card: the header sat in
  one row with fixed gaps, the page kept 32px side padding at every
  width, and iOS gives date inputs a minimum width of their own. On
  phones the header now drops the tagline and the user name and uses
  smaller gaps, the side padding is 16px, and the date box shrinks to
  its card. A Playwright test checks a 390px-wide screen.

- **Standard users now see why a run was refused.** When the pre-run
  model check failed, the New Analysis page stored the error but drew
  the warning only for admins, and skipped the pop-up message, so a
  standard user pressed "Start analysis" and nothing happened. The
  warning now shows for everyone, in plain words for standard users (no
  model names or config advice they can't act on), and the button shows
  "Checking that the AI models are answering" while the check runs.
- **An Ollama Cloud usage limit is reported as a usage limit.** A 429
  from the model check used to show as "returned 4xx" with a list of
  other models to try, but the limit covers the whole account. It now
  reads "usage limit reached", with no alternatives, so the fix (add
  credits or wait for the reset) is clear. The check no longer retries a
  429 or counts it against the shared circuit breaker: three refused
  submits used to open the breaker, and the page then went back to
  "not responding, try these models".

## [0.7.1+hf.2] — 2026-11-11

### Added

- **Admins can reset a user's password.** A locked-out user had no way back
  in: passwords are stored only as bcrypt hashes, so nobody can read one, and
  the Users card could only create and delete accounts. Delete-and-recreate
  also fails for anyone who owns runs. `PATCH /api/users/{user_id}/password`
  (admin only) sets a new password with the same rules as create, and the
  Users card has a "Reset password" control on each standard-user row. The
  bootstrap admin is refused, because its hash is rewritten from
  `ADMIN_PASSWORD_HASH` on every boot, and so is every other admin, so one
  admin cannot take over another's account. A reset does not end sessions the
  user already holds, because the JWT is stateless.
  The reset password is **temporary**: the admin knows it, so the user must
  choose their own at next sign-in. The reset sets the new
  `users.must_change_password` column, login carries it in the JWT (`pwc`),
  and while it is set every route answers `403 password_change_required`
  except `/api/auth/me`, `/api/auth/logout` and the new
  `POST /api/auth/change-password` (current + new password, CSRF-protected,
  reissues both cookies). The guard sits in `get_current_user`, so a new route
  is blocked by default. Wrong current passwords share the login rate limit.
  Sessions opened before the reset stay valid and unflagged until they
  expire. **Deploy step:** migration `0004` adds the column. The image's
  entrypoint runs `alembic upgrade head` on boot; confirm it applied (the
  app fails on login without the column).

### Fixed

- **The pre-push hook now runs.** `core.fileMode` is false in this clone, so
  `.githooks/pre-push`, `scripts/ci-local.sh` and `scripts/publish-image.sh`
  were committed without the executable bit, and git skipped the hook on the
  0.7.1+hf.1 push. That release had passed the full local run before it was
  cut; only the hook was skipped. The executable bit is now set in the index,
  which also fixes it for any new clone.

### Security

- **Validation errors no longer echo the rejected value.** FastAPI's default
  `422` body includes `detail[].input`, the value the client sent. A
  too-short or over-long password on `POST /api/users` was sent straight back
  in the response, where proxies and error trackers can record it. Every
  `422` now drops `input` and keeps the field location and message.

- **Frontend build tool patched for GHSA-p4f5-76q4-ffq7.** vite 8.3.0 to 8.3.6
  has a remote code execution flaw. The pin moves from 8.3.6 to 8.3.7, the
  fixed release. vite runs in the Docker build stage and on the dev machine;
  the runtime image carries only the built bundle. The lockfile also moves the
  `@rolldown/*` bindings from 1.2.16 to 1.2.18, because vite 8.3.7 requires
  rolldown ~1.2.18.

## [0.7.1+hf.1] — 2026-11-06

### Added

### Changed

- **CI runs on this machine, not on GitHub.** `ci.yml` used to run its whole
  matrix (about ten jobs) on every push to `main`, every release branch and
  every pull request, and Actions minutes are paid for. It now starts only by
  hand. `scripts/ci-local.sh` runs the same jobs locally (root suite on
  py3.11–3.14 plus a New York time zone run, web backend, frontend, both
  audits, the Docker build, a clean install, ruff). Each step ends PASS, FAIL
  or DID-NOT-RUN, and the script exits non-zero unless every step ran and
  passed, so a missing tool cannot pass as a clean run. A pre-push hook
  (`.githooks/pre-push`, enabled with `git config core.hooksPath .githooks`)
  runs it before a push to `main`, a release branch or a tag. The cost: GitHub
  no longer checks pull requests, and a clone without the hook enabled can
  push untested code. `docs/RELEASING.md` §4 has the details.
- **The GHCR image is built on this machine.** `scripts/publish-image.sh`
  builds the image with Docker Desktop for the VPS's CPU, pushes it, and then
  reads the tag back from the registry. It refuses an untagged or dirty
  checkout so the image always matches a release. It replaces running
  `docker-publish.yml`, which is still there, manual only.
- **Dependencies refreshed.** `requirements.lock` regenerated with
  `--upgrade`; the larger moves are anthropic 2, google-genai 3, SQLAlchemy
  2.1, langgraph 1.2.20, langchain-core 1.7, FastAPI 0.162, Starlette 1.10,
  pandas 3.1, yfinance 1.8 and websockets 17. Frontend pins moved to the
  latest minor of every package, plus jsdom 31 (test only); `@types/node`
  stays on 24 to match the Node the image builds with. CI actions re-pinned:
  `setup-python` and `setup-node` v7.1.0, `docker/login-action` v4.8.0. The
  full local CI pass is green on the new versions.
- **No weekly CI run; the image publish is manual.** The scheduled run
  spent a whole pass of the test matrix (about ten jobs) every week only to
  catch a new advisory, and a release tag started a GHCR build that nothing
  pulls, because Coolify builds the Dockerfile from git on the VPS. Both
  cost paid Actions minutes. `docker-publish.yml` runs only when started by
  hand (CI on push was removed later in this release; see the first entry
  above). The cost: nothing alerts you to a new advisory between releases,
  so run `pip-audit` and `npm audit` (`docs/RELEASING.md` section 4) before
  each release and now and then in between.

### Fixed

### Removed

- **Dependabot.** Its weekly update PRs each started a CI run, which is the
  Actions-minute cost the schedule removal above was meant to end, and the
  Python lock is built by `uv pip compile`, which it never regenerated
  properly. Nothing now proposes dependency or action updates: refresh the
  floors and `requirements.lock`, and re-pin the action SHAs in `ci.yml`, by
  hand at each release (`docs/RELEASING.md` section 4). If Dependabot
  *security* updates are switched on in the repository settings, that is a
  separate setting this file did not control; turn it off there too if the PRs
  are not wanted.

### Security

- **Dependency floors raised past known advisories.** Upstream v0.7.0 added
  `cryptography>=42.0`, a release `pip-audit` reports 15 advisories against;
  the root floor is now `>=50.0.0`, the same as the web backend's. The web
  backend's `pyjwt` floor moves from `>=2.13.0` (15 advisories, fixed by
  2.15.0) to `>=2.15.0`. The image already installed fixed versions from the
  lock; the floors matter for a plain `pip install .`.

### Upstream

- **Synced with upstream v0.7.1** (from v0.6.0; also brings v0.7.0 and the
  README change at `upstream/main` @ `9fa1196`). A `chatgpt` provider that
  signs in with a ChatGPT plan; an update notice at an interactive CLI, which
  checks upstream's GitHub releases and `api.tauric.ai` notices (off with
  `TRADINGAGENTS_NO_UPDATE_CHECK=1`; the web app never runs it); memory
  settlement on final closes, including across long market closures; SEC
  EDGAR statements one row per period; Azure OpenAI output-token cap and
  endpoint fixes; and `.dockerignore` now keeps every `.env` file out of the
  image. No checkpoint or config break for the web deploy. Details of the six
  conflicts are in `docs/UPSTREAM-MERGE.md`.

## [0.6.0+hf.1] — 2026-10-12

### Added

### Changed

- **Frontend stack to current majors.** React 19, React Router 8
  (`react-router-dom` → `react-router`), Vite 8, Vitest 5, Tailwind CSS 4,
  TypeScript 7, lucide-react 1, Radix and TanStack Query to latest; zod
  removed (unused). Clears all 17 `npm audit` advisories (1 critical,
  8 high). Checked with full-page screenshots against the pre-upgrade
  build: login, new-run and run pages are pixel-identical; the Tailwind
  4 migration needed a `space-y` compatibility layer, a
  `tw-animate-css` swap and one codemod correction (see commit history).
- **Upstream v0.5.1 (from v0.3.1).** Brings upstream's point-in-time data
  fixes, backtest command, SEC EDGAR fundamentals and the vendor-key /
  `.env`-permission hardening; the fork's web engine was adapted to the
  reorganised modules. Details in `docs/UPSTREAM-MERGE.md`.
- **Default Ollama Cloud models are now `glm-5.3-flash` (quick) and `glm-5.3`
  (deep), up from `glm-5.2` for both.** GLM 5.3 is Z.AI's new flagship. The
  quick slot runs every analyst and debate turn, so it gets the cheaper flash
  model; the deep slot runs the three decision-making agents, so it gets the
  full one. Before the switch, both models were checked live against
  `https://ollama.com/v1` through the repo's own client: each made a correct
  tool call and returned a valid structured `PortfolioDecision` on the default
  capability settings, so no `capabilities.py` row was needed. The IDs are the
  bare names `/v1/models` returns — the `:cloud` suffix is only for the local
  Ollama app/CLI and is wrong against the direct API. The two defaults now
  live in one place (`DEFAULT_QUICK_MODEL` / `DEFAULT_DEEP_MODEL` in
  `web/backend/app/schemas.py`); previously the schema default and the
  regular-user fallback in `run_access.py` each hard-coded their own copy.
  **An existing saved admin default still wins** — a deployment whose
  Settings page already saved `glm-5.2` keeps using it until an admin changes
  it there.
- **Curated Ollama snapshot refreshed to 2026-09-24 (`CURATED_2026_09`).**
  Adds `glm-5.3`, `glm-5.3-flash` and `deepseek-v4.1-flash`; nothing was
  retired. Without this, the new defaults would carry the "not curated"
  warning badge in the model picker. Suggested alternatives now pin
  `glm-5.3` → `glm-5.3-flash` → `glm-5.2` to the front.

- **Python 3.11 or later; CI runs 3.11–3.14.** Upstream 0.6.0 dropped 3.10, so
  `requires-python`, ruff's `target-version` and the CI matrix moved with it.
  The Docker image stays on 3.12 (the lock is compiled for it). Ruff's
  `datetime.UTC` and `TimeoutError` rules now apply, which rewrote about 25
  files under `web/backend/` mechanically.
- **The fork version lives only in the web backend.** Upstream now reads the
  package version from `tradingagents.__version__` (plain `0.6.0`) and its own
  test rejects a `+hf.N` suffix there, so the fork counter moved to
  `web/backend/app/__init__.py` (`0.6.0+hf.1`, what `/api/health` reports).
  `tests/test_fork_version.py` fails if its base ever differs from the
  package's. `docs/RELEASING.md` describes the new rule.
- **A transient provider error now re-runs the whole analyst.** The node
  retry policy (3 attempts, 8 s backoff) is attached to the top-level graph
  nodes, and each analyst is one node there since 0.6.0, so a 5xx from Ollama
  Cloud in the third tool round repeats that analyst from its first step
  (data fetches are cached; the model calls are paid again). Rare, and
  bounded at three attempts.
- **CI and the image build run on `ubuntu-24.04`, not `ubuntu-latest`.** GitHub
  moves `latest` to Ubuntu 26 on 2026-10-19 (it warns on every job), which would
  change the toolchain under both workflows with no commit here. Bump the pin
  on purpose, after a local pass, when 26 is wanted.
- **CI checks run locally first.** `docs/RELEASING.md` §4 lists the full local
  pass (four Python versions, backend, frontend, ruff, `pip-audit`, the Docker
  build, the clean install), so one finished branch is pushed instead of
  fix-up commits that each cost Actions minutes.

### Fixed

- **Choosing Ollama in the interactive CLI crashed with `KeyError: 'ollama'`.**
  The fork removed the static Ollama model list (local tags 404'd against
  Ollama Cloud; the web discovers models from the endpoint), but the CLI
  model picker still looked Ollama up in it. The CLI now lists the
  configured endpoint's own models (`GET {OLLAMA_BASE_URL}/models`, with
  `OLLAMA_API_KEY` as a bearer token when set) and falls back to typing a
  model ID when the endpoint cannot be reached.
- **A fresh SQLite database could not be built, so the Playwright e2e
  suite never booted.** Migration 0003 altered `runs` with plain
  `create_foreign_key` / `alter_column`, which SQLite rejects ("No support
  for ALTER of constraints"). It now uses Alembic batch mode, which
  rebuilds the table on SQLite and issues the same ALTERs on Postgres —
  verified on Postgres 16 (identical `runs_user_id_fkey … ON DELETE
  RESTRICT`, `user_id uuid NOT NULL`); databases that already ran 0003,
  like production, are unaffected. The e2e config also created its data
  directory in `globalSetup`, which Playwright runs *after* starting the
  servers, and assumed `python`/`alembic` on PATH; it now creates the
  directory at load and uses `PW_PYTHON`, the repo `.venv`, or `python`.
  The happy-path test passes again (and checks the run's two rating
  badges agree).
- **The disk pruner never pruned checkpoints.** It looked for
  `cache/<TICKER>-<DATE>-checkpoint.sqlite`, one file per run, but the
  LangGraph saver writes one database per ticker,
  `cache/checkpoints/<TICKER>.db`, so checkpoint files accumulated forever
  (its tests seeded the same wrong names). It now deletes a ticker's
  database, with its -wal/-shm/-journal sidecars, when that ticker's newest
  run is older than `RETENTION_DAYS`; tickers with no runs are kept, as
  before. **On the first pass after deploying, stale per-ticker checkpoint
  databases on the data volume are removed** — only tickers with no run
  inside the retention window, whose checkpoints resume can no longer use.
- **"Resume" on an interrupted web run started over instead of resuming.**
  `resume_run` counted on the engine's checkpoint saver, but the web engine
  streamed the plain compiled graph and never opened a checkpoint, so a
  "resumed" run re-ran every agent and paid for every LLM call again. The
  engine now uses the begin/end checkpoint API upstream added in v0.4
  (#1249): a resumed run continues from its last completed node, and a
  clean finish clears the checkpoint. Only the Resume action resumes — a
  new run or a Retry with the same parameters shares the checkpoint's
  thread id, so it clears that checkpoint first and starts fresh, as the
  Retry contract in `web/docs/api.md` promises.
- **Web runs ignored the decision log.** The web engine built its initial
  state by hand, so the Portfolio Manager never saw lessons from earlier
  runs of the same ticker, and no web decision was ever logged to be
  settled and reflected on later. It now starts from
  `TradingAgentsGraph.create_run_state` (settle pending decisions, inject
  past context and instrument identity) and ends with `record_decision`,
  the same lifecycle as `propagate()` and the CLI. Settling runs on the
  worker thread because it fetches prices.
- **Settings showed — and could save — the wrong defaults.** Radix Select
  keeps a hidden native `<select>` in sync with its value; when saved
  defaults arrived before the matching option was registered, the browser
  rejected the value and Radix reported `""` to `onValueChange`. Research
  depth then read "No default" although depth 1 was saved (visible after
  the React 19 / Radix upgrade), and a saved provider that is no longer
  configured was silently reset to "No default" — so saving anything else
  on the page erased it. The shared `Select` wrapper now drops `""` (Radix
  forbids it as an item value, so it is never a real choice), and a saved
  provider that is not configured is listed as `<name> (not configured)`
  instead of blanking the field. Found by diffing before/after screenshots.
- **Nothing tested the web's real engine path.** Every run test set
  `FAKE_LLM=1`, which skips graph construction entirely; the v0.5.1 merge
  moved two things that path depends on, and both would only have failed
  in production. `test_run_engine_real_graph.py` now drives `_run_engine`
  offline with scripted models, including an interrupted-then-resumed run.
  Its network block also stops yfinance, which fetches through `curl_cffi`
  and bypasses Python's `socket` module.

- **Heartbeat events name the right analyst when analysts run side by side.**
  Upstream 0.6.0 runs the analysts at the same time on one shared model
  client, and the fork stored "which agent is calling" as an attribute of
  that client, so whichever analyst tagged last named every "still waiting"
  heartbeat in the UI. The label now lives in a `ContextVar`, which LangGraph
  copies per parallel node. Pinned by a test that runs two tagged nodes on one
  client behind a barrier (it failed with both events saying "News Analyst").

### Upstream

- **Synced with upstream v0.6.0** (from v0.5.1; also brings v0.5.2). HTML
  report (`complete_report.html`), a provider per model tier
  (`TRADINGAGENTS_DEEP_THINK_PROVIDER` / `…QUICK_THINK_PROVIDER`), analysts
  running at the same time, every due past decision settled during the run, a
  Yahoo search fallback while Yahoo's news feed is empty, and a 600 s Gemini
  timeout. Heads-up for the deploy: checkpoints from 0.5.2 are not resumed, so
  a run interrupted before the deploy starts over; and the memory log is now
  the `tradingagents.memory` package. Details of the eight conflicts and what
  the fork re-applied are in `docs/UPSTREAM-MERGE.md`.

### Removed

### Security

- **passlib replaced by `bcrypt` directly; bcrypt 3.2 → 5.0.** passlib has
  had no release since 2020, and its broken version probe forced a
  `bcrypt<4.0` pin, holding the password-hashing library two majors behind.
  `app/auth.py` now calls `bcrypt.hashpw` / `checkpw`. Every stored hash was
  made by passlib, so real passlib `$2b$` and `$2a$` hashes (plus the
  `ADMIN_PASSWORD_HASH_B64` form) are pinned in
  `tests/test_password_hashing.py` and verify unchanged on bcrypt 5. The
  hash recipes in `DEPLOY.md` and `web/README.md` no longer need passlib.
- **A password longer than 72 bytes no longer logs in as its first 72
  bytes.** bcrypt reads only 72 bytes, and passlib silently truncated
  longer input, so `x`×73 authenticated an account whose password was
  `x`×72 — two different passwords for one account. Account creation
  already rejected such passwords; login now refuses them too.
- **A deleted `rob@rob` account no longer comes back on restart.** Startup
  re-created the hardcoded `rob@rob` user, with the original bootstrap
  password, whenever `ROB_INITIAL_PASSWORD` was set and the row was
  missing — so deleting it in the Users UI lasted only until the next
  deploy. The seeder is removed; the admin UI (Settings → Users) is how
  accounts are made. Existing accounts are untouched, and the leftover
  variable is ignored (settings use `extra="ignore"`), but it should be
  deleted from the deploy environment.
- **The Docker image installs exact, hash-checked dependencies.** Every
  Python dependency was a `>=` floor with no lockfile, so each deploy
  installed whatever was newest that minute: no two builds were the same,
  and a hijacked release would have shipped on the next build.
  `requirements.lock` (generated by `uv pip compile --generate-hashes`,
  see `docs/RELEASING.md` §2.3) pins all 110 packages, the Dockerfile
  installs it with `pip install --require-hashes`, and the local packages
  build `--no-build-isolation` with the locked setuptools, so nothing is
  fetched unpinned. `pip check` runs at the end of the install.
- **Dependency floors raised past known advisories.** Twelve direct
  dependencies allowed versions with published advisories (e.g.
  `python-multipart>=0.0.20` — fixes up to 0.0.31; `cryptography>=44` —
  seven, fixed in 50.0.0; `langgraph-checkpoint-sqlite>=2.0.0` — four).
  Each floor is now the lowest release `pip-audit` reports clean, and
  `starlette` — imported directly in eight places — gets its own floor
  instead of whatever fastapi allows. Anyone installing without the lock
  (CLI users, dev setups) can no longer resolve to a known-vulnerable
  release.
- **pytest 9 (CVE-2025-71176) and pytest-asyncio 1.x.** pytest through
  9.0.2 used predictable `/tmp/pytest-of-<user>` directories, attackable
  by other local users. The backend's `pytest-asyncio<1.0` cap forced
  pytest < 9; the fixture failures that motivated it no longer reproduce
  (full suites green on pytest 9.1 + pytest-asyncio 1.4), so it is lifted.
- **CI now audits dependencies and tests the web app.** CI ran only the
  framework suite: the web backend and frontend suites never ran, and
  nothing checked for advisories — which is how the frontend reached 17
  (one critical) unnoticed. New jobs: web backend pytest; frontend tsc,
  vitest and build; `pip-audit` on the hash-locked requirements and
  `npm audit`, also on a weekly schedule so a newly published advisory
  fails CI with no push; and a Docker build that fails if the lock drifts
  from the pyprojects. `.github/dependabot.yml` opens weekly update PRs.
  Every action is pinned to a full commit SHA (the GHCR publish workflow
  holds a push token), jumping from checkout v4 / setup-python v5 /
  login v3 / build-push v6 to their current majors. The job token is
  read-only by default.
- **Build stage on Node 24 LTS; no compiler in the runtime image.** Node 20
  reached end of life on 2026-04-30 and gets no security fixes.
  `build-essential` shipped gcc and make in the production image although
  every locked package has a prebuilt wheel.
- **`source-map-js` 1.2.1 → 1.2.2 (GHSA-68fv-2mgg-jv7q).** The weekly
  `npm audit` job went red on 2026-10-12 with no push: a new high-severity
  advisory (event-loop denial of service through indexed source-map section
  offsets) landed against the version the frontend lockfile already pinned.
  It is a dev-only, transitive dependency (postcss, Tailwind, jsdom), so
  nothing in the shipped bundle used it, but the check is meant to stay
  green. Only the lockfile changed; `package.json` already allowed `^1.2.1`.

## [0.3.1+hf.5] — 2026-08-05

### Fixed

- **404 on refresh or direct link to any client-side route (web).** Loading
  `/new`, `/settings`, `/history`, or `/runs/<id>` directly — a refresh, a
  bookmark, a shared link — returned `{"detail":"Not Found"}` instead of the
  app, surfacing in the console as
  `new:1 Failed to load resource: the server responded with a status of 404`.
  The static mount used `StaticFiles(html=True)` on the assumption that the
  flag covers client-side routing; it does not. `html=True` only serves
  `index.html` on *directory* hits and `404.html` on misses — it never
  rewrites an unknown path to the SPA shell. In-app navigation hid the bug
  completely, because React Router handles those transitions client-side and
  never asks the server, so only a hard load could trigger it. The new
  `SPAStaticFiles` in `app/spa.py` adds the missing history fallback and
  deliberately excludes two cases so it cannot mask real errors: `/api/*`
  still 404s as JSON (HTML there would turn an API 404 into a confusing
  JSON parse failure in the client), and paths with a dotted final segment
  like `/assets/main.js` still 404 (HTML there would surface as a MIME-type
  error instead of the actual bad asset path).

## [0.3.1+hf.4] — 2026-08-05

### Added

- **Admin user management from the web UI (web).** A Users card on the Settings
  page lists every account and lets an admin create one with a username and
  password, or delete one — backed by `GET`/`POST`/`DELETE /api/users`, all
  gated on `require_admin`. Previously the only way to add an account was to
  write a hardcoded seeder in Python (`ensure_rob_user`), set a matching env var,
  and redeploy; adding a third user meant a code change. New accounts are always
  created with `role="user"` — the role is hardcoded server-side and `role` is
  absent from the request schema, so a client cannot POST its way to admin.
  Deleting a user who owns runs is refused with a 409 naming the count rather
  than cascading, because runs are the product of the app and destroying
  analysis history as a side effect of removing a login is unrecoverable.
  Delete arms on the first click and fires on the second — the rows sit close
  together and the action has no undo. Note the JWT is stateless, so deleting
  a user does **not** end a session they already hold; it expires with the
  token (default 7 days), or immediately if `JWT_SECRET` is rotated. That
  limitation is documented in `web/docs/api.md` and surfaced in the UI rather
  than left for an operator to discover.

- **Multi-user profiles (web).** Database-backed `users` table with `admin` and
  `user` roles, per-user run/history isolation, JWT claims (`id`, `username`,
  `role`), startup bootstrap of the env-configured admin account, and optional
  `rob@rob` seeding via `ROB_INITIAL_PASSWORD`. Regular users cannot access
  Settings or choose LLM provider/models — those values come from admin defaults
  enforced server-side on `POST /api/runs`.

- **Trading-terminal UI (web).** Dark default theme, HedgeFund Terminal branding,
  market color tokens, Final Trade Decision pinned at the top of run reports
  plus a hero card on the run view, and role-gated hiding of provider/model
  metadata for non-admin users.

### Changed

- **Report ordering (web).** `final_trade_decision` is now the first section in
  `ReportPanel` instead of last.

### Fixed

- **False "not curated" warnings on every Ollama model (web).** `is_curated`
  compared the full model ID against the snapshot, but `ollama.com/search?c=cloud`
  lists *base* names (`deepseek-v4-flash`) while `/v1/models` returns *tagged*
  IDs (`deepseek-v4-flash:0731`). Exact matching therefore badged models that
  were curated all along — `deepseek-v4-flash` was already in the snapshot and
  still failed to match. Matching now strips the tag, which also means a routine
  upstream tag rotation (`:0731` → `:0801`) can no longer make a known-good model
  start showing a reliability warning it never earned. A tag cannot launder a
  non-curated model: `qwen3-coder:480b` still reduces to `qwen3-coder` and stays
  flagged.

- **Stale curated snapshot (web).** Refreshed to `CURATED_2026_08` from the live
  catalog on 2026-08-05; the previous snapshot predated a full generation of
  releases (`kimi-k3`, `minimax-m3`, `gemma4`, `nemotron-3-ultra`,
  `deepseek-v4-*`), so 7 of the 18 models a typical account can reach were
  warned about despite being curated. Combined with the tag fix, a current
  account now sees zero false badges. `_suggested_alternatives` filters the
  available list through `is_curated` instead of intersecting the snapshot
  directly — the old intersection dropped every tagged variant, and a suggestion
  has to be an ID the user can actually select. Note the refresh tripped the
  `glm-5` assertion in `test_catalog_curated_flag.py`, which is the guard working
  as designed: Ollama retired `glm-5` in favour of 5.1/5.2.

- **Headline model dropped from run-error suggestions when tagged (web).**
  `_suggested_alternatives` now builds its candidate list from the live
  `/v1/models` listing, which returns tagged ids, but the GLM headline pin
  still compared bare base names. The pin silently stops firing the moment GLM
  ships with a tag — and because the list is capped at three, the headline
  model doesn't merely lose its position, it falls out of the response once
  three other curated models sort ahead of it alphabetically. The pin now
  compares base names like the rest of the path.

- **Refresh scheduled mid-drain was orphaned (web).**
  `drain_in_flight_refreshes` snapshots the in-flight tasks and then awaits,
  which yields control; a request reaching the stale-while-revalidate branch in
  that window added a task the snapshot never saw, and the unconditional
  `_in_flight_refresh.clear()` then discarded the only handle to it — leaving it
  running untracked against a client that shutdown closes moments later, i.e.
  the very orphaning the drain exists to prevent, merely narrowed. A `_draining`
  guard now makes `_schedule_background_refresh` a no-op for the duration, which
  closes the window rather than shrinking it; both callers (process shutdown and
  test teardown) have no future in which the refreshed value would be read. The
  drain also clears and lowers the guard in a `finally`, so a failure part-way
  through cannot wedge every later refresh.

- **Shutdown could skip closing the HTTP client (web).** The drain call sat
  unguarded between two `try`/`except` blocks in `shutdown_ollama`, so a future
  change that made it raise would have traded an orphaned task for a leaked TLS
  connection pool. Wrapped to match its neighbours.

- **Orphaned catalog refreshes on shutdown (web).** `ollama_models` schedules
  stale-while-revalidate refreshes with a fire-and-forget `asyncio.create_task`,
  and nothing ever awaited them. `shutdown_ollama` cancelled the two tasks it
  owns but not these, so a restart mid-refresh closed the event loop on a live
  task — asyncio logged `Task was destroyed but it is pending!` and the HTTP
  request was abandoned, while `upstream_http.close_client()` pulled the
  connection pool out from under it. New `drain_in_flight_refreshes()` settles
  them (bounded wait, then cancel-and-await) and the shutdown hook calls it
  *before* closing the client. Note `task.cancel()` alone was never sufficient:
  it only requests cancellation, leaving the task in state `cancelling` until
  the loop runs it again.

- **Backend test teardown (web).** The autouse `_reset_ollama_cache` fixture is
  now `async` so it can *await* the drain above. As a sync fixture it could
  only call `task.cancel()`, and pytest-asyncio closed the per-test loop before
  the cancellation was processed — surfacing as two `ERROR at teardown` /
  `RuntimeError: Event loop is closed` in
  `test_ollama_models_failure_keeps_last_good.py`.

- **`[tool.uv.sources]` path (web backend).** `tradingagents` pointed at `..`,
  which resolves relative to `web/backend/` and therefore at `web/` — a
  directory with no `pyproject.toml`. Every uv-based install failed with "does
  not appear to be a Python project", including the `uv sync --extra dev` route
  that `dev-install.md` documents. Corrected to `../..`. Plain pip was immune
  because it ignores `[tool.uv.sources]` entirely, which is why this went
  unnoticed.

- **Unpinned test dependencies (web backend).** `pytest-asyncio` is now capped
  `<1.0`: the 1.x per-test loop and fixture-finalisation changes break
  `test_rate_limit.py` ("There is no current event loop in thread 'MainThread'")
  and three `test_runs_preflight_probe.py` tests, so an uncapped `>=0.24` let a
  fresh install silently resolve to 1.x and drop the suite from all-green to
  3 failed / 5 errors. Also added an explicit `psycopg[binary]` dev dep —
  `pytest-postgresql` auto-loads via entry points and imports `psycopg` at
  collection time, so on a host with no system libpq (macOS without Homebrew)
  the entire session aborted before running a single test.

- **Migration 0003 (Postgres).** Cast bootstrap admin UUID literals in raw SQL so
  `alembic upgrade head` succeeds on PostgreSQL (asyncpg rejected varchar binds
  against UUID columns).

- **CI (upstream gate).** Register the `asyncio` pytest marker, skip
  `test_run_service_error_format` when FastAPI is not installed, re-export
  `detect_asset_type` from `cli.utils`, classify bare `BTCUSD`/`ETHUSD` as
  crypto, and bring `web/backend` in line with strict `ruff check .` (plus
  exclude `web/backend/build` artifacts).

## [0.3.1+hf.1] — 2026-07-08

### Added

- **Upstream v0.3.1 merge.** Integrated `TauricResearch/TradingAgents`
  v0.3.0–v0.3.1: debate/risk router crash-safety (#1088), checkpoint thread
  identity (#1089), verified data-access contract, provider registry (Bedrock
  bearer auth, NIM/Kimi/Groq/Mistral/openai_compatible), FRED + Polymarket
  vendors, nullish-float structured-output coercion (#1058), and upstream CI
  gate.

- **Run stats wiring (web).** `run_service` passes `AnalystWallTimeTracker`
  + `StatsCallbackHandler` into the engine so `runs.stats` persists token
  counts and per-analyst wall times. `StatsCallbackHandler` lives in
  `tradingagents/stats_handler.py`.

- **Postgres password rotation helper (`web/backend/scripts/rotate_db_password.py`).**
  One-shot `ROTATE_DB_PASSWORD=… python …/rotate_db_password.py` for
  Coolify operators replacing the initial `PLACEHOLDER` password.

### Changed

- **Deployment and README docs.** [`DEPLOY.md`](DEPLOY.md) documents
  Coolify Postgres, GHCR prebuild, lite preset, and `glm-5.2` defaults;
  operations guide covers env deduplication and DB password rotation.

### Fixed

- **FastAPI `Query` deprecation.** `GET /api/runs/{id}/report` uses
  `pattern=` instead of deprecated `regex=`.

## [0.2.5+hf.7] — 2026-07-08

### Changed

- **Default Ollama model (`glm-5.2`).** `UserDefaults` now ships
  `llm_provider=ollama` with `quick_think_llm` and `deep_think_llm` both
  set to `glm-5.2` so fresh installs and the New Run form pre-select the
  current GLM flagship. Added `glm-5.2` to the curated cloud snapshot;
  probe-failure alternatives pin the newest GLM headline first.

## [0.2.5+hf.6] — 2026-07-08

### Fixed

- **`httpx[http2]` dependency.** The shared `upstream_http` client enables
  HTTP/2 for Ollama Cloud multiplexing, but the Docker image only installed
  bare `httpx` — missing the `h2` extra caused every Ollama probe and model
  catalog fetch to fail with `ImportError` on production deploys. Both
  `pyproject.toml` files now declare `httpx[http2]`.

## [0.2.5+hf.5] — 2026-07-08

### Added

- **GHCR publish workflow (`.github/workflows/docker-publish.yml`).** Builds
  and pushes the Coolify image to `ghcr.io/kskylespence/tradingagents` on
  every `v*-hf.*` tag (and via manual dispatch) so small VPS hosts can pull
  a prebuilt image instead of running `npm ci` + dual `pip install` on-box
  during deploy. Documented in [`DEPLOY.md`](./DEPLOY.md) § Prebuilt image.

- **Lite VPS operator docs.** [`DEPLOY.md`](./DEPLOY.md) now documents minimum
  VPS sizing, swap for deploy builds, GHCR pull workflow, and OOM/CPU
  triage. [`web/docs/operations.md`](./web/docs/operations.md) adds a
  **Lite VPS preset** env block and **VPS troubleshooting** table (deploy
  vs first-run correlation). [`.env.example`](./.env.example) mirrors the
  preset.

- **Upstream merge tracker ([`docs/UPSTREAM-MERGE.md`](./docs/UPSTREAM-MERGE.md)).**
  Schedules the v0.3.1 merge as a dedicated task — stability fixes, not a
  CPU emergency.

- **Lite form defaults (`UserDefaults`).** Fresh installs now return
  `research_depth=1` and `analysts=["market","social"]` from
  `GET /api/settings/defaults` until the user saves different choices,
  reducing first-run LLM call volume on small hosts.

### Changed

- **Ollama warmup gated (`upstream_warmup`).** The lifespan hook no-ops
  unless `OLLAMA_BASE_URL` is explicitly set and Ollama is the active
  provider or appears in `available_providers()`. OpenAI-only VPS deploys
  no longer probe `localhost:11434` on a 4-minute background loop.
  Tests: `web/backend/tests/test_lifespan_upstream_warmup.py` (+2).

## [0.2.5+hf.4] — 2026-05-24

### Added

  outbound call to Ollama (catalog list + per-model liveness probe) now
  routes through a single singleton `httpx.AsyncClient` wired with
  HTTP/2, `Limits(max_keepalive=10, max_connections=20,
  keepalive_expiry=30s)`, and `Timeout(connect=10, read=15, write=10,
  pool=10)`. Three resilience layers wrap it:
  (1) **tenacity** retries on transient transport errors
  (`ConnectError`, `ConnectTimeout`, `ReadTimeout`, `WriteTimeout`,
  `RemoteProtocolError`, `PoolTimeout`) and on 429 / 5xx responses,
  with `wait_exponential_jitter(initial=0.5, max=8.0)`,
  `stop_after_attempt(3) | stop_after_delay(25s)`;
  (2) **`Retry-After` header honouring** — both integer-seconds and
  HTTP-date forms (RFC 7231 §7.1.3) are parsed and slept verbatim
  before the next retry, capped at 30s, so we obey Ollama Cloud's own
  backpressure signal instead of amplifying it;
  (3) **circuit breaker** (`circuitbreaker.CircuitBreaker`) that opens
  after 5 consecutive failures, stays open for 30s, then half-opens
  for one trial probe before closing. The motivation is the documented
  Ollama Cloud instability (`ollama/ollama#14673` Mar 2026 reliability
  degradation, `#15419` frequent 503 bursts, `#15910` mid-call
  connection resets, `#13770` client-side ConnectTimeout) — Ollama
  has not published a status page, so the app must absorb upstream
  chaos by design. The previous catalog path used `connect=2.0s` with
  no retry; a single TCP RTT spike flipped the user-visible alert red
  until the next 30s poll. Layered logging at every transition —
  `upstream_http.retry_attempt`, `upstream_http.retry_after_honored`,
  `upstream_http.circuit_opened/half_open_probe/closed` — gives
  operators grep-friendly triage. Tests:
  `web/backend/tests/test_upstream_http.py` (9).

- **Hysteresis on `last_probe_status()` (`app.services.ollama_models`).**
  A rolling-3 deque of attempt outcomes per `base_url`; status flips
  to `"down"` only when 2-of-3 recent attempts failed. THIS is the
  load-bearing user-visible change of v0.2.5+hf.4: a single 2-second
  TCP spike used to flash the red alert until the next poll cycle.
  After hysteresis, single transients are absorbed silently while two
  failures in a row legitimately reports `"down"`. Companion
  `recent_attempts()` exposes the deque as a list-of-dicts for the
  health endpoint so the UI can render a "last 3 polls" indicator.
  Tests: `web/backend/tests/test_ollama_models_resilience.py` (8).

- **Stale-while-revalidate in `list_ollama_models()`.** When the cache
  is populated but expired (>5min), the function returns the stale
  list IMMEDIATELY and spawns a background refresh task. The
  user-facing catalog endpoint stays snappy (no cold-fetch latency
  every 5 minutes); the cache renews concurrently. `_in_flight_refresh`
  deduplicates concurrent stale-serve requests so we never schedule
  parallel refreshes for the same base_url.

- **Lifespan `upstream_warmup` hook
  (`web/backend/app/lifespan_hooks/upstream_warmup.py`).** On startup:
  spawns a fire-and-forget `list_ollama_models()` call (20-second
  internal timeout) so the singleton client's DNS + TLS handshake to
  Ollama Cloud is paid before the first user-facing request hits it.
  Also spawns a background refresh loop running `list_ollama_models()`
  every 240 seconds (just before the 5-min cache TTL boundary) so the
  cache never goes cold during steady-state operation. On shutdown:
  cancels the refresh task, awaits it, then `upstream_http.close_client()`
  to release the pool. Warmup MUST NOT block startup — pathological
  hangs in `list_ollama_models` are bounded by `asyncio.wait_for` and
  the app starts anyway. Tests:
  `web/backend/tests/test_lifespan_upstream_warmup.py` (3).

- **Per-run wall-clock safety net
  (`TRADINGAGENTS_RUN_MAX_SECONDS`).** `app.services.run_service._run_async`
  now wraps the engine call in `asyncio.wait_for(_run_engine(...),
  timeout=run_max)` with a default of 1800 seconds (30 minutes). On
  `asyncio.TimeoutError` the cooperative `cancel_event` is set so the
  engine's worker thread stops cleanly at the next chunk boundary,
  the run is marked `failed` with a clear "exceeded
  TRADINGAGENTS_RUN_MAX_SECONDS" error, and `GLOBAL_RUN_LOCK` is
  released by the existing `finally:` cleanup so the next run can
  proceed. This is the outer safety net for the deadlock surface the
  Layer-4 heartbeat could observe but not kill — without it, a hung
  LLM call holds the single-concurrent-run lock indefinitely
  (the 2026-05-22 56-minute hang in commit `2ccfeda` could have
  blocked every subsequent run if the user hadn't cancelled
  manually). Tests:
  `web/backend/tests/test_run_service_timeout.py` (2).

### Changed

- **`/api/health` Ollama block enriched with `recent_attempts` +
  `circuit_state`.** Backwards-compatible additive fields on the
  existing `ollama: {...}` subblock. `recent_attempts` is a list of
  the last-3 probe outcomes (`{at, ok, error}`) so the UI can render
  a "last 3 polls" indicator; `circuit_state` is one of `"closed" |
  "open" | "half_open"` so the frontend can render a yellow
  "recovering" pill during half-open or a "cooling down" notice
  during open instead of the binary red-or-nothing alert. Schemas:
  `app.schemas.OllamaHealth` + `app.schemas.OllamaAttempt` (new).
  Frontend mirror: `web/frontend/src/lib/types.ts`.

- **`OllamaUpstreamAlert.tsx` renders three calibrated states.**
  `closed` + `status: "ok"` → no alert; `closed` + `status: "down"`
  → existing red sustained-outage alert (now only fires after
  hysteresis confirms 2-of-3 failures, not on a single transient);
  `half_open` → yellow "recovering — upstream cooling down" pill
  (`role="status"`, amber palette); `open` → red "upstream in
  cool-down" with explanation of the breaker behavior. The
  validation-error branch is unchanged. Tests:
  `web/frontend/src/__tests__/OllamaUpstreamAlert.circuit.test.tsx` (3).

### Fixed

- **The catalog/health probe no longer flaps on a single transient.**
  Pre-`hf.4` symptom: `/api/health` polled every 30s; one
  `ConnectTimeout('')` (2-second TCP timeout against `ollama.com/v1`)
  flipped `ollama.status` to `"down"`, surfacing the red
  `OllamaUpstreamAlert` on NewRun. Combined with the wider connect
  timeout (10s vs 2s), retry-on-transient, and 2-of-3 hysteresis, a
  single transient is now absorbed silently. The four-layer defense
  added in `2ccfeda` (v0.2.5+hf.3) hardened the *run* pipeline; this
  pass hardens the *health/catalog* pipeline to the same standard.

- **`GLOBAL_RUN_LOCK` no longer holds indefinitely on a stuck run.**
  See "Per-run wall-clock safety net" above. The 30-minute timeout
  ensures the lock is always released within a bounded window even
  when every other resilience layer fails.


- **Pre-flight liveness probe on `POST /api/runs` and `/retry`.** A
  real CRM run on 2026-05-22
  (`5ee02744-f384-4db4-8332-f84a3a8e3990`) hung for 56 minutes 34
  seconds because the engine was committed to a `kimi-k2-thinking`
  quick-think model that Ollama Cloud could not respond to — the
  one-click Retry above turns "fix the form" into "fix the long wait",
  but nothing was checking model liveness *before* the engine launched.
  The new `app.services.ollama_models.probe_model_liveness(model_id)`
  issues `POST {OLLAMA_BASE_URL}/chat/completions` with a no-op `ping`
  tool function and `tool_choice="auto"` (deliberately exercising the
  failure surface from `ollama/ollama#14542` — 500s emerge only when
  `tools=[…]` is present), 15-second read timeout, and reasoning-aware
  `max_completion_tokens` (200 for `requires_reasoning_split` or
  `"thinking"`-in-model-id; 1 otherwise — thinking models need budget
  to think before emitting a token). Result is one of
  `ok` / `timeout` / `http_5xx` / `http_4xx` /
  `degraded_empty_response` (the last when HTTP 200 returns empty
  content with no tool_calls and a non-`stop` finish_reason — a real
  failure mode for OpenAI-SDK consumers). 5xx responses are scanned for
  Ollama's `(ref: <uuid>)` upstream correlation ID. Cache TTL is 60s
  for healthy entries, 30s for unhealthy entries — long enough to
  dedup two POSTs in quick succession, short enough that recovery is
  reflected promptly. The router's existing
  `_validate_models_against_catalog` was refactored to
  `_validate_and_probe` and is called from BOTH `POST /api/runs` and
  `POST /api/runs/{id}/retry` so retrying a failed run cannot re-stage
  the original hang. On probe failure the 400 returns a structured
  `RunValidationError` (`code: upstream_model_unhealthy`,
  `unhealthy_models[]`, `suggested_alternatives[]`); the alternatives
  list is the intersection of `CURATED_2026_05`, the cached
  `/v1/models` listing, and the cached-healthy set (sorted
  alphabetically with `glm-5` pinned first when present, max 3). The
  frontend `OllamaUpstreamAlert` was extended with a `validation` prop
  that renders unhealthy models + ref IDs + clickable alternative
  badges; `NewRun.tsx` captures the 400 detail on mutation `onError`.
  Tests: `web/backend/tests/test_runs_preflight_probe.py` (10),
  `web/frontend/src/__tests__/OllamaUpstreamAlert.validation.test.tsx`
  (6).

- **In-run heartbeat for slow LLM calls (`llm_call_pending` SSE
  event).** Defense-in-depth on top of the pre-flight probe above. The
  56-minute hang above completed *7 successful LLM calls* before the
  8th stalled — proof that a probe-time healthy model can degrade
  mid-run, and that even a perfect pre-flight check cannot prevent the
  long-silent-then-fail UX on its own. The new wrapper around
  `NormalizedChatOpenAI.ainvoke` / `.invoke` emits an
  `llm_call_pending` event every 30 seconds while a call is pending,
  with `model`, `agent` (e.g. *"Fundamentals Analyst"*),
  `elapsed_seconds`, and `soft_warning: true` once elapsed ≥ 90s.
  `WebRunObserver.emit_progress` already had the
  thread-safe-from-worker plumbing (it uses
  `run_coroutine_threadsafe` when called off the main loop), so the
  heartbeat reuses that path. `agent_hint` is plumbed through
  `GraphSetup` and `trading_graph.py` so each LangGraph node tags its
  LLM calls with the role currently running. The frontend `RunView.tsx`
  renders the latest heartbeat as an inline status row beneath the
  active agent (*"Fundamentals Analyst waiting on kimi-k2-thinking…
  90s — provider may be unhealthy"*); the row is replaced when the
  next non-heartbeat event arrives. Users can now react to a stall
  within a minute rather than waiting 30+ minutes for the retry
  envelope to exhaust before seeing any error. The existing
  `GLOBAL_RUN_LOCK` + cancel path is unchanged — heartbeats are
  observational, not interventional. Tests:
  `tests/test_llm_call_heartbeat.py` (Python, fake-clock based to
  avoid sleeping in CI),
  `web/frontend/src/__tests__/RunView.heartbeat.test.tsx` (3).

- **One-click Retry button on failed and cancelled runs.** Until now,
  every transient upstream LLM failure forced the user back to
  `NewRun.tsx` to re-fill ticker, date, provider, models, analysts,
  depth, language, checkpoint, and thinking-config from scratch. The
  new `POST /api/runs/{id}/retry` endpoint reconstructs a `RunRequest`
  from the parent row's persisted columns and delegates to the same
  submit path as `POST /api/runs` (including catalog re-validation),
  returning `{run_id, parent_run_id}` — same response shape as
  `/resume`. Two button placements in
  `web/frontend/src/routes/RunView.tsx` for two reading paths: primary
  in the header alongside Cancel/Resume, secondary inside the error
  banner so the affordance sits visually adjacent to the failure
  reason. Surfaces only when status is `failed` or `cancelled`
  (`completed` / `running` / `queued` aren't retry-shaped;
  `interrupted` already has `/resume`). Triggered by run
  `95629918-f57a-4bc3-a95f-16d5f66318e2`, where an Ollama Cloud
  `ref: fd44ca4b-...` HTTP 500 dead-ended a CRM analysis and the user
  had to re-fill the entire form. Tests:
  `web/backend/tests/test_runs_retry.py` (7),
  `web/frontend/src/__tests__/RunView.retry.test.tsx` (4).

- **`ADMIN_PASSWORD_HASH_B64` env-var fallback.** Coolify (and likely
  other PaaS env-var stores) silently interpolate `$<name>` references
  inside values *regardless* of their "literal" / "multiline" flags.
  bcrypt hashes always contain three `$` characters
  (`$2b$<cost>$<salt+digest>`), so each `$<chars>` segment is dropped to
  empty and the container receives a 45–46-char truncated hash that
  bcrypt cannot verify against any password. The new
  `admin_password_hash_b64` setting in `web/backend/app/config.py`
  accepts the base64 of the bcrypt hash (base64 has no `$` chars to
  interpolate) and a `@model_validator(mode="after")` decodes it into
  the canonical `admin_password_hash` at startup. The deploy still
  fails loudly via `min_length=60` if neither form is set or both
  decode to <60 chars. New tests:
  `test_settings_accepts_admin_password_hash_b64`,
  `test_settings_rejects_malformed_admin_password_hash_b64`.

### Changed

- **Per-model `read_timeout_seconds` for reasoning/thinking models.**
  The 120-second global read-timeout added in the previous hardening
  pass is the right floor for fast models but a hostile ceiling for
  reasoning models — `kimi-k2-thinking`, `gpt-oss:120b` with
  `reasoning_effort != "none"`, and `deepseek-v3.2` in reasoning mode
  can legitimately need 2–4 minutes per call when responding
  correctly, and the previous 120s cap turned every healthy slow call
  into a timeout that grew (via 5 SDK retries + LangGraph node retries)
  into a 30+ minute envelope. The `ModelCapabilities` dataclass in
  `tradingagents/llm_clients/capabilities.py` gained an optional
  `read_timeout_seconds: int | None` field, populated for the known
  reasoning models (`kimi-k2-thinking` / `kimi-k2.5` / `kimi-k2.6` →
  300; `gpt-oss:120b` / `gpt-oss:20b` → 300; `deepseek-v3.2` → 240),
  with `_BY_PATTERN` regex coverage for forward-compat
  (`^kimi-k2.*-thinking$`, `^.+:thinking$`). Precedence in
  `openai_client._construct_timeout` is **env `TRADINGAGENTS_LLM_READ_TIMEOUT`
  > capability override > 120s default** — operators who deliberately
  set a deploy-wide tight latency budget still win. The frozen
  dataclass is back-compat: existing `ModelCapabilities(...)`
  constructor calls without `read_timeout_seconds` still work. Tests:
  `tests/test_per_model_timeout.py` (7).

- **Curated Ollama Cloud catalog flag + UI deprioritization signal.**
  Two related concerns surfaced once the live model discovery from the
  previous Ollama-Cloud fix started returning ~39 models from
  `/v1/models` — Ollama Cloud's curated lineup (visible at
  `https://ollama.com/search?c=cloud`) is roughly half of what
  `/v1/models` advertises, and models *not* in the curated view tend
  to be older or de-prioritized SKUs with known reliability issues
  (`kimi-k2-thinking` is the smoking gun, but `qwen3-coder:480b`,
  `gemma3:4b` and several others match the pattern; see
  `ollama/ollama#15453` for the 95% failure rate snapshot). New
  `app.services.ollama_curated.CURATED_2026_05` frozenset captures
  the active cloud catalog as of 2026-05-23 (refresh quarterly).
  `is_curated(model_id) -> bool` is reused by both the catalog flag
  and the pre-flight probe's `suggested_alternatives` algorithm.
  `/api/catalog/models?provider=ollama` now emits `curated: bool` on
  each model (`CatalogModel.curated: Optional[bool]`), and
  `response_model_exclude_none=True` on the endpoint keeps non-Ollama
  responses from leaking the field. Frontend `NewRun.tsx` uses a new
  `<ModelOptionLabel>` + `sortCuratedFirst()` extracted into
  `web/frontend/src/components/ModelOptionLabel.tsx` (the
  jsdom-hang-friendly extraction pattern that `OllamaUpstreamAlert`
  established earlier) — curated models sort first; non-curated render
  with a `⚠` prefix and a tooltip naming three safer alternatives
  (*"Not in Ollama's active cloud catalog. May have reliability
  issues — consider glm-5, kimi-k2.6, or glm-5.1."*). `undefined`
  curated is treated as curated so older backends and non-Ollama
  providers don't get retroactive warning badges. Explicitly: we do
  NOT hide deprioritized models — they're still legitimately
  selectable, just risky. Tests:
  `web/backend/tests/test_catalog_curated_flag.py` (5),
  `web/frontend/src/__tests__/NewRun.curated.test.tsx` (8).

- **Per-provider `max_retries` defaults for OpenAI-compatible LLM
  clients.** The vendored OpenAI SDK defaults to `max_retries=2` with
  sub-second backoff — 3 total attempts inside ~2 seconds, useless
  against any sustained provider transient. (The Ollama Cloud HTTP 500
  that triggered this hardening pass exhausted all three attempts in
  1.75 seconds.) Cloud OpenAI-compatible providers (xai, deepseek,
  qwen*, glm*, minimax*, ollama, openrouter) now default to `5`
  retries — a ~32-second envelope with exponential backoff and jitter,
  matching the order-of-magnitude transient-LLM recovery window seen
  in practice. Native `openai` stays at `2` because OpenAI's own infra
  is reliable and extra retries amplify rate-limit penalties.
  `TRADINGAGENTS_LLM_MAX_RETRIES` (integer) overrides per-provider
  defaults at the env layer; explicit `max_retries` kwarg still wins.
  Precedence: kwarg > env var > per-provider default.

- **Explicit HTTP timeout on chat completions.** Chat-completions
  previously inherited httpx's 10-minute default, which let a hung
  upstream pin the `GLOBAL_RUN_LOCK` (single-concurrent-run lock) for
  the full window before the run dies. The new default is
  `httpx.Timeout(connect=10s, read=120s, write=10s, pool=10s)`. The
  120-second read is generous enough for thinking-model first-token
  latency but bounded so a hung upstream releases the run lock instead
  of pinning the app for minutes. `TRADINGAGENTS_LLM_READ_TIMEOUT`
  (seconds) replaces only the read field; explicit `timeout` kwarg
  replaces the whole `Timeout` object.

- **Node-level `RetryPolicy` on every LangGraph node.** A second
  resilience layer on top of the SDK retries above. LangGraph v1
  attaches retry policies per node (the `retry_policy` field on
  `StateNodeSpec`), not on `compile()` —
  `tradingagents/graph/trading_graph.py` mutates `workflow.nodes` to
  stamp a shared `_TRANSIENT_RETRY_POLICY` (max_attempts=3,
  initial_interval=8s, backoff_factor=2.0, jitter=True) on every node
  at all three compile sites (no-checkpointer, with-checkpointer,
  cleanup recompile). Catches `openai.InternalServerError`,
  `openai.APITimeoutError`, `openai.APIConnectionError`, and
  `httpx.RemoteProtocolError`. Why both layers: SDK retries handle
  transient *request* failures fast (≤32 s envelope); graph retries
  handle transient *node-execution* failures — including those that
  bubble past the SDK as raised exceptions — with the longer 8–16 s
  spacing that catches recoveries the tighter SDK window misses. Two
  layers cover different transient profiles without over-doubling
  cost (graph retries reuse the same node input; SDK retries reuse
  the same HTTP payload).

- **Engine errors are classified into operator-actionable strings
  before being persisted to `runs.error_message`.** The previous
  catch-site format `f"{type(exc).__name__}: {exc}"` produced a
  stack-trace-shaped string (`InternalServerError: Error code: 500 -
  {'error': 'Internal Server Error (ref: fd44ca4b-...)'}`) that gave
  the user no usable next step. The new
  `_format_engine_error(exc, provider)` helper in
  `web/backend/app/services/run_service.py` recognises the OpenAI SDK
  exception hierarchy and renders complete sentences naming the
  provider, surfacing the upstream `ref:` correlation ID, and
  suggesting next actions: `InternalServerError` / generic 5xx →
  *"Upstream provider error (ollama, HTTP 500). This is usually
  transient. Reference: fd44ca4b-... Click Retry below, or pick a
  different model if it persists."*; `APITimeoutError` → *"timed out
  … try a smaller/faster model"*; `APIConnectionError` /
  `httpx.ConnectError` → *"Could not reach … verify network and
  base URL"*; `AuthenticationError` → *"Authentication failed …
  verify the API key environment variable"*; `RateLimitError` →
  *"Rate limited … wait and Retry"*; `BadRequestError` → preserves
  full upstream detail (it's usually a config bug needing the detail
  to fix). Anything unrecognised falls back to the legacy
  `repr`-style so unknown failure modes still leave a usable trace.
  Classification ordering matters because `APITimeoutError` inherits
  from `APIConnectionError`, and `AuthenticationError` /
  `RateLimitError` / `BadRequestError` all inherit from
  `APIStatusError` — the 5xx branch explicitly excludes them so a
  quirky provider returning `status_code=500` on an auth error
  doesn't get mis-classified. No schema change: the formatted string
  goes into the existing `error_message` `Text` column.

- **`bcrypt<4.0` pin.** passlib 1.7.4 (still its last released version)
  reads `bcrypt.__about__.__version__` to choose its backend. That
  attribute was removed in bcrypt 4.0, so every `bcrypt.verify()`
  emits `(trapped) error reading bcrypt version` and on some hosts the
  fallback path silently fails verification. Pinning to the last 3.x
  release restores passlib's fast path and removes the warning. Drop
  the pin when passlib ships a release that drops the version check
  (track [passlib#190](https://foss.heptapod.net/python-libs/passlib/-/issues/190)).

- **Dropped the bespoke `_is_https()` / `is_secure_request()` helpers.**
  Replaced with `request.url.scheme == "https"`, which Starlette's
  `ProxyHeadersMiddleware` (enabled via uvicorn `--proxy-headers`) sets
  correctly behind a trusted reverse proxy. The previous helpers parsed
  the raw `X-Forwarded-Proto` header directly, which would have been
  attacker-controllable in any deployment topology without a strict
  proxy whitelist.

### Fixed

- **Ollama provider/model dropdowns now reflect what the configured
  endpoint can actually serve.** Two related bugs in one fix. (1) The
  hardcoded Ollama entries in `tradingagents/llm_clients/model_catalog.py`
  listed *local-Ollama* tags (`qwen3:latest`, `glm-4.7-flash:latest`,
  `gpt-oss:latest`) — but the deployed app points `OLLAMA_BASE_URL` at
  Ollama Cloud (`https://ollama.com/v1`), whose model IDs are different
  (`gpt-oss:120b`, `qwen3-coder:480b`, `glm-4.7`, …). The UI offered the
  user three model names that physically could not exist on the
  configured endpoint, producing a 10-second-late `NotFoundError: model
  "qwen3:latest" not found` from the engine's first chat-completions
  call. The catalog now lives-discovers Ollama models at request time
  via `GET {OLLAMA_BASE_URL}/models` (the OpenAI-compatible list
  endpoint that both local and Cloud Ollama implement), with a 5-minute
  TTL cache that returns the last-good list on upstream failure so the
  UI never goes blank. (2) `GET /api/catalog/providers` used to return
  every provider the codebase knew about, regardless of whether the
  deployment had credentials for any of them. The deployed app today
  has only an Ollama Cloud token, so picking any other provider 401'd /
  404'd ~10s into the run. Providers are now filtered by env-credential
  presence (`tradingagents.providers.available_providers`), so the
  dropdown is honest about what's actually wired up. Defense in depth:
  `PUT /api/settings/defaults` and `POST /api/runs` both validate the
  picked model against the live catalog and 400 before any state is
  persisted; `GET /api/settings/defaults` auto-heals stale saved
  values (the previously-saved `qwen3:latest` returns as `null` so the
  form re-prompts). `GET /api/health` gains an optional `ollama` block
  reporting upstream reachability when Ollama is the active provider.
  The probe distinguishes `"ok"` (last fetch succeeded — `model_count`
  may legitimately be `0`), `"down"` (last fetch failed — `error`
  carries the reason), and `"unknown"` (no probe attempted in this
  process) so an account with zero provisioned models doesn't trip a
  false "down" alert. The `New Analysis` form now shows an inline
  warning (`useHealth()` polls /api/health every 30s) when the
  selected provider is Ollama and the upstream probe says down, so the
  user gets the failure signal before submit instead of 10 seconds
  after. `GET /api/health` is now typed end-to-end via a
  `HealthResponse` Pydantic model mirrored in
  `web/frontend/src/lib/types.ts`.
- **Alembic migration `0002` adds the missing `login_attempts.id` column.**
  The 0001 migration omitted any primary key from `login_attempts` (the
  table is queried by `(ip, attempted_at)`, so a PK isn't needed for the
  hot path), but the ORM in `app/models.py` declares `id` as the
  primary key — meaning SQLAlchemy emits `INSERT ... RETURNING id` on
  every rate-limit record. On Postgres this 500'd every login attempt
  (`UndefinedColumnError: column login_attempts.id does not exist`).
  Test suites missed it because `tests/conftest.py` uses
  `Base.metadata.create_all` (which generates schema from the ORM, not
  from migrations), so the production-only migration-vs-ORM drift was
  invisible. The 0002 migration drops and recreates the table — losing
  a few rate-limit rows is safe because the limiter's in-memory state
  is also persisted to the same table.
- **Dockerfile `COPY --from=fe` now sources from where vite actually
  writes.** `web/frontend/vite.config.ts:25` sets `outDir` to
  `path.resolve(__dirname, "../backend/app/static")` — convenient for
  local dev (the build lands directly in FastAPI's static dir without a
  copy step) but inside the Docker `fe` stage that path resolves to
  `/backend/app/static`, not the conventional `/fe/dist`. The Dockerfile
  now copies from the correct location and adds a `test -s
  /backend/app/static/index.html` assertion so a future regression
  (e.g. a CACHED-but-empty BuildKit layer) fails loudly at build time
  instead of producing an image with no SPA assets.
- **`web/frontend/src/lib/assetType.ts` is now tracked.** The repo-root
  `.gitignore` had a bare `lib/` pattern (from the stock Python
  template) that recursively matched `web/frontend/src/lib/`. The
  earlier sibling files (`api.ts`, `sse.ts`, etc.) were already tracked
  before that rule landed; `assetType.ts` added later was silently
  ignored, breaking the frontend build on every fresh clone. The
  Python-packaging patterns in `.gitignore` (`build/`, `dist/`, `lib/`,
  etc.) are now scoped to repo root with leading slashes.

### Removed

- **The three `CLAUDE.md` files dropped from public tracking.** Root,
  `web/backend/`, and `web/frontend/` `CLAUDE.md` are now git-ignored
  — they're local-only AI-session conventions and their dense
  internal-conventions content was not worth exposing as part of the
  public fork's surface area. Earlier versions remain in git history
  (cannot be retroactively scrubbed without a destructive force-push
  that would break existing clones). The `.gitignore` also gained
  pre-emptive patterns for `THREAT-MODEL*.md`, `SECURITY-REVIEW*.md`,
  `*.security.md`, and `.security/` so future security-review output
  never reaches the public repo accidentally.

### Security

- **Three production secrets now hard-required at startup.** `JWT_SECRET`,
  `FERNET_KEY`, and `ADMIN_PASSWORD_HASH` no longer have defaults in
  `web/backend/app/config.py`. Pydantic refuses to construct `Settings`
  if any is unset or shorter than its enforced `min_length` (32 / 44 /
  60). Closes the misconfigured-deploy failure mode where the previous
  `default="dev-jwt-secret-change-me"` left a publicly-known signing key
  in effect whenever an operator forgot to set the env var — anyone
  reading the public fork could have forged a valid admin JWT.
- **Login rate-limit no longer bypassable via spoofed `X-Forwarded-For`.**
  `services/rate_limit.py:client_ip` previously read the leftmost XFF
  entry, which is directly attacker-controllable even behind a trusted
  proxy. Now reads `request.client.host`, populated from the trusted
  proxy hop by uvicorn's `--proxy-headers --forwarded-allow-ips='*'`
  flag added to `entrypoint.sh`. Without this fix, an attacker could
  rotate spoofed XFF on every `/api/auth/login` call and brute-force the
  admin password at unrestricted rate.
- **Content-Security-Policy `script-src` no longer permits
  `'unsafe-inline'`.** The Vite production build emits only external
  module scripts, so the directive was unused but dangerous: a future
  commit adding `rehype-raw` to the report renderer would have turned
  any LLM-injected `<img onerror=>` into stored XSS without CSP
  catching it. `style-src` keeps `'unsafe-inline'` because Tailwind
  needs it for utility-class injection.
- **Container runs as non-root `tradingagents` (UID 10001).** Dockerfile
  adds the user, chowns `/data/tradingagents` and `/app`, and switches
  via `USER tradingagents` before the entrypoint. Limits the blast
  radius of any code-execution attack against the running process —
  previously a successful exploit landed as root with full write access
  to the mounted volume.

### Operations

- **`DEPLOY.md` documents the Coolify `$`-mangling trap end-to-end.**
  New "Coolify-specific gotcha" callout in Step 1, the env-var table
  now lists `ADMIN_PASSWORD_HASH` and `ADMIN_PASSWORD_HASH_B64` as
  alternatives (with footnote ¹), and Troubleshooting adds a "Login
  returns 401 on the correct password" section with a copy-paste
  diagnostic that exec's into the container to dump
  `os.environ['ADMIN_PASSWORD_HASH']` and run a live bcrypt verify.

## [0.2.5+hf.1] — 2026-05-21

First cut of the fork as a versioned artifact. Captures every fork-only
commit landed on `main` between upstream tag `v0.2.5` and this release —
notably the Web UI surface, the Coolify-targeted deploy pipeline, and a
handful of upstream-PR backports that hadn't yet shipped in upstream
`main`.

**Baseline:** built on [`TauricResearch/TradingAgents` v0.2.5](https://github.com/TauricResearch/TradingAgents/releases/tag/v0.2.5).

### Added

- **Web UI — single-tenant FastAPI backend + React frontend.** A
  login-gated browser interface to the trading-agents pipeline: kick off
  runs, watch agent status and reports stream in over SSE, browse run
  history, manage per-provider API keys. Backend uses an auto-discovery
  registry pattern for routers / middleware / lifespan hooks so adding a
  new endpoint is "drop a file, no wiring." Frontend is Vite + React 18
  + TypeScript 5 + Tailwind 3 + shadcn primitives, with a typed
  `RunEvent` discriminated union shared between the SSE stream and the
  client reducer. Ships with an e2e Playwright suite and a pytest backend
  suite that runs against an in-memory SQLite engine.
- **Multi-stage Docker build + Coolify deploy guide.** One image bundles
  the backend, the built frontend assets, and the `tradingagents` engine
  itself; `entrypoint.sh` runs Alembic migrations on boot and then
  `uvicorn --proxy-headers`. A `DEPLOY.md` walks through the Coolify
  side: required env vars (`JWT_SECRET`, `FERNET_KEY`,
  `ADMIN_PASSWORD_HASH`), volume mounts for `~/.tradingagents`, and the
  health-check contract.
- **`OLLAMA_API_KEY` env var for Ollama Cloud auth.** The OpenAI-
  compatible Ollama client now picks up an API key when present, so the
  same code path works against a self-hosted `ollama serve` (no auth) and
  the managed Ollama Cloud endpoint (bearer token required).
- **Analysis-only crypto asset mode.** A new `tradingagents/asset_types.py`
  module centralises crypto-vs-equity detection (suffix-based:
  `-USD`, `-USDT`, etc.) and the analyst-set filtering rules — crypto
  runs skip fundamentals and route market/news/sentiment through the
  crypto-appropriate data path. Integrates the design from upstream
  PR #567 plus the analyst-execution-plan scaffolding from PR #487.
- **`tradingagents/run_observer.py` — shared streaming module.** Extracts
  `RunObserver` + `stream_run` out of `cli/main.py` so both the CLI and
  the web backend can drive a graph run identically, emitting the same
  event taxonomy. The CLI now consumes this module rather than owning
  its own observer.
- **`tradingagents/providers.py` and shared catalog/env-var modules.**
  `PROVIDERS`, `MODEL_OPTIONS`, and `PROVIDER_API_KEY_ENV` are now
  importable from a single place; the CLI dropdown and the web settings
  page consume the same source of truth, eliminating the previous
  duplicate provider lists.
- **`run_crm.py` programmatic one-off driver.** A small Windows-safe
  entry point (reconfigures stdout/stderr to UTF-8 before the trading-
  agents imports load) for batch / cron-style invocations that don't
  want the interactive CLI.
- **Root `CLAUDE.md` + nested `web/backend/CLAUDE.md` + `web/frontend/CLAUDE.md`.**
  Authoritative guidance for AI coding sessions: registry patterns,
  security invariants, async-loop conventions, and the load-bearing-files
  list per subtree.
- **Comprehensive Web UI developer docs** under `web/docs/` — architecture,
  API reference + SSE event taxonomy, backend-dev guide,
  frontend-dev guide, testing conventions, and operations runbook.

### Changed

- **Shared modules extracted from `cli/`.** Provider and asset-type logic
  moved out of `cli/utils.py` so the web backend can reuse them without
  pulling in CLI-only dependencies. CLI behaviour is unchanged; the
  imports just resolve to the shared modules now.
- **`cli/main.py` slimmed down.** Run streaming + observer logic moved to
  `tradingagents/run_observer.py`; `cli/main.py` is now a thin Typer
  layer that wires the observer to Rich console output. Same UX, fewer
  responsibilities per file.

### Fixed

- **Anthropic `effort=` kwarg skipped on non-supporting models** (backport
  of upstream PR #831). Older Claude models reject the `effort` parameter
  the model catalog now sends to newer ones; the binding flow consults
  the capability table and omits the kwarg where the model doesn't
  declare support.
- **MiniMax `reasoning_split` gated by model capability** (backport of
  upstream PR #826). Only M2.x models that emit the
  `reasoning_content` channel get the split treatment; older MiniMax
  models that pack reasoning into the main content stream are left
  alone.
- **Sentiment analyst label + asset-type propagation through the graph.**
  Integrates upstream PRs #487 + #567 cleanly: sentiment label stays
  "Sentiment Analyst" across the CLI / status panel / saved reports,
  the asset-type flag is threaded through `propagation.py` so analyst
  filtering activates, and the analyst execution plan honours the
  filtered set.
- **Web backend routers auto-discover before `tradingagents` is
  installed.** The Coolify build originally failed when the backend
  package was imported before `pip install -e .` of the engine; the
  Dockerfile ordering is fixed and the auto-discovery loader tolerates
  partial imports during boot.

[Unreleased]: https://github.com/kskylespence/TradingAgents/compare/v0.7.1-hf.10...HEAD
[0.7.1+hf.10]: https://github.com/kskylespence/TradingAgents/compare/v0.7.1-hf.9...v0.7.1-hf.10
[0.7.1+hf.9]: https://github.com/kskylespence/TradingAgents/compare/v0.7.1-hf.8...v0.7.1-hf.9
[0.7.1+hf.8]: https://github.com/kskylespence/TradingAgents/compare/v0.7.1-hf.7...v0.7.1-hf.8
[0.7.1+hf.7]: https://github.com/kskylespence/TradingAgents/compare/v0.7.1-hf.6...v0.7.1-hf.7
[0.7.1+hf.6]: https://github.com/kskylespence/TradingAgents/compare/v0.7.1-hf.5...v0.7.1-hf.6
[0.7.1+hf.5]: https://github.com/kskylespence/TradingAgents/compare/v0.7.1-hf.4...v0.7.1-hf.5
[0.7.1+hf.4]: https://github.com/kskylespence/TradingAgents/compare/v0.7.1-hf.3...v0.7.1-hf.4
[0.7.1+hf.3]: https://github.com/kskylespence/TradingAgents/compare/v0.7.1-hf.2...v0.7.1-hf.3
[0.7.1+hf.2]: https://github.com/kskylespence/TradingAgents/compare/v0.7.1-hf.1...v0.7.1-hf.2
[0.7.1+hf.1]: https://github.com/kskylespence/TradingAgents/compare/v0.6.0-hf.1...v0.7.1-hf.1
[0.6.0+hf.1]: https://github.com/kskylespence/TradingAgents/compare/v0.3.1-hf.5...v0.6.0-hf.1
[0.3.1+hf.5]: https://github.com/kskylespence/TradingAgents/compare/v0.3.1-hf.4...v0.3.1-hf.5
[0.3.1+hf.4]: https://github.com/kskylespence/TradingAgents/compare/v0.3.1...v0.3.1-hf.4
[0.2.5+hf.1]: https://github.com/kskylespence/TradingAgents/compare/v0.2.5...v0.2.5-hf.1
