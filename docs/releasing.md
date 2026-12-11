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

## Assistant application releases and prereleases

Current application releases use the `spectrochempy_assistant-v` tag namespace
and the title `spectrochempy_assistant <version>`. For this preview, the tag is
`spectrochempy_assistant-v0.1.0-beta.1` and the title is
`spectrochempy_assistant 0.1.0-beta.1`. Beta identifies the interface trial stage; guides and agent supervision
remain experimental. Never rename or move an existing published tag or asset.
The internal Desktop build scripts remain separate from the legacy configurator
workflow; do not run `release.yml` to package the current application.

Set `desktop/package.json` to the application version (`0.1.0-beta.1`), and
update `pyproject.toml` and the Sphinx version to its Python form (`0.1.0b1`).
Add release notes below docs/releases/ and update the README and roadmap.
Review and merge the changes through the normal tested PR flow.

For a release or prerelease, run **Validate Desktop installers** at the reviewed
revision with **release-candidate** enabled:

```sh
gh workflow run desktop.yml --ref main -f release-candidate=true
```

Each of the four native jobs builds, installs and launches its own package.
After all jobs pass, download `desktop-release-assets` from the workflow run.
This Actions artifact name is internal; it is not the GitHub release title.
It contains the four installers below, plus `SHA256SUMS` and
`build-manifest.json`:

- `spectrochempy_assistant_<version>_linux_amd64.deb`
- `spectrochempy_assistant_<version>_win_x64.exe`
- `spectrochempy_assistant_<version>_mac_arm64.dmg`
- `spectrochempy_assistant_<version>_mac_x64.dmg`

The workflow verifies source commit, version, architecture, digest and installed
application smoke results for all four targets. Use the tag from the manifest,
which is derived from `desktop/package.json`. The workflow prepares Actions
artifacts only; it does not create or publish a GitHub release.

For an explicitly authorized publication, create a draft targeting that exact
commit, select prerelease status, upload the verified assets, then download
them again and compare bytes/digests before publishing. The draft's title and
tag must use `spectrochempy_assistant`, not `desktop`. Never move an existing
tag or overwrite a different published release. Keep repository visibility
unchanged. An incomplete failed upload must stay a draft; correct it before
publishing. Do not mark the preview as the latest stable release or publish
scientific packages or to PyPI as part of this operation.

Preview publication does not provide signing/notarization or qualify real
security prompts on downloaded applications. Keep tested scope and remaining
limits visible. No scientific notebook execution or authenticated model message
is claimed by the native installer smoke tests.
