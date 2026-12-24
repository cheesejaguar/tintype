"""Skyra-RL on a list of clips with the repository's own recipe; only the generate call is swapped from vLLM to transformers
(PROTOCOL-VIF-SKYRA.md). Run with the Skyra repository's eval/inference_end2end folder and the qwen_vl_utils 0.0.11 source on sys.path.
python skyra_run.py <skyra repo root> <qwen_vl_utils src dir> <model dir> <clip list: key TAB path> <frames cache dir> <out.jsonl> [batch] [limit]
Frames: the repo's video_processor.extract_frames_from_video (16 uniform frames, short side 256, Lanczos, PNG, timestamps.txt).
Prompt: the repo's eval_vifbench.build_user_prompt on those frames, SYSTEM_PROMPT read from model_engine.py, images given with
min_pixels 224*224 and max_pixels 1280*28*28 as in model_engine.run_inference. Greedy, up to 8,192 new tokens.
Answer: the repo's eval_vifbench.parse_answer. Resumable: keys already in out.jsonl are skipped."""
import ast, json, os, sys, time
repo, qvu, model_dir, lst, cache, out = sys.argv[1:7]
batch = int(sys.argv[7]) if len(sys.argv) > 7 else 4; limit = int(sys.argv[8]) if len(sys.argv) > 8 else 0
e2e = os.path.join(repo, 'eval', 'inference_end2end'); sys.path[:0] = [e2e, qvu]
import torch
torch.cuda.set_per_process_memory_fraction(0.85)  # Windows lets CUDA allocations spill into shared system memory instead of failing, so the caching allocator never frees its cache; a cap makes it free and retry
from transformers import Qwen2_5_VLForConditionalGeneration, AutoProcessor
from qwen_vl_utils import process_vision_info
from video_processor import extract_frames_from_video
from eval_vifbench import build_user_prompt, parse_answer
src = open(os.path.join(e2e, 'model_engine.py'), encoding='utf-8').read()
SYSTEM_PROMPT = next(ast.literal_eval(n.value) for n in ast.parse(src).body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'SYSTEM_PROMPT')
import re
def messages(frame_paths, user_prompt):  # model_engine.run_inference's message construction, unchanged
    user_content = []; it = iter(frame_paths); parts = re.split(r"<image>", user_prompt)
    for i, t in enumerate(parts):
        if t.strip(): user_content.append({"type": "text", "text": t})
        if i < len(parts) - 1:
            try: user_content.append({"type": "image", "image": next(it), "min_pixels": 224 * 224, "max_pixels": 1280 * 28 * 28})
            except StopIteration: break
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_content}]
done = set()
if os.path.exists(out):
    for l in open(out, encoding='utf-8'):
        try: done.add(json.loads(l)['key'])
        except Exception: pass
todo = [l.rstrip('\n').split('\t')[:2] for l in open(lst, encoding='utf-8') if l.strip()]
todo = [(k, p) for k, p in todo if k not in done]
if limit: todo = todo[:limit]
print('to run', len(todo), 'already done', len(done), flush=True)
from transformers import AutoConfig
cfg = AutoConfig.from_pretrained(model_dir)
if isinstance(getattr(cfg, 'text_config', None), dict): del cfg.text_config  # saved by transformers 4.56 with a duplicate nested text_config; 4.51 reads the same fields from the top level
model, info = Qwen2_5_VLForConditionalGeneration.from_pretrained(model_dir, config=cfg, torch_dtype=torch.bfloat16, attn_implementation='sdpa', low_cpu_mem_usage=True, output_loading_info=True)  # load on the CPU, then move: loading straight to the GPU overflowed into shared system memory on Windows
print('loading info:', {k: len(v) for k, v in info.items()}, flush=True)
assert not info['missing_keys'] and not info['unexpected_keys'], info
model = model.to('cuda').eval(); torch.cuda.empty_cache()
print(f'GPU memory after load: allocated {torch.cuda.memory_allocated() / 2**30:.1f} GB, reserved {torch.cuda.memory_reserved() / 2**30:.1f} GB', flush=True)
proc = AutoProcessor.from_pretrained(model_dir); proc.tokenizer.padding_side = 'left'
t00 = time.time(); n = 0
with open(out, 'a', encoding='utf-8') as fo:
    for i in range(0, len(todo), batch):
        B = todo[i:i + batch]; texts, imgs, keys, errs = [], [], [], []
        for k, p in B:
            try:
                d = os.path.join(cache, k.replace('/', '__')[:-4])
                if not os.path.exists(os.path.join(d, 'timestamps.txt')): extract_frames_from_video(p, output_dir=d)
                up, fp, ts = build_user_prompt(d)
                if not up: raise ValueError('missing frames/timestamps')
                m = messages(fp, up); texts.append(proc.apply_chat_template(m, tokenize=False, add_generation_prompt=True))
                ii, _, _ = process_vision_info(m, return_video_kwargs=True); imgs += ii; keys.append(k)
            except Exception as e: errs.append((k, repr(e)))
        for k, e in errs: fo.write(json.dumps({'key': k, 'answer': 'Error', 'response': '', 'error': e}) + '\n')
        if keys:
            t0 = time.time()
            x = proc(text=texts, images=imgs, padding=True, return_tensors='pt').to('cuda')
            with torch.inference_mode(): y = model.generate(**x, max_new_tokens=8192, do_sample=False, use_cache=True)  # the released generation_config.json sets use_cache false (a training leftover); vLLM always caches, and without it every token re-runs the whole prompt
            y = y[:, x.input_ids.shape[1]:]; resp = proc.batch_decode(y, skip_special_tokens=True, clean_up_tokenization_spaces=False)
            dt = time.time() - t0
            for k, r, row in zip(keys, resp, y):
                fo.write(json.dumps({'key': k, 'answer': parse_answer(r), 'response': r, 'new_tokens': int((row != proc.tokenizer.pad_token_id).sum()), 'batch_seconds': round(dt, 2), 'batch_size': len(keys)}, ensure_ascii=False) + '\n')
            fo.flush()
        n += len(B)
        if (i // batch) % 10 == 0: print(f'{n}/{len(todo)} clips, {(time.time() - t00) / n:.2f} s per clip so far, peak VRAM {torch.cuda.max_memory_allocated() / 2**30:.1f} GB', flush=True)
print(f'SKYRADONE {n} clips in {time.time() - t00:.0f} s = {(time.time() - t00) / max(1, n):.2f} s per clip (batch {batch})', flush=True)
