# Unreleased

## Fixes

- Scientific workspace installation and subsequent addition of the AI interface
  now require prebuilt dependency wheels. On macOS x64, including under Rosetta,
  the resolver can select compatible releases instead of trying to compile
  dependencies such as `turbohtml` or `argon2-cffi-bindings` on the user's Mac.
  A rebuilt installer is needed to receive this fix. Source development builds
  and subsequent plugin/software updates remain separate.

Dependency availability is checked for the base and AI profiles on all four
release targets, with additional x64 checks for macOS 12 and 27. These checks do
not replace native installation and application testing.
