"""Render literal commands for Windows batch files and PowerShell terminals."""


def batch_script(arguments, *, forward_arguments=False):
    quoted = " ".join('"' + str(part).replace("%", "%%") + '"' for part in arguments)
    if forward_arguments:
        quoted += " %*"
    return "@echo off\r\nsetlocal DisableDelayedExpansion\r\nchcp 65001 >nul\r\n" + quoted + "\r\n"


def powershell_command(arguments):
    return "& " + " ".join("'" + str(part).replace("'", "''") + "'" for part in arguments)
