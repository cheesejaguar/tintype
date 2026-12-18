"""Independent CPU equations for the 48-file adapter check. No accuracy reading."""
import csv
import gzip
import hashlib
import math
import os
from pathlib import Path
import statistics
import sys

import torch
import torch.nn.functional as F
from PIL import Image
from torchvision.transforms import v2

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score as m

FILES = {
    m.BACK/'model.safetensors':'dcb2e45127cccbf1601e5f42fef165eea275c8e5213197e8dcf3f48822718179',
    m.HEAD/'model.safetensors':'0fc5cf6d30cb324ef651bdea4461ddd567569a16a89fca038b8ec839d8f21494',
    m.BACK/'config.json':'135ecd23e34a70b6fbed8b083fdecb319b7e3a54e3d849258bbe4ddcf1783bb5',
    m.HEAD/'config.json':'d96ffbe471b1934b331735c07182d4aa1b8f93b3d1f3d2a55d5b0e076c44cbba',
}


def sha(path):
    assert path.resolve(strict=True)==path
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def paths():
    assert all(sha(p)==v for p,v in FILES.items())
    path = HERE.parents[1]/'open.tsv.gz'
    assert sha(path)=='8067550f8c19c7f9c2f584afb5d5b506c5cf7da5ab3848ac786b89d351959011'
    with gzip.open(path,'rt') as f:
        rows=sorted(csv.DictReader(f,delimiter='\t',quoting=csv.QUOTE_NONE),
                    key=lambda r:(r['sha256'],r['path']))
    root=Path(os.environ['LB_MAC'])
    table=root/'check48.txt'
    assert sha(table)=='2c3710f91aca8f085de8aff6c945b8788f7acebe9c7996a9601b479ce28d17aa'
    names=table.read_text().splitlines()
    files=[root/'check48'/n for n in names]
    keys={sha(p) for p in files}
    assert len(files)==len(keys)==48 and keys=={n[:64] for n in names}
    assert not any(r['sha256'] in keys for r in rows[:2100])
    labels=[int(r['label']) for r in rows[2100:] if r['sha256'] in keys]
    assert len(labels)==48 and sum(labels)==24
    return files


def source_image(path):
    with Image.open(path) as im:
        pix=v2.functional.to_image(im.convert('RGB'))
    pix=v2.functional.resize(pix,[256,256],antialias=True).float()*(1/255.)
    pix=(pix-torch.tensor([.430,.411,.296])[:,None,None])/torch.tensor([.213,.156,.143])[:,None,None]
    torch.testing.assert_close(pix,m.prepare(path),rtol=1e-6,atol=1e-6)
    return pix


def rotate(x, cos, sin):
    a,b = x[:,:,5:].chunk(2,dim=-1)
    return torch.cat((x[:,:,:5], x[:,:,5:]*cos+torch.cat((-b,a),dim=-1)*sin),dim=2)


def cpu(batch, weights, head):
    # 16x16 patches, four registers and a class token. No training-time coordinate scales.
    def linear(x,key):
        return F.linear(x,weights[key+'.weight'],weights.get(key+'.bias'))
    def norm(x,key):
        return F.layer_norm(x,(1024,),weights[key+'.weight'],weights[key+'.bias'],eps=1e-5)
    z = F.conv2d(batch, weights['embeddings.patch_embeddings.weight'],
                  weights['embeddings.patch_embeddings.bias'], stride=16)
    prefix = torch.cat([weights['embeddings.cls_token'],weights['embeddings.register_tokens']],dim=1)
    B=len(batch)
    x=torch.cat([prefix.expand(B,-1,-1),z.flatten(2).transpose(1,2)],dim=1)
    axis=(torch.arange(16,dtype=torch.float32)+.5)/8-1
    xy=torch.cartesian_prod(axis,axis)
    periods=100.0**(torch.arange(16,dtype=torch.float32)/16)
    angles=(2*math.pi*xy[:,:,None]/periods).flatten(1).repeat(1,2)
    cos,sin=angles.cos(),angles.sin()
    for i in range(24):
        tag=f'layer.{i}.'
        y=norm(x,tag+'norm1')
        q,k,v=[linear(y,tag+'attention.'+letter+'_proj').view(B,261,16,64).transpose(1,2)
               for letter in ('q','k','v')]
        q,k=rotate(q,cos,sin),rotate(k,cos,sin)
        attn=((q @ k.transpose(-1,-2))/8).softmax(dim=-1)
        value=(attn @ v).transpose(1,2).reshape(B,261,1024)
        x=x+linear(value,tag+'attention.o_proj')*weights[tag+'layer_scale1.lambda1']
        y=F.gelu(linear(norm(x,tag+'norm2'),tag+'mlp.up_proj'))
        x=x+linear(y,tag+'mlp.down_proj')*weights[tag+'layer_scale2.lambda1']
    y=norm(x[:,0],'norm')
    for layer in ('0','3','6'):
        y=F.linear(y,head[layer+'.weight'],head[layer+'.bias'])
        if layer!='6':
            y=F.relu(y)
    return y.flatten()


@torch.inference_mode()
def check():
    files=paths()
    print('Inputs and both models verified',flush=True)
    torch.set_num_threads(4)
    weights,head=m.states()
    ref=[]
    for i in range(0,len(files),4):
        batch=torch.stack([source_image(p) for p in files[i:i+4]])
        ref.extend(cpu(batch,weights,head).tolist())
    del weights,head
    print('CPU reference complete',flush=True)
    out=list(m.scores(files))
    assert len(out)==len(ref)==48
    distances=[abs(x-y) for x,(y,prob) in zip(ref,out)]
    assert all(math.isfinite(d) for d in distances)
    changed=sum((x>0)!=(prob>.5) for x,(_,prob) in zip(ref,out))
    print('48 pairs, changed',changed,'median |logit difference|',statistics.median(distances),
          'largest',max(distances),flush=True)
    assert changed==0 and max(distances)<.1


if __name__=='__main__':
    assert __debug__
    if sys.argv[1:]==['files']:
        assert len(paths())==48
        print('Verified adapter inventory and weights')
    else:
        assert len(sys.argv)==1
        check()
