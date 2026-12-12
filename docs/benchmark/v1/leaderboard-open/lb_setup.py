#!/usr/bin/env python3
"""Leaderboard runs: fetch pinned code and weights on the GPU machine, and make one environment per family.

  lb_setup.py fetch RATE      code at the pinned commits and weights, curl --limit-rate RATE, hashes checked or recorded
  lb_setup.py envs            environments under A:/tintype-train/lb/envs; they read PyTorch from envs/nj3 (never changed)
  lb_setup.py hash-open TSV   SHA-256 of every file of lb/open against the list, one line of counts
Prints `name sha256 bytes` per weight; PINS are the published hashes, None means recorded here before any score.
"""
import hashlib, os, subprocess, sys, venv, zipfile

LB = 'A:/tintype-train/lb/'
SHARED = 'A:\\tintype-train\\envs\\nj3\\Lib\\site-packages'
CODE = {  # folder: (repository, commit)
    'spai': ('mever-team/spai', '8ff7b3b6779b4fcb43cf313471d9cb1c62d129a4'),
    'FatFormer': ('Michel-liu/FatFormer', 'febc24c333d38b70fb8a00662ff67a38f681ad42'),
    'rine': ('mever-team/rine', '9b7fd5857cc205d0412be6aeee0d7611b95bd620'),
    'univfd': ('WisconsinAIVision/UniversalFakeDetect', '030495aea3300a8b54c0ec37ec7fe1dd7e63c619'),
    'clipbased': ('grip-unina/ClipBased-SyntheticImageDetection', 'c76ef7f5e158c5aba9e55b8b94ab0079720d281e'),
    'dmimage': ('grip-unina/DMimageDetection', '745ad9e1eee82bdac4aab6e1e7e7dbf20753633a'),
    'openai-clip': ('openai/CLIP', 'd05afc436d78f1c48dc0dbf8e5980a9d471f35f6')}
HF = 'https://huggingface.co/%s/resolve/%s/%s'
GD = 'https://drive.usercontent.google.com/download?id=%s&export=download&confirm=t'
SM, SMR = 'abacusai/Smaug-AI-Image-Detector', 'c7c95951e04a87b884a4ad479401b1128c3903bd'
LFS = 'https://media.githubusercontent.com/media/grip-unina/ClipBased-SyntheticImageDetection/c76ef7f5e158c5aba9e55b8b94ab0079720d281e/weights/%s/weights.pth'
WEIGHTS = {
    'detectra/model.onnx': (HF % ('TensorFold/detectra-v1', '2bbc31161daa46932e05ee6f96e7016ee817bbde', 'model.onnx'),
                            '1414b9aafaa01a644ed706224973f09b53a1388282104409862df9893b1b962b'),
    'raiw/multi-provider-source-v11.npz': (HF % ('wiltodelta/raiw-source-classify', '022f9e0c62ecefc82dd5abd5a8a835c23ae15a77', 'multi-provider-source-v11.npz'),
                                           'ff53f60e648ec7501a53f32c4332ac8c1a4d4d2a55fa30fc9be6a9f4d4a31a8b'),
    'clipbased/clipdet_latent10k_plus.pth': (LFS % 'clipdet_latent10k_plus', '1c9c9f48a47d975bde67e9924983aa4e4ccda96a15e7e983b6305f0c56d9ee18'),
    'clipbased/Corvi2023.pth': (LFS % 'Corvi2023', '0168451e84a2a35d0b141ad4f2e361a74efdd06eb8d11434087f8a0bb6e3abad'),
    'clip/ViT-L-14.pt': ('https://openaipublic.azureedge.net/clip/models/b8cca3fd41ae0c99ba7e8951adf17d267cdb84cd88be6f7c2e0eca1737a03836/ViT-L-14.pt',
                         'b8cca3fd41ae0c99ba7e8951adf17d267cdb84cd88be6f7c2e0eca1737a03836'),
    'clip/commonpool-xl-l14.safetensors': (HF % ('laion/CLIP-ViT-L-14-CommonPool.XL-s13B-b90K', 'd979a50bf428edbb14b32c4dce7da2d49f7f46ed', 'open_clip_pytorch_model.safetensors'),
                                           '947d32621fa7da5c2fced632f85b50314ad581396628876f24d5a2e4ddebec0f'),
    'dmimage/weights.zip': (GD % '1sAoAuOGCWS4dAMBhDkRHgBf4SgBgvkVf', None),
    'spai/spai.pth': (GD % '1vvXmZqs6TVJdj8iF1oJ4L_fcgdQrp_YI', None),
    'fatformer/fatformer.pth': (GD % '1Q_Kgq4ygDf8XEHgAf-SgDN6Ru_IOTLkj', None)}
for f, h in (('model.safetensors', 'c5ae3fac7470126f25d2dca2386d8728f7c828fae53e8ac9eb006937821ea006'),
             ('3_Dense/model.safetensors', 'b09918c3838ef3b9dbd7057b0a8d382eced8fa06363ed62a5f60abe65cc65809'),
             ('tokenizer.json', '4d777ef5bdc1aa36227abdfb77c3e49e7b9c892d16e1b6bda41c393504828be4'), ('config.json', None),
             ('modules.json', None), ('1_Pooling/config.json', None), ('2_Normalize/config.json', None), ('3_Dense/config.json', None),
             ('chat_template.jinja', None), ('config_sentence_transformers.json', None), ('processor_config.json', None),
             ('sentence_bert_config.json', None), ('tokenizer_config.json', None), ('smaug_image_detect.py', None)):
    WEIGHTS['smaug/' + f] = (HF % (SM, SMR, f), h)
ENVS = {  # environment: packages on top of the shared PyTorch, torchvision, transformers and numpy
    'cnn': ['opencv-python-headless', 'scipy', 'scikit-learn', 'pandas', 'PyWavelets', 'pytorch_wavelets', 'einops', 'tensorboardX', 'kornia'],
    'clip': ['timm', 'open_clip_torch', 'scipy', 'scikit-learn', 'pandas', 'PyWavelets', 'pytorch_wavelets', 'opencv-python-headless', 'PyYAML'],
    'smaug': ['sentence-transformers'],
    'spai': ['timm==0.4.12', 'yacs', 'albumentations==1.4.14', 'albucore==0.0.16', 'opencv-python-headless', 'scipy', 'termcolor', 'torchmetrics',
             'lmdb', 'networkx', 'seaborn', 'pandas', 'einops', 'click', 'tensorboard', 'PyYAML', 'tqdm', 'neptune', 'filetype',
             'onnx', 'onnxscript', 'onnxruntime'],
    'detectra': ['onnxruntime-gpu', 'pillow', 'numpy'],
    'raiw': ['raiw-source-classify==0.12.0', 'onnxruntime']}


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def get(url, out, rate):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run(['curl.exe', '-sSfL', '--retry', '4', '-C', '-', '--limit-rate', rate, '-o', out + '.part', url], check=True)
    os.replace(out + '.part', out)


def fetch(rate):
    bad = 0
    for d, (repo, rev) in CODE.items():
        if not os.path.isdir(LB + 'src/' + d):
            z = LB + 'zips/' + d + '.zip'
            get(f'https://codeload.github.com/{repo}/zip/{rev}', z, rate)
            with zipfile.ZipFile(z) as f:
                f.extractall(LB + 'src')
                top = f.namelist()[0].split('/')[0]
            os.rename(LB + 'src/' + top, LB + 'src/' + d)
        print('code', d, rev, flush=True)
    for n, (url, want) in WEIGHTS.items():
        p = LB + 'weights/' + n
        try:
            if not os.path.exists(p):
                get(url, p, rate)
            h = sha(p)
            ok = 'recorded' if want is None else 'match' if h == want else 'MISMATCH'
            head = open(p, 'rb').read(15)
            if want is None and (head.startswith(b'<!DOCTYPE') or head.startswith(b'<html')):
                ok = 'NOT A FILE (web page)'
            bad += ok not in ('recorded', 'match')
            print('weight', n, h, os.path.getsize(p), ok, flush=True)
        except subprocess.CalledProcessError as e:
            bad += 1
            print('weight', n, 'FAILED', e.returncode, flush=True)
    sys.exit(1 if bad else 0)


def envs():
    bad = 0
    for n, pk in ENVS.items():
        d = LB + 'envs/' + n
        if not os.path.exists(d + '/Scripts/python.exe'):
            venv.create(d, with_pip=True)
        py = d + '/Scripts/python.exe'
        pth = d + '/Lib/site-packages/zz_shared_torch.pth'
        if n not in ('detectra', 'raiw'):
            open(pth, 'w').write(SHARED + '\n')
        r = subprocess.run([py, '-m', 'pip', 'install', '--disable-pip-version-check', '--no-input', '--only-binary', ':all:', *pk],
                           capture_output=True, text=True)
        if r.returncode:
            r = subprocess.run([py, '-m', 'pip', 'install', '--disable-pip-version-check', '--no-input', *pk], capture_output=True, text=True)
        print('env', n, 'ok' if r.returncode == 0 else 'FAILED\n' + r.stderr[-1500:], flush=True)
        bad += r.returncode != 0
        print(subprocess.run([py, '-m', 'pip', 'list', '--format=freeze'], capture_output=True, text=True).stdout.replace('\n', ' '), flush=True)
    sys.exit(1 if bad else 0)


def hash_open(tsv):
    want = dict(l.split() for l in open(tsv))
    short = [n for n, size in want.items() if not os.path.exists(LB + 'open/' + n) or os.path.getsize(LB + 'open/' + n) != int(size)]
    if short:
        print(f'{len(short)} of {len(want)} files are not here yet: exit 75 to check again later')
        sys.exit(75)
    bad = [n for n in want if sha(LB + 'open/' + n) != n.split('.')[0]]
    print(f'{len(want)} files checked by SHA-256, {len(bad)} wrong, {len(os.listdir(LB + "open"))} in the folder', bad[:5])
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    c = sys.argv[1]
    fetch(sys.argv[2]) if c == 'fetch' else envs() if c == 'envs' else hash_open(sys.argv[2])
