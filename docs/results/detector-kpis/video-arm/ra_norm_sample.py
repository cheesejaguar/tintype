"""Sample for PROTOCOL-RA-NORM.md.  python ra_norm_sample.py <ra_bench_main.csv> <out list>   (one media_path per line)"""
import csv, sys
import numpy as np
rows = [r for r in csv.DictReader(open(sys.argv[1], encoding='utf-8-sig')) if r['release_mode'] == 'media']
real = {r['norm_clip_id'] for r in rows if r['label'] == 'real'}
rng = np.random.default_rng(20261124); out = sorted(r['media_path'] for r in rows if r['label'] == 'real')
for s in ['Wan2.2', 'Wan2.2-Lightning', 'LTX', 'OmniWeaving', 'HappyHorse', 'Runway', 'Kling', 'Seedance2.0', 'Hailuo']:
    c = sorted(r['media_path'] for r in rows if r['source_name'] == s and r['paired_real_id'] in real)
    out += [c[i] for i in sorted(rng.choice(len(c), 300, replace=False))]
open(sys.argv[2], 'w').write('\n'.join(out) + '\n'); print(len(out))
