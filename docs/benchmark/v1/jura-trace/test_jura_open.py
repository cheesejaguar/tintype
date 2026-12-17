"""Exercise resume and worker recycling without an app or any real inputs."""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

with patch.dict(os.environ, JURA_APP="/missing"):
    import jura_open as j


class Resume(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        (base / "verified").write_text(j.DIGEST)
        self.dest = base / "part-0-of-2.jsonl"
        self.names = [str(i) for i in range(1063)]
        self.groups = []
        self.bad = set()

        @contextlib.contextmanager
        def service(port):
            self.assertEqual(port, 18658)
            requests = []
            self.groups.append(requests)

            def ask(p, digest):
                if p.name.endswith((".png", ".jpg")):
                    return {"score": float(p.name.startswith("ai-generated-"))}
                self.assertEqual(digest, p.name)
                requests.append(p.name)
                return {"error": "test"} if p.name in self.bad else {"score": 0.0}

            yield ask

        mock = patch.multiple(j, BASE=base, server=service, quiet=lambda: False,
                              roster=lambda: {n: (Path(n), {"sha256": n}) for n in self.names},
                              sha=lambda p: p.name)
        mock.start()
        self.addCleanup(mock.stop)

    def test_partial(self):
        prefix = "".join(json.dumps({"name": n, "score": 1.0}) + "\n"
                         for n in self.names[::2][:19])
        self.dest.write_text(prefix)
        with contextlib.redirect_stdout(io.StringIO()):
            j.run(0, 2, 1)
            j.run(0, 2, 1)
        self.assertEqual([len(g) for g in self.groups], [250, 250, 13])
        self.assertTrue(self.dest.read_text().startswith(prefix))
        self.assertEqual([json.loads(r)["name"] for r in self.dest.read_text().splitlines()],
                         self.names[::2])
        self.assertEqual(sum(self.groups, []), self.names[::2][19:])

    def test_corrupt_prefix(self):
        self.dest.write_text('{"name": "2"}\n')
        with self.assertRaises(AssertionError):
            j.run(0, 2, 1)
        self.assertFalse(self.groups)

    def test_circuit_breaker_across_service_boundary(self):
        self.bad = set(self.names[::2][248:253])
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "five"):
            j.run(0, 2, 1)
        self.assertEqual([len(g) for g in self.groups], [250, 3])
