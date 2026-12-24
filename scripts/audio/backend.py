from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import warnings

os.environ.setdefault("MIOPEN_FIND_MODE", "FAST")  # mandatory for audio models on ROCm
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
warnings.filterwarnings("ignore")

MODELS = os.environ.get("AMS_MODELS_DIR") or r"E:\AI_Models"
DIAR_CONFIG = os.path.join(MODELS, "pyannote-speaker-diarization-3.1", "config_local.yaml")
W2V_DIR = os.path.join(MODELS, "wav2vec2-age-gender")
PYANNOTE_LIBS = os.path.join(MODELS, "pyannote_rocm_libs")
PYANNOTE_CPU_PY = os.path.join(MODELS, "pyannote_env", "Scripts", "python.exe")
SR = 16000
LABELS = ("F", "M", "C")  # model id2label: 0 female, 1 male, 2 child
LOW_CONF = 0.80


def log(msg):
    print(msg, flush=True)


# --------------------------------------------------------------------------- SRT
TS = r"(\d+):(\d+):(\d+)[,.](\d+)"


def _sec(h, m, s, ms):
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")[:3]) / 1000.0


def parse_srt(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    cues = []
    for block in re.split(r"\r?\n\s*\r?\n", text.strip()):
        lines = block.strip().splitlines()
        for i, ln in enumerate(lines):
            m = re.search(TS + r"\s*-->\s*" + TS, ln)
            if m:
                g = m.groups()
                idx = lines[i - 1].strip() if i > 0 and lines[i - 1].strip().isdigit() else str(len(cues) + 1)
                body = " ".join(lines[i + 1:])
                body = re.sub(r"<[^>]+>|\{[^}]*\}", "", body).strip()
                a, b = _sec(*g[:4]), _sec(*g[4:])
                if b > a:
                    cues.append({"id": int(idx), "start": a, "end": b, "text": body})
                break
    cues.sort(key=lambda c: c["start"])
    return cues


# --------------------------------------------------------------------------- audio
class Audio:
    def __init__(self, wav_path):
        import soundfile as sf
        self.pcm, sr = sf.read(wav_path, dtype="int16")
        assert sr == SR, sr
        self.dur = len(self.pcm) / SR

    def get(self, a, b):
        import numpy as np
        i, j = max(0, int(a * SR)), min(len(self.pcm), int(b * SR))
        return self.pcm[i:j].astype(np.float32) / 32768.0


# --------------------------------------------------------------------------- regions / scenes
def build_regions(cues, gap, pad, total):
    """Merge cues whose gap <= `gap`, pad each block. Returns [(a, b, [cue indexes])]."""
    regions = []
    for k, c in enumerate(cues):
        if regions and c["start"] - regions[-1][1] <= gap:
            regions[-1][1] = max(regions[-1][1], c["end"])
            regions[-1][2].append(k)
        else:
            regions.append([c["start"], c["end"], [k]])
    out = []
    for a, b, ks in regions:
        a, b = max(0.0, a - pad), min(total, b + pad)
        if out and a <= out[-1][1]:  # padding made them touch
            out[-1] = (out[-1][0], b, out[-1][2] + ks)
        else:
            out.append((a, b, ks))
    return out


def assign_scenes(cues, scene_gap):
    s = 0
    for k, c in enumerate(cues):
        if k and c["start"] - cues[k - 1]["end"] > scene_gap:
            s += 1
        c["scene"] = s


# --------------------------------------------------------------------------- wav2vec2 age/gender
class GenderModel:
    def __init__(self, device, fp16):
        import torch
        import torch.nn as nn
        from safetensors.torch import load_file
        from transformers import Wav2Vec2Config
        from transformers.models.wav2vec2.modeling_wav2vec2 import Wav2Vec2Model

        class ModelHead(nn.Module):
            def __init__(self, cfg, n):
                super().__init__()
                self.dense = nn.Linear(cfg.hidden_size, cfg.hidden_size)
                self.dropout = nn.Dropout(cfg.final_dropout)
                self.out_proj = nn.Linear(cfg.hidden_size, n)

            def forward(self, x):
                return self.out_proj(torch.tanh(self.dense(self.dropout(x))))

        class AgeGenderModel(nn.Module):
            # plain nn.Module + load_file(strict=False): avoids PreTrainedModel.from_pretrained
            # (all_tied_weights_keys error in transformers 5.x)
            def __init__(self, cfg):
                super().__init__()
                self.wav2vec2 = Wav2Vec2Model(cfg)
                self.age = ModelHead(cfg, 1)
                self.gender = ModelHead(cfg, 3)

        cfg = Wav2Vec2Config.from_pretrained(W2V_DIR)
        cfg.layerdrop = 0.0
        cfg.apply_spec_augment = False
        m = AgeGenderModel(cfg)
        missing, unexpected = m.load_state_dict(load_file(os.path.join(W2V_DIR, "model.safetensors")), strict=False)
        bad = [k for k in missing if not k.endswith("masked_spec_embed")]
        if bad:
            raise RuntimeError(f"wav2vec2-age-gender: missing weights {bad[:5]}")
        self.torch = torch
        self.device = device
        self.dtype = torch.float16 if fp16 else torch.float32
        self.model = m.eval().to(device=device, dtype=self.dtype)

    def predict(self, clips, max_batch_sec=96.0, bucket=0.25):
        """clips: list of float32 arrays. Returns (N,3) probs [F, M, C] and (N,) age (years)."""
        import numpy as np
        torch = self.torch
        n = len(clips)
        probs, ages = np.zeros((n, 3), np.float32), np.zeros(n, np.float32)
        order = sorted(range(n), key=lambda i: len(clips[i]))
        step = int(bucket * SR)
        k = 0
        with torch.inference_mode():
            while k < n:
                L = -(-len(clips[order[min(n - 1, k)]]) // step) * step
                batch = []
                while k < n:
                    Li = -(-len(clips[order[k]]) // step) * step
                    if batch and Li * (len(batch) + 1) > max_batch_sec * SR:
                        break
                    L = max(L, Li)
                    batch.append(order[k])
                    k += 1
                x = np.zeros((len(batch), L), np.float32)
                mask = np.zeros((len(batch), L), np.int64)
                for r, i in enumerate(batch):
                    c = clips[i]
                    c = (c - c.mean()) / np.sqrt(c.var() + 1e-7)  # do_normalize
                    x[r, :len(c)] = c
                    mask[r, :len(c)] = 1
                xt = torch.from_numpy(x).to(self.device, self.dtype)
                mt = torch.from_numpy(mask).to(self.device)
                hs = self.model.wav2vec2(xt, attention_mask=mt)[0]
                flen = self.model.wav2vec2._get_feat_extract_output_lengths(mt.sum(-1))
                fm = (torch.arange(hs.shape[1], device=self.device)[None] < flen[:, None]).to(hs.dtype)
                pooled = (hs * fm[..., None]).sum(1) / fm.sum(1, keepdim=True)
                p = torch.softmax(self.model.gender(pooled).float(), -1).cpu().numpy()
                a = self.model.age(pooled).float().squeeze(-1).cpu().numpy() * 100
                probs[batch], ages[batch] = p, a
        return probs, ages


def line_window(c, min_len=1.0):
    a, b = c["start"], c["end"]
    if b - a < min_len:
        mid = (a + b) / 2
        a, b = mid - min_len / 2, mid + min_len / 2
    return a, min(b, a + 12.0)


# --------------------------------------------------------------------------- diarization
def _pyannote_import():
    import numpy as np
    if not hasattr(np, "NaN"):
        np.NaN = np.nan  # pyannote.core 5.0 + numpy 2.x
    try:
        import torchaudio  # noqa: F401
    except ImportError:
        for p in (os.path.join(PYANNOTE_LIBS, "_torchaudio_shim"), PYANNOTE_LIBS):
            if p not in sys.path:
                sys.path.append(p)  # appended: C:\rocm312 site-packages keep priority
    import torch
    from pyannote.audio import Pipeline
    from pyannote.audio.core.task import Problem, Resolution, Specifications
    if hasattr(torch.serialization, "add_safe_globals"):
        torch.serialization.add_safe_globals([torch.torch_version.TorchVersion, Specifications, Problem, Resolution])
    return Pipeline


def diarize_array(wave, device, batch=None):
    # fp32 on purpose: fp16 autocast collapsed Kalifornia to 2 speakers and was not faster.
    import torch
    Pipeline = _pyannote_import()
    p = Pipeline.from_pretrained(DIAR_CONFIG)
    if batch:
        p.segmentation_batch_size = p.embedding_batch_size = batch
    p.to(torch.device(device))
    ann = p({"waveform": torch.from_numpy(wave)[None], "sample_rate": SR})
    return [(float(s.start), float(s.end), str(l)) for s, _, l in ann.itertracks(yield_label=True)]



