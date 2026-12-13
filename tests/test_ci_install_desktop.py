"""Check the exact command line consumed by the Windows NSIS installer."""

from pathlib import Path


def test_nsis_quotes_executable_but_keeps_destination_raw_and_last(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "scripts"))
    from ci_install_desktop import nsis_command

    assert nsis_command(
        r"C:\Build output\Assistant.exe", r"D:\Temp\scpy desktop installed"
    ) == r'"C:\Build output\Assistant.exe" /S /D=D:\Temp\scpy desktop installed'
