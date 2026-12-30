import socket
import struct
import threading
import unittest

from rpc_stub import MAX_MESSAGE, PROCEDURES, ClientStub, RPCError, RPCServer, marshal, unmarshal_from
from run_dht_demo import run_demo


class RPCTests(unittest.TestCase):
    def setUp(self):
        self.server = RPCServer(("127.0.0.1", 0), PROCEDURES)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.stub = ClientStub(self.server.server_address)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def raw(self, payload):
        with socket.create_connection(self.server.server_address, timeout=2) as sock:
            sock.sendall(payload)
            return unmarshal_from(sock)

    def test_calls(self):
        self.assertEqual(self.stub.add(20, 22), 42)
        self.assertEqual(self.stub.resolve("máy-chủ.ptit"), "10.0.0.7")

    def test_remote_errors(self):
        with self.assertRaisesRegex(RPCError, "ZeroDivisionError"):
            self.stub.divide(1, 0)
        with self.assertRaisesRegex(RPCError, "name not found"):
            self.stub.resolve("missing")

    def test_client_stub_checks_interface(self):
        for args in [("1", 2), (1,), (True, 1)]:
            with self.subTest(args=args), self.assertRaises(RPCError):
                self.stub.add(*args)
        with self.assertRaises(AttributeError):
            self.stub.no_such_procedure

    def test_server_rechecks_requests_and_survives(self):
        for message in [
            {"id": 1, "method": "add", "args": ["x", 1]},
            {"id": 1, "method": "nope", "args": []},
            {"id": 1},
        ]:
            with self.subTest(message=message):
                self.assertIn("error", self.raw(marshal(message)))
        self.assertIn("error", self.raw(struct.pack("!I", MAX_MESSAGE + 1)))
        self.assertIn("error", self.raw(struct.pack("!I", 3) + b"{x}"))
        self.assertEqual(self.stub.add(1, 1), 2)

    def test_fragmented_request(self):
        wire = marshal({"id": 9, "method": "add", "args": [1, 2]})
        with socket.create_connection(self.server.server_address, timeout=2) as sock:
            for i in range(len(wire)):
                sock.sendall(wire[i:i + 1])
            self.assertEqual(unmarshal_from(sock), {"id": 9, "result": 3})


class DHTTests(unittest.TestCase):
    def test_processes_address_change_and_bootstrap_failure(self):
        self.assertIn("All checks passed.", run_demo())


if __name__ == "__main__":
    unittest.main()
