# Releases and prereleases

## Standalone configurator draft workflow

The release workflow is manual and creates a GitHub **draft only**. It requires
an active private repository and the default branch. This legacy Tk draft
workflow is therefore disabled by its guard now that the Assistant is public;
it is not the Desktop publication route. It does not publish to PyPI,
change repository visibility, publish a GitHub release or deploy documentation.

1. Update pyproject.toml and the Sphinx version, then add release notes below
   docs/releases/. For `v0.1.0-alpha.1`, use the PEP 440 package version `0.1.0a1`.
2. Review and merge those changes through the normal tested PR flow.
3. In Actions, run **Prepare private release draft** on main with the matching
   tag, or use `gh workflow run release.yml --ref main -f tag=v0.1.0-alpha.1`.
4. The workflow reuses all CI checks, packages the native builds on their own OS,
   then verifies that all three builders used the same version and source commit.
5. It creates the tag if missing, without moving an existing tag. It creates or
   resumes only a compatible draft, uploads assets and downloads them again to
   verify byte integrity. Inspect the draft before any later manual publication.

A rerun of the same workflow execution retains its original commit. A new run
from a later main commit cannot reuse the same tag: choose a new version instead.
The workflow refuses to modify a published release or a tag pointing elsewhere.
It does not delete extra assets manually added to a draft; it stops for review.
Build and verification failures leave the draft unpublished, possibly incomplete.

Release assets comprise one native file per tested OS/architecture, a universal
Python wheel, source distribution, build-manifest.json and SHA256SUMS. The macOS
.app is zipped before Actions upload so its executable permissions survive.
Signing and notarization are separate future release tasks. Architectures not
present in the build manifest have not been tested or supplied by that release.

PyPI is optional. Native users need only the matching executable. Python users
can install a downloaded wheel with `python -m pip install path/to/package.whl`.
A future PyPI release could simplify `pip install spectrochempy-assistant` and
version discovery; it is not required for GitHub releases or this prototype.

## Desktop releases and prereleases

Desktop packages have a separate `desktop-` tag namespace. The first is
[`desktop-v0.1.0-alpha.1`](releases/desktop-v0.1.0-alpha.1.md), built from the
reviewed PR #16 product tree. Do not reuse the older configurator tag/draft or
run `release.yml` expecting it to package the Desktop application.

The ordinary Assistant CI and the default manual Desktop validation run on
Linux. For a Desktop release or prerelease, run **Validate Desktop installers**
at the reviewed revision with **release-candidate** enabled. For example:

```sh
gh workflow run desktop.yml --ref main -f release-candidate=true
```

Each of the four native jobs builds, installs and launches its own package.
After all jobs pass, download `desktop-release-assets` from the workflow run.
It contains the Linux x64 `.deb`, Windows x64 NSIS `.exe`, macOS Apple Silicon
and Intel `.dmg` files, `SHA256SUMS` and `build-manifest.json`. The workflow
checks the version, source commit, architecture, digest and installed-app
smoke result for every installer. Use the Desktop tag shown in the manifest,
derived from the version in `desktop/package.json`. The workflow only
prepares Actions artifacts.

For an explicitly authorized publication, create a draft targeting that exact
commit, select prerelease status when applicable, upload the
verified assets, then download them again and compare bytes/digests before the
authorized publication. Never move an existing tag or overwrite a different
published release. Keep repository visibility unchanged. An incomplete failed
upload must stay a draft; report and correct it before publishing.

Preview publication does not provide code signing/notarization or qualify real
downloaded-app security. Keep platform instructions, tested scope and remaining limits visible. Do not mark the preview as the latest stable
release or publish scientific packages as part of this operation.
