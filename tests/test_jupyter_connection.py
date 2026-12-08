"""Connection details expose only the selected server's local link on request."""

from scpy_installer.jupyter_connection import connection_link


def test_local_link_encodes_token_and_does_not_trust_runtime_url():
    assert connection_link({'port':8890,'token':'demo+token/','url':'https://external.invalid'}) == 'http://127.0.0.1:8890/lab?token=demo%2Btoken%2F'


def test_password_link_has_no_token_or_password():
    assert connection_link({'port':8890,'token':'','password':True}) == 'http://127.0.0.1:8890/lab'
