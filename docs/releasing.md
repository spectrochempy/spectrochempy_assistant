# Releases and prereleases

## Electron Desktop release candidates

The supported graphical distribution is Electron Desktop. The former
standalone configurator, its native build script and private draft workflow
have been retired. Existing historical release notes describe their original
artifacts; they do not qualify a newly rebuilt Desktop installer.

1. Align the application version in `pyproject.toml`, `desktop/package.json`
   and the documentation, and prepare the release notes.
2. Review and merge the candidate through the normal tested PR workflow.
3. Run **Validate Desktop installers** with `release-candidate` enabled. It
   assembles eight packages. Linux x64 gets a DEB, RPM and AppImage, Linux
   ARM64 gets a DEB, Windows x64 and ARM64 get separate NSIS installers,
   and macOS Apple Silicon and Intel get separate disk images.
   The collector also builds the independent JupyterLab wheel at the Python
   release version and records its checksum with the installers.
4. Inspect the installed-application evidence, checksums and collected release
   manifest. The controller excludes Tcl/Tk and its self-check exercises the
   headless runtime. Verify the actual embedded binaries, not only unit mocks.
5. Perform the user-facing install/first-opening/replacement trials for the
   platforms claimed in the notes. Preserve studies, data and user profiles.
6. Publish only after explicit maintainer authorization. The validation workflow
   collects assets; it does not create a tag or publish a release or PyPI package.

macOS ad hoc signing is distinct from Developer ID and notarization. Windows
publisher signing and reputation are also separate. See [Desktop installers](desktop-installers.md)
for current packaging, first-opening procedures and known limits.

## Python distributions

The wheel contains the headless command-line workspace tools, JupyterLab extension
and workflow guides. It does not contain Electron. The historical commands remain
available and open an installed Desktop when called without arguments. Their
workspace-management options work without a graphical toolkit.
