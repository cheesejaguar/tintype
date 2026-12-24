@echo off
rem PROTOCOL-I2V-WAN: arms V-S-I2V and V-S-I2V-C (arm V-S recipe), then gate-1 scoring. Resumable: train_frames.py resumes from <out>.ckpt.
cd /d A:\tintype-train
set HF_HOME=A:\tintype-train\hf
set P=venv\Scripts\python.exe -u
set C=--model vit_small_patch16_224 --init runs\tintype-video.safetensors --imagenet-norm --size 224 --epochs 1 --batch 64 --lr 2e-5 --p-dist 0.3 --seed 1 --root A:/tintype-train/data
if not exist runs\i2v_vs.pt %P% scripts\train_frames.py %C% --train data\i2v-train.rel.tsv --out runs\i2v_vs >> runs\i2v_vs.log 2>&1
if not exist runs\i2v_vsc.pt %P% scripts\train_frames.py %C% --train data\i2v-train-c.rel.tsv --out runs\i2v_vsc >> runs\i2v_vsc.log 2>&1
for %%m in (i2v_vs i2v_vsc) do for %%s in (calib genvideo confirm4-comgenvid) do if not exist runs\%%m_%%s.tsv %P% scripts\score_frames.py vit_small_patch16_224 runs\%%m.pt data\varm-eval\%%s runs\%%m_%%s.tsv --imagenet-norm >> runs\i2v_score.log 2>&1
for %%s in (calib genvideo confirm4-comgenvid) do if not exist runs\i2v_shipped_%%s.tsv %P% scripts\score_frames.py vit_small_patch16_224 runs\tintype-video.safetensors data\varm-eval\%%s runs\i2v_shipped_%%s.tsv --imagenet-norm >> runs\i2v_score.log 2>&1
echo ALLDONE >> runs\i2v_score.log
