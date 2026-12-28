# Repository instructions

## Project

Python 3.12, pytest and Playwright system tests for Zleap. Use the project `.venv` and `run_tests.py`; keep test modules separated by app. See README.md and docs/version-control.md.

## Test execution and evidence

- Test environment: https://os-dev.zleap.com/ (default pre_release). The old os-beta target is opt-in and retains its own accounts.
- Before running post_release tests, the human must select the production target for that run.
- Read credentials only from ignored local configuration. Never print or commit passwords, tokens, cookies, SSH details or browser authentication state.
- Clean up registered data for successful tests. Preserve failed reproduction data; audit records and meeting history may remain.
- Keep product failures as failures; record blocked and unexecuted cases honestly. Do not weaken acceptance assertions to make a run pass.
- UI changes should use normal Playwright interactions and stable locators. Do not mask real UI failures with forced clicks or DOM changes.

## Git workflow

The owner has requested local Git commits and GitHub pushes for subsequent completed test-code changes. After appropriate verification, review the exact diff, stage only intended files, commit with a descriptive message and push to origin. Report the commit and verification scope. A newer user request to defer commit/push overrides this workflow.

Preserve unrelated working-tree changes. Never force-push. Do not add runs, credentials, business data, task receipts or screenshots to version history. Do not trigger live production tests as a side effect of a push.
