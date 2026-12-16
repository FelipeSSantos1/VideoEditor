"""Gera uma trilha instrumental com o ACE-Step 1.5 (MLX). Chamado pelo 06_abertura.py,
dentro do ambiente do próprio ACE-Step (uv run --project <ACE_STEP>), por isso não usa o config.py.
uso: musica_ace.py <pasta do ACE-Step> <saida.wav> <estilo> <bpm> <duracao_s> <seed>"""
import os, shutil, sys, tempfile

ace, saida, estilo, bpm, dur, seed = sys.argv[1:7]
os.environ["ACESTEP_CHECKPOINTS_DIR"] = os.path.expanduser("~/.cache/ace-step")
sys.path.insert(0, ace)
from acestep.handler import AceStepHandler
from acestep.llm_inference import LLMHandler
from acestep.inference import GenerationParams, GenerationConfig, generate_music

# 16 GB de RAM: LM 0.6B e offload para a CPU (o LM 1.7B estoura a memória do M1 Pro)
dit = AceStepHandler()
msg, ok = dit.initialize_service(project_root=ace, config_path="acestep-v15-turbo", device="auto",
                                 offload_to_cpu=True)
assert ok, msg
llm = LLMHandler()
msg, ok = llm.initialize(checkpoint_dir=os.environ["ACESTEP_CHECKPOINTS_DIR"], lm_model_path="acestep-5Hz-lm-0.6B",
                         backend="mlx", device="auto", offload_to_cpu=True)
assert ok, msg

with tempfile.TemporaryDirectory() as tmp:
    r = generate_music(dit, llm,
                       GenerationParams(task_type="text2music", thinking=True, caption=estilo,
                                        lyrics="[Instrumental]", instrumental=True, bpm=int(bpm),
                                        duration=float(dur), inference_steps=8, seed=int(seed)),
                       GenerationConfig(batch_size=1, audio_format="wav"), save_dir=tmp)
    if not r.success:
        raise SystemExit(f"ACE-Step falhou: {r.status_message}")
    shutil.move(r.audios[0]["path"], saida)
print(f"  música: {saida}")
