"""Local full precision SimLBR AIGC on the verified Meta ViT-L/16 tensors."""
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
import json

import torch
from PIL import Image, UnidentifiedImageError
from safetensors.torch import load_file
from torch import nn
from torchvision.transforms import v2
from transformers.models.dinov3_vit.modeling_dinov3_vit import (
    DINOv3ViTConfig, DINOv3ViTModel, DINOv3ViTRotaryEmbedding)

BATCH = 32
ROOT = Path(__file__).resolve().parent
PREP = v2.Compose([v2.ToImage(), v2.Resize((256,256), antialias=True),
                   v2.ToDtype(torch.float32, scale=True),
                   v2.Normalize((.430,.411,.296), (.213,.156,.143))])


def setup():
    torch.set_num_threads(1)
    assert torch.cuda.is_available() and "5090" in torch.cuda.get_device_name(0)
    torch.set_float32_matmul_precision('highest')
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(True)
    assert torch.are_deterministic_algorithms_enabled()
    assert not torch.backends.cuda.matmul.allow_tf32 and not torch.backends.cudnn.allow_tf32


def load(device):
    assert device in ('cuda','cpu')
    spec = DINOv3ViTConfig.from_json_file(str(ROOT/'dinov3.json'))
    assert (spec.hidden_size, spec.num_hidden_layers, spec.num_attention_heads,
            spec.num_register_tokens, spec.patch_size, spec.layer_norm_eps,
            spec.key_bias) == (1024,24,16,4,16,1e-5,False)
    assert json.loads((ROOT/'aigc.json').read_bytes()) == dict(
        activation='relu', backbone='dinov3', hidden_layers=2, dropout=.3, lbr=True, lbrdist=[.5,.8])
    spec._attn_implementation = 'sdpa'
    base = load_file(str(ROOT/'dinov3.safetensors'), device='cpu')
    head = load_file(str(ROOT/'aigc.safetensors'), device='cpu')
    assert len(base) == 415 and len(head) == 6
    assert all(t.dtype == torch.float32 for t in [*base.values(), *head.values()])
    with torch.device('meta'):
        body = DINOv3ViTModel(spec)
        classifier = nn.Sequential(nn.Linear(1024,512), nn.ReLU(), nn.Dropout(.3),
                                   nn.Linear(512,256), nn.ReLU(), nn.Dropout(.3), nn.Linear(256,1))
    state = {('model.'+k if k.startswith('layer.') else k):v for k,v in base.items()}
    assert len(state) == len(base)
    body.load_state_dict(state, strict=True, assign=True)
    classifier.load_state_dict(head, strict=True, assign=True)
    body.rotary_emb = DINOv3ViTRotaryEmbedding(spec)
    for model in (body,classifier):
        model.requires_grad_(False).eval().to(device)
    return body,classifier


def prepare(root,name):
    try:
        with Image.open(root/name) as image:
            rgb = image.convert('RGB')
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
        return None
    return PREP(rgb)


@torch.inference_mode()
def predict(net, batch, device):
    body, head = net
    x = torch.stack(batch, dim=0).to(device)
    z = body(pixel_values=x).last_hidden_state[:,0]
    logits = head(z).flatten()
    result = torch.stack((logits,torch.sigmoid(logits)),dim=1).cpu()
    assert result.dtype == torch.float32 and result.shape == (len(batch),2)
    assert torch.isfinite(result).all()
    return result.tolist()


class Detector:
    def __init__(self):
        self.net = load('cuda')
        self.cpu = None

    def predict(self, batch):
        try:
            return [(v,'cuda') for v in predict(self.net,batch,'cuda')]
        except torch.cuda.OutOfMemoryError:
            pass
        # Only OOM is recoverable. Preserve the whole failed batch and record the device.
        torch.cuda.empty_cache()
        if self.cpu is None:
            self.cpu = load('cpu')
        rows = []
        for image in batch:
            try:
                rows.append((predict(self.cpu,[image],'cpu')[0],'cpu'))
            except (torch.OutOfMemoryError,MemoryError):
                rows.append((None,'cpu'))
        return rows

    def score(self, pool, root, names):
        assert 0 < len(names) <= BATCH
        prepared = list(pool.map(partial(prepare,root),names))
        valid = [x for x in prepared if x is not None]
        answers = iter(self.predict(valid)) if valid else iter(())
        result = []
        for n,img in zip(names,prepared,strict=True):
            if img is None:
                result.append(dict(name=n,error='decode'))
                continue
            pair,backend = next(answers)
            if pair is None:
                result.append(dict(name=n,error='out of memory'))
            else:
                logit,score = pair
                result.append(dict(name=n, logit=logit, score=score, backend=backend))
        assert next(answers,None) is None
        return result


def batches(root, names, detector, pool):
    for i in range(0,len(names),BATCH):
        yield from detector.score(pool,root,names[i:i+BATCH])


def check(root, names, labels):
    assert len(names) == len(labels) == 100 and sum(labels) == 50
    detector = Detector()
    with ThreadPoolExecutor(4) as threads:
        first,second = [list(batches(root,names,detector,threads)) for _ in range(2)]
    assert all(x['backend']=='cuda' for x in first+second)
    assert [x['name'] for x in first] == [x['name'] for x in second] == names
    delta = max(abs(x['logit']-y['logit']) for x,y in zip(first,second,strict=True))
    changed = sum((x['score']>.5)!=(y['score']>.5) for x,y in zip(first,second,strict=True))
    for records in (first,second):
        means = [sum(r['score'] for r,y in zip(records,labels,strict=True) if y==k)/50 for k in (0,1)]
        assert means[1] > means[0]
    assert delta < .0001 and not changed
    return dict(files=100, repeats=2, changed=changed, largest_delta=delta, direction=True)
