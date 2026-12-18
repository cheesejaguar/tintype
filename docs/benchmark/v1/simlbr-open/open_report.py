"""Check a closed aggregate against its controls and print the public count tables."""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
METRICS={'precision':'Precision','recall':'Recall','fpr':'False positive rate','f1':'F1',
         'recall_at_1pct_fpr':'Recall at 1% FPR','auroc':'AUROC'}


def verified(x):
    assert x['tp']+x['fn']==13475 and x['fp']+x['tn']==11486
    cov=x['coverage']
    assert cov['files']==24961==cov['answered']+cov['errors']
    assert cov['errors']==sum(cov['kinds'].values())==cov['real']+cov['generated']
    sets=x['per_set']
    assert len(sets)==27
    for key in ('tp','fp','tn','fn','errors'):
        assert sum(row[key] for row in sets.values())==(cov if key=='errors' else x)[key]
    for name,row in sets.items():
        assert name.replace('-','').replace('_','').replace('.','').isalnum()
        for k in ('tp','fp','tn','fn','errors'):
            assert type(row[k]) is int and row[k]>=0
        assert row['generated']==row['tp']+row['fn']
        assert row['real']==row['fp']+row['tn']
        assert row['errors']<=row['tn']+row['fn']
        for k,d,c in [('recall','generated','tp'),('fpr','real','fp')]:
            if row[d]:
                assert math.isclose(row[k],100*row[c]/row[d])
            else:
                assert row[k] is None
    tp=x['tp']
    fp=x['fp']
    for key,check in [('precision',100*tp/(tp+fp)),('recall',100*tp/13475),
                      ('fpr',100*fp/11486),('f1',200*tp/(13475+tp+fp))]:
        assert math.isclose(x[key],check)
    for k in METRICS:
        lo,hi=x[k+'_ci']
        mx=1 if k=='auroc' else 100
        assert 0<=lo<=hi<=mx and 0<=x[k]<=mx
    receipt=x['receipt']
    assert receipt['inputs']==24957 and receipt['paths']==24961
    assert receipt['control']['changed']==0 and receipt['control']['files']==100
    assert receipt['control']['largest_delta']<.0001
    assert 0<=receipt['errors']<=cov['errors'] and 0<=receipt['cpu']<=24957
    assert receipt['blocks']>0
    return x


def report(x):
    v=verified(x)
    cov=x['coverage']
    proof=x['receipt']
    parts=[]
    add=parts.append
    def rate(p):
        return '—' if p is None else f'{p:.2f}%'
    add('# SimLBR AIGC on TPB v1 open\n')
    add(f"SimLBR flagged {v['tp']:,} of the 13,475 generated images and {v['fp']:,} of the "
        f"11,486 authentic photos. On this sample, {rate(v['precision'])} of the images "
        f"it flagged were generated. It missed {v['fn']:,} generated images and left "
        f"{v['tn']:,} authentic photos unflagged.\n")
    add('| Measure | Estimate | 95% interval |\n| --- | ---: | ---: |')
    for k,name in METRICS.items():
        fmt=(lambda x:f'{x:.4f}') if k=='auroc' else rate
        lo,hi=v[k+'_ci']
        add(f'| {name} | {fmt(v[k])} | {fmt(lo)} to {fmt(hi)} |')
    add('\n## Limits\n')
    add('Precision depends on the mix of authentic and generated images. '
        'The 27 sets in this open split include older generators. '
        'SimLBR may have seen related training data, including ProGAN. '
        'Tintype researchers had access to the open sample before calibration. '
        'The intervals describe variation across files in these sets. '
        'Performance on new generators, edited photos and typical camera rolls remains uncertain.\n')
    add('## Method and coverage\n')
    add('We used the [SimLBR AIGC head](https://huggingface.co/MVRL/SimLBR) with '
        '[DINOv3 ViT-L/16](https://huggingface.co/facebook/dinov3-vitl16-pretrain-lvd1689m). '
        'The [protocol](PROTOCOL.md) fixes the weights and preprocessing. '
        'A sigmoid score strictly above 0.5 flags an image. Inference used float32 '
        'on an RTX 5090 in batches of 32. Two checks of 100 separate training images '
        'produced identical decisions. Four previously published controls reproduced '
        'before the aggregate read.\n')
    add(f"All 24,957 distinct file hashes paired with their extensions were checked against "
        f"the open manifest. The four repeated entries retain their original weight. "
        f"The detector answered {cov['answered']:,} of 24,961 rows with {cov['errors']:,} errors. "
        f"The run used {proof['cpu']:,} CPU fallbacks on distinct inputs. "
        "The benchmark counts failures as unflagged with a score of zero.\n")
    if cov['errors']:
        add(f"Failures involved {cov['generated']:,} generated images and {cov['real']:,} authentic photos.\n")
    add('Recall at 1% FPR uses a separate cutoff determined by authentic photos in this sample. '
        'AUROC gives tied scores half credit. Intervals use 2,000 within-class bootstrap '
        'draws with seed 20261125. [Aggregate and verification hashes](result.json)\n')
    add('## Counts by set\n')
    add('| Set | Generated | Real | TP | FP | FN | TN | Errors | Recall | Real flagged |\n'
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
    for k,row in v['per_set'].items():
        counts=[f"{row[key]:,}" for key in ('generated','real','tp','fp','fn','tn','errors')]
        add('| '+' | '.join([k,*counts,rate(row['recall']),rate(row['fpr'])])+' |')
    return '\n'.join(parts)+'\n'


if __name__=='__main__':
    assert __debug__
    src=HERE/'result.json'
    out=HERE/'RESULT.md'
    raw=src.read_bytes()
    assert sha256(raw).hexdigest()==sys.argv[1]
    doc=json.loads(raw)
    assert set(doc)=={'simlbr'}
    text=report(doc['simlbr'])
    with out.open('x') as f:
        f.write(text)
    print('SimLBR report',sha256(out.read_bytes()).hexdigest())
