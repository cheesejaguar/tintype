"""Build the Video Reality Test clip list from the release layout and metadata.
Reads no detector output. Usage: python -I build_cliplist.py <release_root> <out_tsv> <mediainfo_tsv>"""
import json,os,re,sys,subprocess,csv
from concurrent.futures import ThreadPoolExecutor
D,OUT,MEDIA=sys.argv[1:4]
def norm(s): return re.sub(r'[^a-z0-9]+','',s.lower())
hard={}
for l in open(f'{D}/Real_ASMR/metadata.jsonl'):
    j=json.loads(l); hard[norm(j['prompt'])]=int(os.path.basename(j['video'])[:-4])
assert len(hard)==100
def by_prompt(path):
    j=json.load(open(path)); m={}
    for k,v in j.items():
        assert norm(v) in hard,(path,k); m[int(k)]=hard[norm(v)]
    return m
sora_it2v=by_prompt(f'{D}/Sora2-it2v/sora-prompt-image.json')
sora_t2v=by_prompt(f'{D}/Sora2-t2v/sora-prompt.json')
veo=by_prompt(f'{D}/Veo3.1-fast/flow.json')
def opensora_map(sub):
    p=f'{D}/OpensoraV2/{sub}/video_256px'; m={}
    for x in os.listdir(p):
        if x.endswith('.txt'):
            n=norm(open(f'{p}/{x}').read()); c=[i for q,i in hard.items() if n.startswith(q)]
            assert len(c)==1,(sub,x); m[int(x[-8:-4])]=c[0]
    return m
easy_fake=json.load(open(f'{D}/Fake_ASMR_easy/prompt.json'))
easy_real={}
for l in open(f'{D}/Real_ASMR_easy/metadata.jsonl'):
    j=json.loads(l); easy_real[norm(j['prompt'])]=easy_real.get(norm(j['prompt']),[])+[int(os.path.basename(j['video'])[:-4])]
P='prompt text equals the real clip prompt (%s)'
# folder -> (generator, mode, mode_as_release, watermark, difficulty, index regex, pairing)
rows=[]
def add(folder,gen,mode,mode_rel,wm,diff,rx,pair):
    p=f'{D}/{folder}'
    for x in sorted(os.listdir(p)):
        if not x.endswith('.mp4'): continue
        m=re.fullmatch(rx,x); assert m,(folder,x); i=int(m.group(1))
        pid,basis,guess=pair(i)
        rows.append(dict(path=f'{p}/{x}',label=0 if gen=='real' else 1,generator=gen,mode=mode,sora2_watermark=wm,difficulty=diff,
            paired_real_id=pid,pair_basis=basis,index_guess_real_id=guess,release_folder=folder,mode_as_release=mode_rel,clip_id=(f'{diff}/{i}' if gen=='real' else '')))
add('Real_ASMR/videos','real','real','real_hard','','hard',r'(\d+)\.mp4',lambda i:('','',''))
add('Real_ASMR_easy/videos','real','real','real_easy','','easy',r'(\d+)\.mp4',lambda i:('','',''))
def ef(i):
    v=easy_fake[f'video{i}']; assert v['video_name']==f'video{i}.mp4'; assert i in easy_real[norm(v['prompt'])]
    return (f'easy/{i}',P%'Fake_ASMR_easy/prompt.json vs Real_ASMR_easy/metadata.jsonl, same index',f'easy/{i}')
add('Fake_ASMR_easy/opensora_prompt_video','opensora','it2v','opensora_prompt_video','','easy',r'video(\d+)\.mp4',ef)
add('Fake_ASMR_easy/opensora_woprompt_video','opensora','i2v','opensora_woprompt_video','','easy',r'video(\d+)\.mp4',ef)
add('Fake_ASMR_easy/wan_prompt_video','wan','it2v','wan_prompt_video','','easy',r'video(\d+)\.mp4',ef)
add('Fake_ASMR_easy/wan_woprompt_video','wan','i2v','wan_woprompt_video','','easy',r'video(\d+)\.mp4',ef)
nometa=lambda off:(lambda i:('','none: no metadata in release; filename index only',f'hard/{i-off}'))
add('HunyuanVideo/i2v','HunyuanVideo','i2v','i2v','','hard',r'video_(\d+)\.mp4',nometa(0))
add('HunyuanVideo/t2v','HunyuanVideo','t2v','t2v','','hard',r'video_(\d+)\.mp4',nometa(0))
for sub,mode in [('i2v','i2v'),('t2i2v','t2i2v'),('t2v','t2v')]:
    om=opensora_map(sub)
    add(f'OpensoraV2/{sub}/video_256px','OpensoraV2',mode,sub,'','hard',r'opensora_newprompt_100_(\d+)\.mp4',
        lambda i,om=om:(f'hard/{om[i]}',P%'per-clip .txt beside the video',f'hard/{i}'))
add('Sora2-it2v','Sora2','it2v','it2v','with','hard',r'(\d+)\.mp4',lambda i:(f'hard/{sora_it2v[i]}',P%'Sora2-it2v/sora-prompt-image.json key = file index',f'hard/{i}'))
add('Sora2-it2v-wo-watermark','Sora2','it2v','it2v-wo-watermark','without','hard',r'(\d+)\.mp4',lambda i:(f'hard/{sora_it2v[i]}','assumed same numbering as Sora2-it2v (folder has no metadata); '+P%'Sora2-it2v/sora-prompt-image.json',f'hard/{i}'))
add('Sora2-t2v','Sora2','t2v','t2v','unstated','hard',r'(\d+)\.mp4',lambda i:(f'hard/{sora_t2v[i]}',P%'Sora2-t2v/sora-prompt.json key = file index',f'hard/{i}'))
add('StepVideo-t2v','StepVideo','t2v','t2v','','hard',r'video_(\d+)\.mp4',nometa(0))
add('Veo3.1-fast','Veo3.1-fast','unknown','','','hard',r'(\d+)\.mp4',lambda i:(f'hard/{veo[i]}',P%'Veo3.1-fast/flow.json key = file index',f'hard/{i}'))
add('Wan2.2/i2v-A14B','Wan2.2-A14B','i2v','i2v-A14B','','hard',r'wan_(\d+)\.mp4',nometa(1))
add('Wan2.2/t2v-A14B','Wan2.2-A14B','t2v','t2v-A14B','','hard',r'wan_(\d+)\.mp4',nometa(1))
add('Wan2.2/ti2v-5B','Wan2.2-5B','it2v','ti2v-5B','','hard',r'wan_(\d+)\.mp4',nometa(1))
allmp4=sorted(os.path.join(r,f) for r,_,fs in os.walk(D) for f in fs if f.lower().endswith(('.mp4','.mov','.webm','.mkv','.avi','.m4v')))
assert sorted(r['path'] for r in rows)==allmp4,(len(rows),len(allmp4))
cols=['path','label','generator','mode','sora2_watermark','difficulty','paired_real_id','pair_basis','index_guess_real_id','clip_id','release_folder','mode_as_release']
with open(OUT,'w',newline='') as f:
    w=csv.DictWriter(f,cols,delimiter='\t',lineterminator='\n'); w.writeheader(); w.writerows(rows)
def probe(r):
    o=subprocess.run(['ffprobe','-v','error','-count_packets','-show_format','-show_streams','-of','json',r['path']],capture_output=True,text=True)
    try:
        j=json.loads(o.stdout); v=[s for s in j['streams'] if s['codec_type']=='video'][0]; a=[s for s in j['streams'] if s['codec_type']=='audio']
        return [r['path'],'ok',j['format']['format_name'],j['format'].get('tags',{}).get('major_brand',''),v['codec_name'],v.get('profile',''),v.get('pix_fmt',''),v['width'],v['height'],v.get('avg_frame_rate',''),v.get('nb_read_packets',''),j['format'].get('duration',''),a[0]['codec_name'] if a else '',j['format'].get('size',''),o.stderr.strip().replace('\n',' | ')[:200]]
    except Exception as e:
        return [r['path'],'UNREADABLE']+['']*12+[(o.stderr.strip() or repr(e)).replace('\n',' | ')[:300]]
with ThreadPoolExecutor(8) as ex: res=list(ex.map(probe,rows))
with open(MEDIA,'w',newline='') as f:
    w=csv.writer(f,delimiter='\t',lineterminator='\n'); w.writerow(['path','status','container','major_brand','vcodec','profile','pix_fmt','width','height','avg_frame_rate','video_packets','duration_s','acodec','bytes','ffprobe_stderr']); w.writerows(res)
print(len(rows),'rows')
