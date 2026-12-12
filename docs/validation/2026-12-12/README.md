# Fresh validation — December 12, 2026

Checked main at `26eb6b8d2c89cbb7d5672bcfcc101289851a469f`, plus the matching React/React DOM fix in this PR. These are local results, not a production certification or a claim that GitHub CI passed.

## Results

| Check | Result | Output |
| --- | --- | --- |
| Frontend unit tests | 38 passed, 4 files | [unit](fixed-unit.txt) |
| ESLint | Passed | [lint](fixed-lint.txt) |
| Prettier | Passed | [format](fixed-format.txt) |
| Production frontend build | Passed | [build](fixed-build.txt) |
| Frontend dependency audit | 0 reported vulnerabilities | [audit](fixed-audit.txt) |
| Full backend suite | 529 passed, 37 subtests passed | [pytest](backend-tests-corrected.txt), [JUnit](backend-corrected-junit.xml) |
| Backend coverage | 66.63%, above the 60% threshold | [coverage](coverage-corrected.xml) |
| Ruff lint and formatting | Passed | [lint](ruff.txt), [format](ruff-format.txt) |
| Bandit static security analysis | No findings | [Bandit](bandit.txt) |
| Chrome + WebKit browser run | 69 passed, 8 failed, 36 did not run; stopped at 8 failures | [browser output](e2e-after-fix.txt) |
| Separate phone-layout run | 5 passed | [phone output](phone.txt) |
| Local ApacheBench load test | 20 rows, 500 requests each; 0 reported errors | [load results](load.txt) |

## What needed fixing

The first browser run found a runtime error: React was 19.3.1 while React DOM was 19.2.4. Lint and the production build had passed despite this. Both dependencies are now pinned to 19.3.1 so they stay aligned. The original interrupted failing output is retained in [e2e.txt](e2e.txt). Tracking: [#147](https://github.com/calculusRabbit/Smart_Campus_Assistant/issues/147).

The browser rerun is **not fully passing**. Failures include pending-user redirects, keyboard-only login, login-page redirection, persistent login, and WebKit profile/verification scans. The isolated backend recorded login HTTP 429 responses during the run. In addition, the accessibility test attempts to open verification using an already verified account, while another test expects verified users to be redirected away. These need diagnosis and test updates; they are not all established application bugs. Tracking: [#149](https://github.com/calculusRabbit/Smart_Campus_Assistant/issues/149).

The phone tests were run separately because the capped Chrome/WebKit run stopped before reaching that project. Their five passes do not make the combined suite pass. Phone-size Chrome is viewport testing, not a physical-device test. WebKit exercises Safari's engine, not every Safari/device combination.

## Environment and limits

- Used a fresh worktree, an isolated local backend on port 8001, frontend on port 5174, and a new synthetic database, `campus_validation_20261212`. Existing development data was not reset.
- Ran with `APP_ENV=test`, RAG disabled, and insecure cookies only for local HTTP. No production settings changed.
- Backend pytest uses `FRONTEND_ORIGIN=http://localhost:5173` to match its WebSocket fixtures. The first attempt used 5174 and had eight origin-rejection failures; correcting the test-process environment yielded the 529-pass run above.
- The load test exercises public health, readiness, events, courses and professors endpoints at concurrency 1, 10, 50 and 100. It does not benchmark authenticated chat, RAG generation or production capacity. It ran while other local validation work was active, so timings include local resource contention.
- Passing automated axe scans do not establish full WCAG 2.1 AA compliance. Manual screen-reader checks and a final production smoke test remain unverified.
- Backend lint and security tools were installed from requirements-dev.txt, which is unpinned. See [run context](run-context.json) for commands and local versions.
- AI assistance: Codex ran the checks, diagnosed the React version mismatch, aligned the dependencies and drafted this report. No manual screen-reader review or human test execution is claimed.

## Repository cleanup

Four retrospective issues were created for already-merged work and linked from their PRs:

- [#143](https://github.com/calculusRabbit/Smart_Campus_Assistant/issues/143): router, PR #93.
- [#144](https://github.com/calculusRabbit/Smart_Campus_Assistant/issues/144): group-chat frontend, PR #118.
- [#145](https://github.com/calculusRabbit/Smart_Campus_Assistant/issues/145): validation test additions, PR #129. Closure means the additions merged, not that every test passed.
- [#146](https://github.com/calculusRabbit/Smart_Campus_Assistant/issues/146): transparent logo fix, PR #137.

Existing redesign and accessibility issues were reused rather than duplicated. Seven remote branches with tips verified reachable from main were deleted using explicit leases; [branch-cleanup.json](branch-cleanup.json) records the names and tips. One additional candidate was already absent remotely. Twelve merged local feature branches were removed; backups, unmerged work, the current checkout and teammate branches were preserved. No teammate PRs were closed or merged.

The fresh-report task is [#148](https://github.com/calculusRabbit/Smart_Campus_Assistant/issues/148).
