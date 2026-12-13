"""Optional cross-check against a local Darkroom checkout. No real users or cloud calls."""
import os
from pathlib import Path
import time

import pytest

from test_misses import BASE, KEY, PRIVATE, decision, env, flag, photo, send


@pytest.mark.skipif("DARKROOM_CHECKOUT" not in os.environ, reason="set DARKROOM_CHECKOUT to test both repositories")
def test_export_to_darkroom(monkeypatch, env):
    checkout = Path(os.environ["DARKROOM_CHECKOUT"])
    assert (checkout / "darkroom/misses.py").is_file()
    monkeypatch.syspath_prepend(str(checkout))
    from darkroom import misses, misses_store

    env.now[0] = int(time.time())
    correction = flag(platform="ios", label="edited", verdict="inconclusive", score=.45,
                      views=6, second_opinion=True, downsampled=False)
    del correction["generator"]
    assert env.flags.post(BASE, json=correction).status_code == 202
    report = photo()
    assert send(env.pilot, report).status_code == 202
    assert decision(env, report, "approve", checked=True, evidence="verified-generator").status_code == 204

    def local(endpoint, limit):
        response = env.export.get(PRIVATE + "/" + endpoint)
        assert response.status_code == 200 and len(response.data) <= limit
        return response.data, response.headers["X-Misses-Signature"]

    client = object.__new__(misses.Client)
    client.key = KEY
    client._get = local
    counts = misses._summary(client.fetch("stats"))
    assert counts["stats"]["days"][0]["reports"] == 2
    assert counts["stats"]["days"][0]["edited"] == 1
    assert report["id"] not in str(counts)
    data = client.fetch("export")
    row, = data["rows"]
    index = misses_store.HashIndex()
    partitions = misses_store.partition(data, (set(), index))
    assert list(partitions[row["split"]].values()) == [row]
    assert sum(map(len, partitions.values())) == 1
    index.add(int(row["dhash"], 16), True)
    assert not any(misses_store.partition(data, (set(), index)).values())
    assert env.pilot.post(BASE+"/"+report["id"]+"/delete", json={"token":report["token"]}).status_code == 204
    assert client.fetch("export")["rows"] == []
