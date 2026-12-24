#!/usr/bin/env python3
"""Make the TPB v3 pilot's SDXL images on the GPU machine (docs/benchmark/v3/PILOT.md).

  pilot_tpb_v3.py prompts --generator sdxl-1.0-base      writes prompts.jsonl
  python pilot_tpb_v3_local.py prompts.jsonl OUT --config pilot-generators.json [--limit 4]
  pilot_tpb_v3.py adopt --generator sdxl-1.0-base        records the finished files

Copy prompts.jsonl there and the PNGs back. One image per prompt, with the seed in the file.
A finished image is skipped, so a stopped run can be started again. It exits at once if another
program is using the GPU. Needs torch, diffusers, transformers, accelerate and safetensors in an
environment of its own.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

SLUG = "sdxl-1.0-base"


def gpu_is_free(limit_mib=1500, limit_util=10):
    out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,utilization.gpu", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True, check=True).stdout.split("\n")[0]
    used, util = (int(x) for x in out.split(","))
    return used < limit_mib and util < limit_util


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prompts", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    if not gpu_is_free():
        sys.exit("the GPU is in use; nothing was started")
    import diffusers
    import torch
    from diffusers import StableDiffusionXLPipeline
    g = next(x for x in json.loads(a.config.read_text())["generators"] if x["slug"] == SLUG)
    rows = [json.loads(x) for x in a.prompts.read_text(encoding="utf-8").splitlines() if x.strip()][:a.limit]
    a.out.mkdir(parents=True, exist_ok=True)
    pipe = StableDiffusionXLPipeline.from_pretrained(g["id"], revision=g["revision"], variant="fp16", torch_dtype=torch.float16,
                                                     use_safetensors=True, add_watermarker=False).to("cuda")
    pipe.set_progress_bar_config(disable=True)
    (a.out / "run.json").write_text(json.dumps({"model": g["id"], "revision": g["revision"], "params": g["params"], "torch": torch.__version__,
                                                "diffusers": diffusers.__version__, "gpu": torch.cuda.get_device_name(0),
                                                "scheduler": type(pipe.scheduler).__name__}, indent=1))
    for i, r in enumerate(rows, 1):
        dest = a.out / f"{r['id']}.png"
        if dest.exists():
            continue
        im = pipe(prompt=r["prompt"], width=r["width"], height=r["height"], num_inference_steps=g["params"]["steps"],
                  guidance_scale=g["params"]["guidance"], generator=torch.Generator("cuda").manual_seed(r["seed"])).images[0]
        part = dest.with_suffix(".part")
        im.save(part, "PNG")
        part.replace(dest)
        print(f"{i}/{len(rows)}", flush=True)


if __name__ == "__main__":
    main()
