import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest
from auth_fixture import PRIVATE
from jwt.algorithms import ECAlgorithm


@pytest.fixture(scope="module")
def issuer():
    public = json.loads(ECAlgorithm.to_jwk(PRIVATE.public_key()))
    public.update(kid="fixture", alg="ES256", use="sig")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            assert self.path == "/auth/v1/.well-known/jwks.json"
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"keys": [public]}).encode())

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()
