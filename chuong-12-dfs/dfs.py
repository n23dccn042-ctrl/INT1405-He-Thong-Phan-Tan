"""Socket-based teaching DFS: opaque handles, cache validation, 2x chunks."""
import base64
import hashlib
import json
import secrets
import socket
import socketserver
import threading
import time
from pathlib import Path

MAX_MESSAGE = 4 * 1024 * 1024
MAX_FILE = 1024 * 1024


class DFSError(Exception):
    pass


class MetadataStore:
    def __init__(self, root, chunk_size=8):
        if type(chunk_size) is not int or chunk_size <= 0:
            raise ValueError('chunk_size must be positive')
        self.root = Path(root)
        self.chunk_size = chunk_size
        self.nodes = ['DataNode_1', 'DataNode_2', 'DataNode_3']
        self.alive = set(self.nodes)
        self.paths, self.files = {}, {}
        for node in self.nodes:
            (self.root / node).mkdir(parents=True, exist_ok=True)
        self.lookup('/docs/file.txt')

    def lookup(self, path):
        if (not isinstance(path, str) or not path.startswith('/') or path == '/'
                or any(p in ('', '.', '..') for p in path[1:].split('/')) or '\x00' in path):
            raise DFSError('Invalid canonical virtual path')
        # LOOKUP creates an empty virtual file on first use, a documented lab simplification.
        if path not in self.paths:
            handle = secrets.token_hex(16)
            self.paths[path] = handle
            self.files[handle] = {'handle': handle, 'path': path, 'mtime': time.time_ns(),
                                  'size': 0, 'chunks': []}
        return self.getattr(self.paths[path])

    def _file(self, handle):
        if not isinstance(handle, str) or handle not in self.files:
            raise DFSError('Unknown file handle')
        return self.files[handle]

    def getattr(self, handle):
        return {k: v for k, v in self._file(handle).items() if k != 'chunks'}

    def _replica(self, block, node):
        if node not in self.alive:
            return None
        try:
            data = (self.root / node / block['id']).read_bytes()
        except OSError:
            return None
        return data if hashlib.sha256(data).hexdigest() == block['sha256'] else None

    def read(self, handle):
        file = self._file(handle)
        data = []
        for block in file['chunks']:
            content = next((content for node in block['replicas']
                            if (content := self._replica(block, node)) is not None), None)
            if content is None:
                raise DFSError('No healthy replica for Chunk ' + block['id'])
            data.append(content)
        return {**self.getattr(handle), 'data': b''.join(data)}

    def write(self, handle, data, expected_mtime):
        file = self._file(handle)
        if type(expected_mtime) is not int or expected_mtime != file['mtime']:
            raise DFSError('Write conflict: server version changed; dirty cache retained')
        if not isinstance(data, bytes) or len(data) > MAX_FILE:
            raise DFSError('File must be bytes and at most 1 MiB')
        active = [n for n in self.nodes if n in self.alive]
        if len(active) < 2:
            raise DFSError('Cannot commit with fewer than two healthy DataNodes')
        chunks, staged = [], []
        try:
            for offset in range(0, len(data), self.chunk_size):
                content = data[offset:offset + self.chunk_size]
                block = {'id': secrets.token_hex(12), 'size': len(content),
                         'sha256': hashlib.sha256(content).hexdigest(), 'replicas': active[:2]}
                for node in block['replicas']:
                    path = self.root / node / block['id']
                    staged.append(path)
                    path.write_bytes(content)
                chunks.append(block)
        except OSError as error:
            for path in staged:
                path.unlink(missing_ok=True)
            raise DFSError('Chunk commit failed') from error
        old = file['chunks']
        file.update(chunks=chunks, size=len(data), mtime=max(time.time_ns(), file['mtime'] + 1))
        for block in old:
            for node in block['replicas']:
                (self.root / node / block['id']).unlink(missing_ok=True)
        return self.getattr(handle)

    def status(self):
        chunks = []
        for file in self.files.values():
            for block in file['chunks']:
                chunks.append({**block, 'replicas': [n for n in block['replicas']
                                                     if self._replica(block, n) is not None]})
        return {'alive': sorted(self.alive), 'chunks': chunks,
                'fully_replicated': all(len(b['replicas']) == 2 for b in chunks)}

    def fail_node(self, node):
        if node not in self.nodes:
            raise DFSError('Unknown DataNode')
        self.alive.discard(node)
        print(f'[HDFS_MASTER] {node} failed! Checking replicas.', flush=True)
        for file in self.files.values():
            for block in file['chunks']:
                healthy = [n for n in block['replicas'] if self._replica(block, n) is not None]
                if healthy:
                    content = self._replica(block, healthy[0])
                    for candidate in self.nodes:
                        if len(healthy) >= 2:
                            break
                        if candidate in self.alive and candidate not in healthy:
                            try:
                                (self.root / candidate / block['id']).write_bytes(content)
                            except OSError:
                                continue
                            healthy.append(candidate)
                            print(f"[HDFS_MASTER] Re-replicating Chunk {block['id']} to {candidate} (2x restored).", flush=True)
                block['replicas'] = healthy
        return self.status()


class DFSServer(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, store):
        self.store, self.lock = store, threading.RLock()
        super().__init__(address, RPCHandler)


class RPCHandler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(5)
        try:
            line = self.rfile.readline(MAX_MESSAGE + 1)
            if not line or len(line) > MAX_MESSAGE or not line.endswith(b'\n'):
                raise DFSError('Missing, oversized or unterminated RPC')
            req = json.loads(line)
            if not isinstance(req, dict):
                raise DFSError('RPC must be an object')
            op = req.get('op')
            with self.server.lock:
                s = self.server.store
                if op == 'LOOKUP':
                    result = s.lookup(req.get('path'))
                elif op == 'GETATTR':
                    result = s.getattr(req.get('handle'))
                elif op == 'READ':
                    result = s.read(req.get('handle'))
                    result['data'] = base64.b64encode(result['data']).decode()
                elif op == 'WRITE':
                    encoded = req.get('data')
                    if not isinstance(encoded, str):
                        raise DFSError('WRITE requires base64 data')
                    result = s.write(req.get('handle'), base64.b64decode(encoded, validate=True), req.get('mtime'))
                elif op == 'STATUS':
                    result = s.status()
                elif op == 'FAIL_NODE':
                    result = s.fail_node(req.get('node'))
                else:
                    raise DFSError('Unknown RPC operation')
            reply = {'ok': True, 'result': result}
            print(f'[SERVER] {op} -> OK', flush=True)
        except (DFSError, ValueError, TypeError, OSError) as error:
            reply = {'ok': False, 'error': str(error)}
            print(f'[SERVER] RPC -> ERROR: {error}', flush=True)
        try:
            self.wfile.write(json.dumps(reply).encode() + b'\n')
        except OSError:
            pass


def serve(root, ready, stop):
    with DFSServer(('127.0.0.1', 0), MetadataStore(root)) as server:
        server.timeout = 0.1
        ready.send(server.server_address)
        ready.close()
        while not stop.is_set():
            server.handle_request()


class RPCClient:
    def __init__(self, address, name, ttl=1.0, clock=time.monotonic):
        if ttl < 0:
            raise ValueError('ttl must be nonnegative')
        self.address, self.name, self.ttl, self.clock = address, name, ttl, clock
        self.cache = {}

    def rpc(self, op, **params):
        with socket.create_connection(self.address, timeout=5) as sock:
            sock.sendall(json.dumps({'op': op, **params}).encode() + b'\n')
            with sock.makefile('rb') as stream:
                line = stream.readline(MAX_MESSAGE + 1)
            if not line.endswith(b'\n') or len(line) > MAX_MESSAGE:
                raise DFSError('Invalid server reply')
            reply = json.loads(line)
        print(f'[{self.name}] {op} -> ' + ('OK' if reply['ok'] else reply['error']), flush=True)
        if not reply['ok']:
            raise DFSError(reply['error'])
        return reply['result']

    def lookup(self, path):
        return self.rpc('LOOKUP', path=path)['handle']

    def _refresh(self, handle):
        attrs = self.rpc('GETATTR', handle=handle)
        cached = self.cache.get(handle)
        if cached is None or cached['mtime'] != attrs['mtime']:
            result = self.rpc('READ', handle=handle)
            self.cache[handle] = {'mtime': result['mtime'], 'data': base64.b64decode(result['data']),
                                  'dirty': False, 'open': True, 'validated': self.clock()}
            print(f'[{self.name}] Cache invalidated/fetched mtime={result["mtime"]}', flush=True)
        else:
            cached['validated'] = self.clock()

    def open(self, handle):
        cached = self.cache.get(handle)
        if cached and cached['open']:
            raise DFSError('File is already open')
        self._refresh(handle)  # OPEN always validates, even inside the TTL.
        self.cache[handle]['open'] = True

    def _opened(self, handle):
        cached = self.cache.get(handle)
        if cached is None or not cached['open']:
            raise DFSError('File must be open')
        return cached

    def read(self, handle):
        cached = self._opened(handle)
        if not cached['dirty'] and self.clock() - cached['validated'] >= self.ttl:
            print(f'[{self.name}] READ -> TTL expired; re-validating mtime', flush=True)
            self._refresh(handle)
        else:
            print(f'[{self.name}] READ -> local cache', flush=True)
        return self.cache[handle]['data']

    def write(self, handle, data):
        cached = self._opened(handle)
        if not isinstance(data, bytes) or len(data) > MAX_FILE:
            raise DFSError('Expected bytes, at most 1 MiB')
        cached.update(data=data, dirty=True)
        print(f'[{self.name}] WRITE -> buffered locally until CLOSE', flush=True)

    def close(self, handle):
        cached = self._opened(handle)
        if cached['dirty']:
            result = self.rpc('WRITE', handle=handle, data=base64.b64encode(cached['data']).decode(),
                              mtime=cached['mtime'])
            cached.update(mtime=result['mtime'], dirty=False, validated=self.clock())
        cached['open'] = False
