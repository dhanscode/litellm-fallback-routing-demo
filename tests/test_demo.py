import json
import threading
import unittest
import urllib.error
import urllib.request

from tests.mock_provider import FALLBACK_MARKER, create_server


class MockProviderContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server()
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def get_json(self, path):
        with urllib.request.urlopen(self.base_url + path, timeout=3) as response:
            return response.status, json.loads(response.read())

    def post_json(self, path, payload):
        request = urllib.request.Request(
            self.base_url + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def test_health_and_deterministic_routes(self):
        status, payload = self.get_json("/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload, {"status": "ok"})

        status, _ = self.post_json(
            "/v1/chat/completions", {"model": "primary", "messages": []}
        )
        self.assertEqual(status, 503)

        status, payload = self.post_json(
            "/v1/chat/completions", {"model": "fallback", "messages": []}
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            payload["choices"][0]["message"]["content"], FALLBACK_MARKER
        )

        status, calls = self.get_json("/debug/calls")
        self.assertEqual(status, 200)
        self.assertEqual(calls["primary"], 1)
        self.assertEqual(calls["fallback"], 1)


if __name__ == "__main__":
    unittest.main()
