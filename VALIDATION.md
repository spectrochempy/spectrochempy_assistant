# Initial validation

This is an experimental prototype. Results below describe local checks before
the first GitHub commit; they do not imply Windows/macOS or model qualification.

| Check | Actual result |
| --- | --- |
| Full unit and Tk suite | 209 passed on Linux, CPython 3.14.7, for the initial PR sources |
| Branding and launcher checks | 49 targeted cases passed; two asynchronous Tk checks now poll the expected state with a bounded timeout |
| Scientific profile | Private Python 3.13.18, SpectroChemPy 1.4.0, JupyterLab 4.6.7 |
| Native Linux install/uninstall | Downloaded private environment; Welcome notebook executed in a fresh kernel; study, guide adaptation and external data preserved |
| Final renamed native GUI | Opened and closed successfully; proportional Noto Sans font |
| Python packaging | Wheel/sdist built; 24 guides, backend and compiled frontend present; wheel entry points and bridge generation exercised outside the checkout |
| Frontend | Rebuilt successfully from the npm lockfile with Node 24 and JupyterLab 4.6.7 |
| Documentation | Sphinx HTML built with warnings as errors; local links, assets and Chromium navigation checked |
| Authenticated models | Not tested |
| Guide scientific workflows | Source-checked only; no execution qualification campaign |
| Windows and macOS | Check GitHub Actions for the exact revision; full scientific installation and real-user qualification remain pending |

Ordinary CI tests use fixtures without scientific processing. The manually
triggered full-profile CI job downloads the pinned scientific environment and
executes its Welcome notebook. It does not evaluate all guides or sign into AI
accounts. Direct dependencies are pinned; transitive dependencies are not fully
locked. Signing/notarization and production RTD deployment remain pending.
