#!/usr/bin/env python3
"""Leaderboard runs: the function check on the GPU (PROTOCOL.md, Adapters). 100 images from the project's training stores.

Runs every GPU adapter on lb/check, one process at a time, into lb/check-gpu/. One failure does not stop the others. It holds
the GPU like any other job: on 2026-12-12 a CPU check beside a TH1 job used 35 GB of memory and made that job fail.
"""
import os, subprocess, sys

LB = 'A:/tintype-train/lb/'
ENV = dict(clip='clip', dmimage='cnn', spai='spai', smaug='smaug', fatformer='clip', rine='clip', univfd='clip', bsf='cnn', resnet50='cnn',
           npr='cnn', dffreq='cnn', freqnet='cnn')
bad = []
for d, e in ENV.items():
    if sys.argv[1:] and d not in sys.argv[1:]:
        continue
    out = LB + f'check-gpu/{d}.jsonl'
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if os.path.exists(out):
        os.remove(out)
    print('===', d, flush=True)
    r = subprocess.run([LB + f'envs/{e}/Scripts/python.exe', '-u', LB + 'scripts/lb_score.py', d, LB + 'check', LB + 'lists/check.txt', out],
                       env={**os.environ, 'PYTHONUTF8': '1', 'TQDM_DISABLE': '1', 'PYTHONFAULTHANDLER': '1', 'LB_TILETEST': '1'}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                       encoding='utf-8', errors='replace')
    print('\n'.join(l for l in r.stdout.splitlines() if 'Loading weights' not in l)[-6000:], flush=True)
    print(d, 'exit', r.returncode, flush=True)
    if r.returncode:
        bad.append(d)
print('failed:', bad or 'none')
