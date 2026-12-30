import http.client
import threading
import unittest
from http.server import ThreadingHTTPServer

import measure_latency
import server
from measure_latency import GOOD, QuietHandler


class ValidationTests(unittest.TestCase):
    def test_valid_and_invalid_fields(self):
        self.assertEqual(server.validate_registration(GOOD), {})
        for field, value in [
            ("name", " A "), ("email", "a@b"), ("email", "a b@c.d"), ("password", "short1"),
            ("password", "onlyletters"), ("password", "12345678"), ("password", "ăâêôơưđđ1"),
            ("name", 123), ("password", None),
        ]:
            with self.subTest(field=field, value=value):
                self.assertEqual(set(server.validate_registration({**GOOD, field: value})), {field})

    def test_measurement_and_tampering(self):
        self.assertIn("All checks passed.", measure_latency.run(30))

    def test_negative_content_length_does_not_hang(self):
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        connection = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=3)
        try:
            connection.putrequest("POST", "/api/register")
            connection.putheader("Content-Length", "-1")
            connection.endheaders()
            self.assertEqual(connection.getresponse().status, 400)
        finally:
            connection.close()
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main()
