#!/usr/bin/env python3
"""Gates 2 and 3 of PROTOCOL.md: `batch --json` rows of B (origin/main) and J (the rule).

Usage:
  gate_rows.py staged OPEN_TSV_GZ SOURCE STAGE QUALITY_TSV OUT.txt B=BINARY J=BINARY
  gate_rows.py folder FOLDER QUALITY_TSV OUT.txt B=BINARY J=BINARY [--prefix-from PREFIX --prefix-to TO]

QUALITY_TSV is gate 1's Python output (`path<TAB>quality or -`). A row's
quality is looked up by the file's path, with STAGE (or FOLDER's
--prefix-to) mapped back to SOURCE (or --prefix-from).

`staged` copies OPEN_TSV_GZ's files in manifest order from SOURCE in chunks
of CHUNK (default 1000) to STAGE/<path>, checking each SHA-256 against the
manifest. Both binaries score each chunk with the models of this branch
(MODELS below). Per row:
  - error rows: byte-identical, and no `jpeg_quality`;
  - every scored J row has `jpeg_quality` equal to the Python value;
  - bin N (null or > 95): J's line without its `"jpeg_quality":...` key is
    byte-identical to B's;
  - bin J (<= 95): every field but score, verdict and jpeg_quality equal B's,
    |J score - sigmoid(logit(B score) + DELTA)| <= 1e-6 (amendment 2; the
    registered |logit(J score) - logit(B score) - DELTA| <= 1e-5 is counted
    and reported), and J's verdict is ai-generated exactly when B's score >
    0.388389.
Every verdict that differs between B and J is listed with both scores.
Labels from the manifest give recall, precision and real flagged for both.
Only the files this script copied are removed, then the empty directories.
"""
import gzip
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time

MODELS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'models')
CUTOFF = 0.388389
DELTA = math.log((1 - CUTOFF) / CUTOFF)
KEY = re.compile(r'"jpeg_quality":(null|\d+),')

args = sys.argv[1:]
mode = args.pop(0)
if mode == 'staged':
    tsv, src, stage, qtsv, outp = args[:5]
    rest = args[5:]
else:
    stage, qtsv, outp = args[:3]
    rest = args[3:]
    src = None
bins = dict(a.split('=', 1) for a in rest if '=' in a and not a.startswith('--'))
pfrom = rest[rest.index('--prefix-from') + 1] if '--prefix-from' in rest else None
pto = rest[rest.index('--prefix-to') + 1] if '--prefix-to' in rest else None
stage = os.path.abspath(stage)
ram = '/'.join(stage.split('/')[:3])
assert ram.startswith('/Volumes/')
quality = {}
for l in open(qtsv):
    p, q = l.rstrip('\n').split('\t')
    quality[p] = None if q == '-' else int(q)
log = open(outp, 'a')


def say(*a):
    s = ' '.join(map(str, a))
    print(s, flush=True)
    log.write(s + '\n')
    log.flush()


def logit(p):
    return math.log(p / (1 - p))


def run(name, folder):
    cache = os.path.join(ram, 'caches', f'jrule-{name}')
    os.makedirs(cache, exist_ok=True)
    p = subprocess.run([bins[name], 'batch', '--json', folder], env={**os.environ, 'TINTYPE_MODEL_DIR': os.path.abspath(MODELS), 'TINTYPE_GPU_CACHE': cache}, capture_output=True)
    if p.returncode not in (0, 2):
        say('  NOTE', name, 'exit', p.returncode, p.stderr[-300:])
    lines = [l for l in p.stdout.decode().splitlines() if l.startswith('{')]
    return {json.loads(l)['path']: l for l in lines}


tally = {'rows': 0, 'errors': 0, 'binN': 0, 'binJ': 0, 'bad': 0, 'flips': [], 'labels': [], 'logit_off': [], 'logit_ok_max': 0.0}


def check(folder, label_of, original):
    b, j = run('B', folder), run('J', folder)
    bad = 0
    for path in sorted(set(b) | set(j)):
        lb, lj = b.get(path), j.get(path)
        if lb is None or lj is None:
            say('  MISSING', path, lb is None, lj is None)
            bad += 1
            continue
        rb, rj = json.loads(lb), json.loads(lj)
        tally['rows'] += 1
        if rb.get('kind') == 'video' or rj.get('kind') == 'video':
            # Clips are unchanged: byte-identical rows, with no quality.
            tally['clips'] = tally.get('clips', 0) + 1
            if lb != lj or 'jpeg_quality' in rj:
                say('  CLIP', path, lb, lj)
                bad += 1
            continue
        if 'error' in rb or 'error' in rj:
            tally['errors'] += 1
            if lb != lj:
                say('  ERROR-ROW', path, lb, lj)
                bad += 1
            continue
        want = quality.get(original(path), 'missing')
        if 'jpeg_quality' not in rj or rj['jpeg_quality'] != want:
            say('  QUALITY', path, rj.get('jpeg_quality'), want)
            bad += 1
        q = rj.get('jpeg_quality')
        if q is None or q > 95:
            tally['binN'] += 1
            if KEY.sub('', lj, count=1) != lb:
                say('  BIN-N', path, lb, lj)
                bad += 1
        else:
            tally['binJ'] += 1
            same = all(rb.get(k) == rj.get(k) for k in set(rb) | set(rj) if k not in ('score', 'verdict', 'jpeg_quality'))
            shift = logit(rj['score']) - logit(rb['score'])
            # Amendment 2: the shift checked in probability space, which an
            # f32 score resolves at every value; the registered logit-space
            # check is still counted and reported.
            expected = 1 / (1 + math.exp(-(logit(rb['score']) + DELTA)))
            flagged = rj['verdict'] == 'ai-generated'
            if abs(shift - DELTA) > 1e-5:
                tally['logit_off'].append((abs(shift - DELTA), rb['score']))
            else:
                tally['logit_ok_max'] = max(tally['logit_ok_max'], abs(shift - DELTA))
            if not same or abs(rj['score'] - expected) > 1e-6 or flagged != (rb['score'] > CUTOFF):
                say('  BIN-J', path, 'same' if same else 'FIELDS DIFFER', f'shift {shift:.7f}', rb['score'], rj['score'], f'expected {expected:.9f}', rb['verdict'], rj['verdict'])
                bad += 1
        if rb['verdict'] != rj['verdict']:
            tally['flips'].append((original(path), q, rb['score'], rj['score'], rb['verdict'], rj['verdict']))
        tally['labels'].append((label_of(path), rb['verdict'] == 'ai-generated', rj['verdict'] == 'ai-generated'))
    tally['bad'] += bad
    return bad


def summary():
    say(f"done: rows {tally['rows']} | clips {tally.get('clips', 0)} | errors {tally['errors']} | bin N {tally['binN']} | bin J {tally['binJ']} | mismatches {tally['bad']} | verdicts that change {len(tally['flips'])}")
    off = tally['logit_off']
    say(f"  registered logit-space check (|shift - delta| <= 1e-5): {len(off)} of {tally['binJ']} bin-J rows exceed it" + (f", by at most {max(o for o, _ in off):.2e}, all at B scores in [{min(b for _, b in off):.6f}, {max(b for _, b in off):.6f}]" if off else '') + f"; the others within {tally['logit_ok_max']:.2e}")
    for f in tally['flips']:
        say('  FLIP', *f)
    lab = [t for t in tally['labels'] if t[0] is not None]
    for k, name in ((1, 'B'), (2, 'J')):
        tp = sum(1 for t in lab if t[0] == 1 and t[k])
        fp = sum(1 for t in lab if t[0] == 0 and t[k])
        pos = sum(1 for t in lab if t[0] == 1)
        neg = sum(1 for t in lab if t[0] == 0)
        if pos and neg:
            say(f'  {name}: recall {100 * tp / pos:.2f}% ({tp}/{pos}), precision {100 * tp / max(1, tp + fp):.2f}%, real flagged {100 * fp / neg:.2f}% ({fp}/{neg})')


if mode == 'folder':
    original = (lambda p: pfrom + p[len(pto):]) if pfrom else (lambda p: p)
    check(stage, lambda p: None, original)
    summary()
    sys.exit()

rows = [l.rstrip('\n').split('\t') for l in gzip.open(tsv, 'rt')]
head, rows = rows[0], rows[1:]
P, H, L = head.index('path'), head.index('sha256'), head.index('label')
label = {os.path.join(stage, r[P]): int(r[L]) for r in rows}
N = int(os.environ.get('CHUNK', '1000'))
say(time.strftime('%H:%M:%S'), 'files', len(rows), 'chunk', N)
for c in range(0, len(rows), N):
    copied = []
    for r in rows[c:c + N]:
        dst = os.path.join(stage, r[P])
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(os.path.join(src, r[P]), dst + '.part')
        if hashlib.sha256(open(dst + '.part', 'rb').read()).hexdigest() != r[H]:
            say('STOP: hash mismatch', r[P])
            sys.exit(2)
        os.replace(dst + '.part', dst)
        copied.append(dst)
    bad = check(stage, label.get, lambda p: os.path.join(src, p[len(stage) + 1:]))
    for f in copied:
        os.remove(f)
    for d, _, _ in sorted(os.walk(stage), key=lambda w: -len(w[0])):
        if d != stage and not os.listdir(d):
            os.rmdir(d)
    say(time.strftime('%H:%M:%S'), f'chunk {c // N}: rows so far {tally["rows"]}, mismatches {tally["bad"]}, bin J {tally["binJ"]}, load {os.getloadavg()[0]:.2f}')
summary()
