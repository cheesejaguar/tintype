"""Full-precision M6 inference for the released AIGC head on frozen ViT-L/16."""
from concurrent.futures import ThreadPoolExecutor
from collections import deque
import json
import os
from pathlib import Path
import sys

import torch
from torch import nn
from PIL import Image
from torchvision.transforms import v2
from safetensors.torch import load_file

ROOT = Path(os.environ['SIMLBR_HOME'])
BACK = ROOT / 'dinov3'
HEAD = ROOT / 'simlbr/aigc'
BATCH = 32
THREADS = 8
MEAN = (.430, .411, .296)
STD = (.213, .156, .143)
TRANSFORM = v2.Compose([v2.ToImage(), v2.Resize((256, 256), antialias=True),
                        v2.ToDtype(torch.float32, scale=True), v2.Normalize(MEAN, STD)])


def states():
    assert ROOT.resolve(strict=True) == ROOT
    head = json.loads((HEAD/'config.json').read_bytes())
    assert head == dict(activation='relu', backbone='dinov3', hidden_layers=2,
                        dropout=.3, lbr=True, lbrdist=[.5, .8])
    a,b = (load_file(p/'model.safetensors', device='cpu') for p in (BACK, HEAD))
    assert len(a)==415 and len(b)==6
    assert all(t.dtype == torch.float32 for t in [*a.values(), *b.values()])
    return a,b


def load():
    from transformers.models.dinov3_vit.modeling_dinov3_vit import (
        DINOv3ViTConfig, DINOv3ViTModel, DINOv3ViTRotaryEmbedding)
    assert torch.backends.mps.is_available() and os.environ.get('PYTORCH_ENABLE_MPS_FALLBACK')=='0'
    config = DINOv3ViTConfig.from_json_file(str(BACK/'config.json'))
    assert (config.hidden_size, config.num_hidden_layers, config.num_attention_heads,
            config.num_register_tokens, config.patch_size, config.layer_norm_eps,
            config.key_bias) == (1024,24,16,4,16,1e-5,False)
    config._attn_implementation = 'sdpa'
    a,b = states()
    with torch.device('meta'):
        body = DINOv3ViTModel(config)
        head = nn.Sequential(nn.Linear(1024,512), nn.ReLU(), nn.Dropout(.3),
                             nn.Linear(512,256), nn.ReLU(), nn.Dropout(.3), nn.Linear(256,1))
    # Transformers 5 groups the encoder layers under model. The frequencies are nonpersistent.
    weights = {('model.'+k if k.startswith('layer.') else k):v for k,v in a.items()}
    assert len(weights)==len(a)
    body.load_state_dict(weights, strict=True, assign=True)
    head.load_state_dict(b, strict=True, assign=True)
    body.rotary_emb = DINOv3ViTRotaryEmbedding(config)
    for model in (body, head):
        model.requires_grad_(False).eval().to('mps')
    return body, head


def prepare(p):
    with Image.open(p) as im:
        return TRANSFORM(im.convert('RGB'))


def images(paths):
    with ThreadPoolExecutor(max_workers=THREADS) as pool:
        pending = deque()
        for p in paths:
            pending.append(pool.submit(prepare, p))
            if len(pending) >= 2*BATCH:
                yield pending.popleft().result()
        while pending:
            yield pending.popleft().result()


@torch.inference_mode()
def scores(paths):
    torch.set_num_threads(1)
    body, head = load()
    work = []
    for i,x in enumerate(images(paths), 1):
        work.append(x)
        if len(work) == BATCH or i == len(paths):
            features = body(pixel_values=torch.stack(work).to('mps')).last_hidden_state[:,0]
            logits = head(features).flatten()
            out = torch.stack((logits, logits.sigmoid()), dim=1).cpu()
            assert out.shape == (len(work),2) and torch.isfinite(out).all()
            yield from out.tolist()
            work.clear()
    assert not work


if __name__ == '__main__':
    assert __debug__ and len(sys.argv)==2
    which = sys.argv[1]
    ram = Path('/Volumes/LBRAM')
    names = (ram/(which+'.txt')).read_text().splitlines()
    assert len(names) == {'sample':2000, 'warm':100}[which]
    paths = [ram/which/n for n in names]
    assert all(p.is_relative_to(ram/which) and '..' not in p.parts for p in paths)
    for n, (logit, score) in zip(names,scores(paths), strict=True):
        print(json.dumps(dict(name=n,score=score), allow_nan=False))
