"""Show a local Jupyter connection on demand without logging its credential."""

from urllib.parse import urlencode


def connection_link(server):
    port = server["port"]
    if not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("Invalid local JupyterLab port")
    url = f"http://127.0.0.1:{port}/lab"
    token = server.get("token")
    return url + "?" + urlencode({"token": token}) if token else url
