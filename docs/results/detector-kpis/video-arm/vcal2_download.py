"""Fetch the `vcal2` authentic calibration clips of PROTOCOL-V5.md to <out>/<source>/."""
import os, sys
from concurrent.futures import ThreadPoolExecutor
from huggingface_hub import HfApi, hf_hub_download
out = sys.argv[1]; api = HfApi()
def files(repo): return sorted(f for f in api.list_repo_files(repo, repo_type='dataset'))
def mp4(repo): return [f for f in files(repo) if f.lower().endswith('.mp4')]
plan = {}
plan['lsvq'] = ('teowu/LSVQ-videos', ['yfcc-batch1.tar.gz', 'yfcc-batch2.tar.gz', 'ia-batch1.tar.gz', 'ia-batch2.tar.gz'])
tt = [f for f in mp4('Shofo/shofo-tiktok-general-small') if (int(os.path.basename(f)[:-4]) >> 32) < 1640995200]
plan['tiktok'] = ('Shofo/shofo-tiktok-general-small', tt[:1500])
plan['epic'] = ('lightly-ai/epic-kitchens-100-clips', mp4('lightly-ai/epic-kitchens-100-clips')[:3000])
plan['hmdb51'] = ('divm/hmdb51', mp4('divm/hmdb51')[::5])
plan['charades'] = ('jinyoungkim/Charades', mp4('jinyoungkim/Charades')[:500])
skip = ('Gaming', 'Animation', 'LyricVideo')
plan['ytugc'] = ('shuoxing/yt_ugc_public', [f for f in mp4('shuoxing/yt_ugc_public') if ('_360P' in f or '_480P' in f) and not f.startswith(skip)])
plan['nextqa'] = ('VLM2Vec/nextqa-rawvideo', mp4('VLM2Vec/nextqa-rawvideo')[:500])
plan['konvid'] = ('shuoxing/KoNViD_1k_videos', mp4('shuoxing/KoNViD_1k_videos'))
for name, (repo, fs) in plan.items():
    d = os.path.join(out, name); os.makedirs(d, exist_ok=True)
    with open(os.path.join(out, name + '.list'), 'w') as f: f.write('\n'.join(fs) + '\n')
    def get(p, repo=repo, d=d):
        for attempt in range(5):
            try: hf_hub_download(repo, p, repo_type='dataset', local_dir=d); return None
            except Exception as e: err = f'{p}\t{type(e).__name__}: {str(e)[:120]}'
        return err
    with ThreadPoolExecutor(8) as ex: errs = [e for e in ex.map(get, fs) if e]
    print(name, len(fs), 'planned', len(errs), 'failed', flush=True)
    for e in errs[:5]: print('  ', e, flush=True)
print('VCAL2-DOWNLOAD-DONE', flush=True)
