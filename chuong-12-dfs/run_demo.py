"""One metadata process and three independent cache clients over TCP."""
import argparse
import base64
import contextlib
import multiprocessing
import os
import tempfile
import time
from pathlib import Path

from dfs import RPCClient, serve


def server_worker(root, ready, stop, log):
    with open(log, 'w', buffering=1) as stream, contextlib.redirect_stdout(stream):
        serve(root, ready, stop)


def client_worker(address, name, pipe, log):
    with open(log, 'w', buffering=1) as stream, contextlib.redirect_stdout(stream):
        elapsed = [0.0]
        client = RPCClient(address, name, ttl=30, clock=lambda: time.monotonic() + elapsed[0])
        pipe.send(os.getpid())
        try:
            while True:
                method, args = pipe.recv()
                if method == 'stop':
                    pipe.send((True, None))
                    return
                try:
                    if method == 'advance':
                        elapsed[0] += args[0]
                        value = None
                    else:
                        value = getattr(client, method)(*args)
                    pipe.send((True, value))
                except Exception as error:
                    pipe.send((False, str(error)))
        finally:
            pipe.close()


def run_demo():
    ctx = multiprocessing.get_context('spawn')
    lines = ['Day 12: actual TCP server and 3 client processes; 3 simulated DataNode directories.',
             'TTL=30s. Expiry is triggered by advancing an injected client clock by 31s; server mtime is real.',
             'Logs below are grouped by process; coordination checks are in execution order.']
    with tempfile.TemporaryDirectory(prefix='day12-dfs-') as root:
        root = Path(root)
        stop = ctx.Event()
        reader, writer = ctx.Pipe(duplex=False)
        logs = [root / 'server.log']
        server = ctx.Process(target=server_worker, args=(root / 'storage', writer, stop, logs[0]))
        server.start()
        writer.close()
        workers, pipes = [], []
        try:
            if not reader.poll(10):
                raise TimeoutError('Server did not start')
            address = reader.recv()
            for index in range(1, 4):
                parent, child = ctx.Pipe()
                log = root / f'client{index}.log'
                logs.append(log)
                process = ctx.Process(target=client_worker, args=(address, f'CLIENT_{index}', child, log))
                process.start()
                child.close()
                workers.append(process)
                pipes.append(parent)
                if not parent.poll(10):
                    raise TimeoutError('Client did not start')
                lines.append(f'[LAUNCHER] CLIENT_{index} pid={parent.recv()}')

            def command(index, method, *args):
                pipe = pipes[index - 1]
                pipe.send((method, args))
                if not pipe.poll(10):
                    raise TimeoutError(f'CLIENT_{index} command timed out')
                ok, value = pipe.recv()
                if not ok:
                    raise RuntimeError(value)
                return value

            handles = [command(i, 'lookup', '/docs/file.txt') for i in range(1, 4)]
            assert len(set(handles)) == 1
            h = handles[0]
            admin = RPCClient(address, 'ADMIN')
            lines.append(f'[CHECK] All three LOOKUPs return opaque handle {h}')
            for i in range(1, 4):
                command(i, 'open', h)
            content = b'Hello distributed file systems! Multiple replicated chunks.'
            command(2, 'write', h, content)
            assert command(1, 'read', h) == b''
            assert admin.rpc('READ', handle=h)['size'] == 0
            lines.append('[CHECK] CLIENT_2 WRITE buffered; CLIENT_1 still sees empty server version.')
            command(2, 'close', h)
            assert command(1, 'read', h) == b''
            lines.append('[CHECK] After writer CLOSE, CLIENT_1 may read stale cache within TTL.')
            command(1, 'advance', 31)
            assert command(1, 'read', h) == content
            lines.append('[CHECK] TTL expiry detects new mtime and fetches committed contents.')
            command(3, 'close', h)
            command(3, 'open', h)
            assert command(3, 'read', h) == content
            lines.append('[CHECK] CLIENT_3 reopen sees new data without waiting for TTL.')
            # Admin RPC uses the same client transport from the launcher.
            initial = admin.rpc('STATUS')
            assert len(initial['chunks']) > 1 and initial['fully_replicated']
            recovered = admin.rpc('FAIL_NODE', node='DataNode_2')
            assert recovered['fully_replicated']
            assert all(set(b['replicas']) == {'DataNode_1', 'DataNode_3'} for b in recovered['chunks'])
            command(1, 'close', h)
            # A new client cache guarantees a remote read following the node failure.
            remote = admin.rpc('READ', handle=h)
            assert base64.b64decode(remote['data']) == content
            lines.append(f"[CHECK] DataNode_2 failed; {len(recovered['chunks'])} chunks recovered to 2x; remote bytes match.")
            for i in range(1, 4):
                command(i, 'stop')
        finally:
            reader.close()
            for pipe in pipes:
                pipe.close()
            for process in workers:
                process.join(5)
                if process.is_alive():
                    process.terminate()
                    process.join(5)
            stop.set()
            server.join(5)
            if server.is_alive():
                server.terminate()
                server.join(5)
        assert server.exitcode == 0 and all(p.exitcode == 0 for p in workers)
        lines.append('PASS: three client processes, close-to-open/TTL caching, multi-chunk 2x repair; all processes exited cleanly.')
        for log in logs:
            lines.extend([f'--- {log.stem} RPC trace ---', log.read_text()])
    return '\n'.join(lines) + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-trace', action='store_true')
    args = parser.parse_args()
    trace = run_demo()
    print(trace, end='')
    if not args.no_trace:
        Path(__file__).with_name('execution_trace.log').write_text(trace, encoding='utf-8')
