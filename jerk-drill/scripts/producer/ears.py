"""Offline perceptual estimators. Loading this module never downloads or uploads audio."""

from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

from .source import digest, load

PINS = Path(__file__).resolve().parents[2] / "bench" / "listener" / "weights.json"
AXES = ["Coherence", "Musicality", "Memorability", "Clarity", "Naturalness"]


def prepare(samples, sr, seconds):
    """Mono, fixed centered crop, common RMS. Silence remains silent."""
    if samples.ndim == 2:
        samples = samples.mean(1)
    y = resample_poly(samples, 16000, sr)
    n = 16000 * seconds
    start = max(0, (len(y) - n) // 2)
    y = y[start : start + n]
    z = y * (0.1 / max(1e-6, np.sqrt(np.mean(y * y))))
    return np.pad(z.astype("float32"), (0, n - len(z)))


class Ears:
    def __init__(self, root, which=("meta", "laion"), threads=1):
        import torch
        from safetensors.torch import load_file
        from torch import nn

        torch.set_num_threads(threads)
        self.which = which
        self.torch = torch
        for f, row in load(PINS).items():
            if f.split("/")[0] in which and digest(root / f) != row["sha256"]:
                raise ValueError("Restore the exact model artifact " + f)
        if "meta" in which:
            from audiobox_aesthetics.model.aes import AesMultiOutput

            cfg = load(root / "meta/config.json")
            self.transforms = cfg["target_transform"]
            self.meta = AesMultiOutput(**cfg)
            self.meta.load_state_dict(load_file(str(root / "meta/model.safetensors")))
            self.meta.eval()
        if "laion" in which:
            from transformers import WhisperConfig, WhisperFeatureExtractor
            from transformers.models.whisper.modeling_whisper import WhisperEncoder

            repo = root / "laion"
            self.processor = WhisperFeatureExtractor.from_pretrained(
                str(repo), local_files_only=True
            )
            cfg = WhisperConfig.from_json_file(str(repo / "config.json"))
            self.encoder = WhisperEncoder(cfg)
            weights = load_file(str(repo / "model.safetensors"))
            self.encoder.load_state_dict(
                {
                    k.removeprefix("model.encoder."): v
                    for k, v in weights.items()
                    if k.startswith("model.encoder.")
                }
            )
            self.encoder.eval()

            def module(file, parts):
                layer = nn.Sequential(*parts)
                state = torch.load(repo / file, map_location="cpu", weights_only=True)
                if file.startswith("stage1_"):
                    state = {
                        k.removeprefix("bottleneck."): v
                        for k, v in state.items()
                        if k.startswith("bottleneck.")
                    }
                layer.load_state_dict(state)
                return layer.eval()

            self.bottleneck = module(
                "stage1_bottleneck.pt",
                [
                    nn.Linear(23040, 1024),
                    nn.ReLU(),
                    nn.Dropout(0.3),
                    nn.Linear(1024, 256),
                    nn.ReLU(),
                    nn.LayerNorm(256),
                ],
            )
            self.heads = {
                k: module(
                    "expert_" + k + ".pt",
                    [nn.Linear(256, 64), nn.ReLU(), nn.Linear(64, 1)],
                )
                for k in AXES
            }

    def hear(self, x, sr, *, pad_short=True):
        torch = self.torch
        if not np.isfinite(x).all() or len(x) < sr * 2:
            raise ValueError("Need finite audio")
        result = {}
        with torch.inference_mode():
            if "meta" in self.which:
                excerpt = prepare(x, sr, 10)
                if not pad_short:
                    # Reproduce the original variable-duration MusicPrefs run.
                    excerpt = excerpt[: (len(x) * 16000 + sr - 1) // sr]
                v = torch.from_numpy(excerpt)[None, None, :]
                scores = self.meta(
                    {"wav": v, "mask": torch.ones_like(v, dtype=torch.bool)}
                )
                for k, val in scores.items():
                    norm = self.transforms[k]
                    result[k] = round(val.item() * norm["std"] + norm["mean"], 6)
            if "laion" in self.which:
                sample = prepare(x, sr, 30)
                features = self.processor(
                    sample, sampling_rate=16000, return_tensors="pt"
                ).input_features
                emb = self.encoder(features).last_hidden_state.reshape(10, 150, 768)
                z = torch.cat([emb.mean(1), emb.amax(1), emb.amin(1)], dim=1)
                hidden = self.bottleneck(z.reshape(1, -1))
                for k, head in self.heads.items():
                    result[k] = round(head(hidden).item(), 6)
        if not result or not np.isfinite(list(result.values())).all():
            raise ValueError("No finite model scores")
        return result
