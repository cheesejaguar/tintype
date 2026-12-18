"""Batch-check only the registered RAM-disk paths with two isolated Jura services."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'jura-trace'))
import jura_open as app

RAM = Path('/Volumes/LBRAM')
SIZE = {'sample': 2000, 'warm': 100}
PORT = 18672


def verdict(row):
    if 'error' in row:
        assert row['error'] in {'unsupported', 'degraded response', 'no complete AI check'}
        return None
    flag = row['level'] == 'synthetic'
    assert (row['score'] > .5) == flag
    return flag


def validate(entries, messages, status):
    expected = dict(entries)
    assert len(expected) == len(entries) > 0
    results = {}
    for msg in messages:
        p = msg['input']
        assert p in expected and p not in results
        if msg['exit'] == 5:
            assert 'error' in msg and status == 5
            results[p] = None
        else:
            assert msg['exit'] == 0
            results[p] = verdict(app.extract(msg['response'], expected[p]))
    assert status in (0, 5) and set(results) == set(expected)
    if status:
        assert any(v is None for v in results.values())
    return results


def call(entries, port):
    assert 0 < len(entries) <= 250
    with tempfile.TemporaryDirectory(dir=RAM, prefix='jura-') as home:
        env = dict(app.ENV, HOME=home, TMPDIR=home + '/')
        host = f'http://127.0.0.1:{port}'
        root = app.APP / 'MacOS'
        guard = ['/usr/bin/sandbox-exec', '-p', app.RULE]
        cmd = [*guard, root / 'jura-trace-api', 'serve', '--port', str(port), '--ephemeral',
               '--models-dir', app.APP / 'Resources/models', '--wait-ready=90']
        proc = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, errors='replace')
        keys = []
        def drain():
            for line in proc.stdout:
                if 'key' in line.lower() and len(line.split()[-1]) == 67:
                    keys.append(line.split()[-1])
        reader = threading.Thread(target=drain, daemon=True)
        reader.start()
        try:
            for _ in range(180):
                if keys or proc.poll() is not None:
                    break
                time.sleep(.5)
            assert len(keys) == 1 and proc.poll() is None, 'Jura service did not start'
            batch = [*guard, root / 'jura', '--api-url', host, '--format', 'ndjson', 'verify',
                     '--mode', 'deep', '--wait-ready=90', *[p for p, _ in entries]]
            result = subprocess.run(batch, env=env | {'JURA_API_KEY': keys[0]},
                                    stdin=subprocess.DEVNULL, capture_output=True, timeout=1000)
            assert proc.poll() is None
            if result.returncode not in (0, 5):
                raise RuntimeError(f'Jura client exit {result.returncode}')
            return validate(entries, map(json.loads, result.stdout.splitlines()), result.returncode)
        finally:
            if proc.poll() is None:
                proc.send_signal(signal.SIGINT)
                proc.wait(timeout=45)
            reader.join(timeout=5)
            assert not reader.is_alive()
            proc.stdout.close()


def examples():
    samples = app.APP / 'Resources/samples'
    files = [samples / n for n in ('ai-generated-openai.png', 'resaved-uncertain.jpg', 'camera-photo.jpg')]
    pairs = [(str(p), app.sha(p)) for p in files]
    observed = call(pairs, PORT)
    assert [observed[str(p)] for p in files] == [True, False, False]
    print('Jura bundled examples matched')


def batch(entries):
    def worker(i):
        part = entries[i::2]
        answers = {}
        for start in range(0, len(part), 250):
            answers.update(call(part[start:start+250], PORT+i))
        return answers
    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.map(worker, (0, 1))
    assert not set(a).intersection(b)
    answers = a | b
    assert len(answers) == len(entries)
    return [answers[p] for p, _ in entries]


if __name__ == '__main__':
    assert __debug__ and RAM.is_mount()
    which, = sys.argv[1:]
    entries = json.load(sys.stdin)
    root = RAM / which
    assert len(entries) == SIZE[which] and len(dict(entries)) == SIZE[which]
    assert all(Path(p).is_relative_to(root) and '..' not in Path(p).parts for p, _ in entries)
    print(json.dumps(batch(entries), separators=(',', ':')))
