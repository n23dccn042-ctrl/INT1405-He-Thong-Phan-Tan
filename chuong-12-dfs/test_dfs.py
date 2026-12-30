import tempfile
import multiprocessing
import socket
import json
import subprocess
import sys
import unittest
from pathlib import Path

from dfs import DFSError, MetadataStore, RPCClient, serve


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = MetadataStore(Path(self.tmp.name), chunk_size=4)
        self.handle = self.store.lookup('/docs/file.txt')['handle']

    def test_handles_and_paths(self):
        self.assertEqual(self.store.lookup('/docs/file.txt')['handle'], self.handle)
        for path in ('../bad', '/docs/../bad', 'relative', '/docs//file.txt'):
            with self.assertRaises(DFSError):
                self.store.lookup(path)
        with self.assertRaises(DFSError):
            self.store.getattr('unknown')

    def test_slicing_and_replica_bytes(self):
        before = self.store.getattr(self.handle)['mtime']
        self.store.write(self.handle, b'abcdefghij', before)
        attrs = self.store.getattr(self.handle)
        self.assertGreater(attrs['mtime'], before)
        self.assertEqual(self.store.read(self.handle)['data'], b'abcdefghij')
        blocks = self.store.status()['chunks']
        self.assertEqual([b['size'] for b in blocks], [4, 4, 2])
        for block, content in zip(blocks, (b'abcd', b'efgh', b'ij')):
            self.assertEqual(len(block['replicas']), 2)
            self.assertEqual(len(set(block['replicas'])), 2)
            for node in block['replicas']:
                self.assertEqual((Path(self.tmp.name) / node / block['id']).read_bytes(), content)

    def test_failure_repair_uses_healthy_survivors(self):
        self.store.write(self.handle, b'abcdefghij', self.store.getattr(self.handle)['mtime'])
        result = self.store.fail_node('DataNode_2')
        self.assertTrue(result['fully_replicated'])
        for block in self.store.status()['chunks']:
            self.assertEqual(set(block['replicas']), {'DataNode_1', 'DataNode_3'})
        self.assertEqual(self.store.read(self.handle)['data'], b'abcdefghij')
        self.assertFalse(self.store.fail_node('DataNode_1')['fully_replicated'])
        self.assertEqual(self.store.read(self.handle)['data'], b'abcdefghij')
        self.store.fail_node('DataNode_3')
        with self.assertRaises(DFSError):
            self.store.read(self.handle)

    def test_corrupt_replica_fails_over(self):
        self.store.write(self.handle, b'abcd', self.store.getattr(self.handle)['mtime'])
        block = self.store.status()['chunks'][0]
        p = Path(self.tmp.name) / block['replicas'][0] / block['id']
        p.write_bytes(b'evil')
        self.assertEqual(self.store.read(self.handle)['data'], b'abcd')
        self.assertEqual(len(self.store.status()['chunks'][0]['replicas']), 1)

    def test_conflicting_write_preserves_data(self):
        version = self.store.getattr(self.handle)['mtime']
        self.store.write(self.handle, b'first', version)
        with self.assertRaises(DFSError):
            self.store.write(self.handle, b'stale', version)
        self.assertEqual(self.store.read(self.handle)['data'], b'first')


class SocketCacheTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        ctx = multiprocessing.get_context('spawn')
        reader, writer = ctx.Pipe(duplex=False)
        self.stop = ctx.Event()
        self.server = ctx.Process(target=serve, args=(self.tmp.name, writer, self.stop))
        self.server.start()
        writer.close()
        self.addCleanup(self.cleanup)
        self.assertTrue(reader.poll(10), 'Server readiness timeout')
        self.address = reader.recv()
        reader.close()
        self.now = [0.0]
        self.a = RPCClient(self.address, 'A', ttl=10, clock=lambda: self.now[0])
        self.b = RPCClient(self.address, 'B', ttl=10, clock=lambda: self.now[0])
        self.h = self.a.lookup('/docs/file.txt')

    def cleanup(self):
        self.stop.set()
        self.server.join(5)
        if self.server.is_alive():
            self.server.terminate()
            self.server.join(5)
        self.tmp.cleanup()
        self.assertEqual(self.server.exitcode, 0)

    def test_close_flush_ttl_and_open_validation(self):
        self.a.open(self.h)
        self.b.open(self.h)
        self.b.write(self.h, b'new')
        self.assertEqual(self.a.read(self.h), b'')
        self.assertEqual(self.a.rpc('READ', handle=self.h)['size'], 0)
        self.b.close(self.h)
        self.assertEqual(self.a.read(self.h), b'')  # Allowed stale read within TTL.
        self.now[0] = 10.0  # Exact boundary expires.
        self.assertEqual(self.a.read(self.h), b'new')
        self.b.open(self.h)
        self.b.write(self.h, b'newer')
        self.b.close(self.h)
        self.a.close(self.h)
        self.a.open(self.h)  # No clock advance: OPEN must bypass TTL.
        self.assertEqual(self.a.read(self.h), b'newer')

    def test_dirty_close_conflict_retains_local_edits(self):
        self.a.open(self.h)
        self.b.open(self.h)
        self.a.write(self.h, b'A')
        self.b.write(self.h, b'B')
        self.a.close(self.h)
        with self.assertRaises(DFSError):
            self.b.close(self.h)
        self.assertEqual(self.b.read(self.h), b'B')
        self.assertTrue(self.b.cache[self.h]['dirty'])
        self.a.open(self.h)
        self.assertEqual(self.a.read(self.h), b'A')

    def test_bad_rpc_does_not_kill_service(self):
        for payload in (b'not-json\n', b'[]\n', b'{"op":"NOPE"}\n',
                        b'{"op":"WRITE","handle":"bad","data":"!"}\n'):
            with socket.create_connection(self.address, timeout=5) as s:
                s.sendall(payload)
                with s.makefile('rb') as stream:
                    self.assertFalse(json.loads(stream.readline())['ok'])
        self.assertEqual(self.a.rpc('GETATTR', handle=self.h)['size'], 0)


class DemoTest(unittest.TestCase):
    def test_three_client_demo_finishes_and_proves_recovery(self):
        result = subprocess.run([sys.executable, str(Path(__file__).with_name('run_demo.py')), '--no-trace'],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for proof in ('CLIENT_1', 'CLIENT_2', 'CLIENT_3', '2x restored', 'PASS: three client processes'):
            self.assertIn(proof, result.stdout)


if __name__ == '__main__':
    unittest.main()
