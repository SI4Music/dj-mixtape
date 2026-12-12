"""Characterize drum one-shots and choose contrasting palettes for the current singer."""

from pathlib import Path
import numpy as np

from .source import SR, F, db, rms, digest, read

DEFAULT = Path(__file__).resolve().parents[2] / "assets" / "research-kit"
ROLES = ("kick", "snare", "hat")


def shot(path):
    x = read(path, True)
    if len(x) > SR * 3 or np.max(abs(x)) < 0.0001:
        raise ValueError(
            f"Use a non-silent one-shot shorter than three seconds: {path}"
        )
    i = np.flatnonzero(abs(x) > np.max(abs(x)) * 0.02)[0]
    return x[max(0, i - 18) :] / np.max(abs(x))


def catalog(root):
    root = Path(root)
    if not (root / "LICENSE.md").is_file():
        raise ValueError("Record kit rights and credit in LICENSE.md")
    entries = []
    for role in ROLES:
        for p in sorted(root.glob(role + "-*")):
            if p.suffix.lower() not in (".wav", ".flac"):
                continue
            x = shot(p)
            e = np.cumsum(x.astype(float) ** 2)
            cut = np.searchsorted(e, 0.90 * e[-1])
            freqs = np.fft.rfftfreq(len(x), 1 / SR)
            s = abs(np.fft.rfft(x)) ** 2
            entries.append(
                dict(
                    name=p.name,
                    role=role,
                    sha256=digest(p),
                    centroid=round(np.average(freqs, weights=s)),
                    body_hz=round(freqs[np.argmax(s)]),
                    tail_ms=round(1000 * cut / SR),
                    crest=round(-db(rms(x[: max(1, cut)])), 2),
                    attack_ms=round(1000 * np.argmax(abs(x)) / SR, 2),
                )
            )
        if sum(a["role"] == role for a in entries) < 3:
            raise ValueError(f"Need at least three {role}-* files")
    return entries


def palettes(entries, brightness):
    sets = [{} for _ in range(3)]
    for role in ROLES:
        pool = [e for e in entries if e["role"] == role]
        # Different decay, center of gravity and transient targets at the same energy.
        profiles = {
            "kick": [(250, 135, 54), (600, 88, 65), (170, 175, 50)],
            "snare": [(2000, 115, 205), (3900, 85, 275), (1350, 175, 180)],
            "hat": [(8800, 51, 9500), (10100, 32, 10500), (7100, 100, 7800)],
        }
        for kit, (cent, decay, body) in zip(sets, profiles[role]):
            if role != "kick":
                cent *= np.clip(1.17 - brightness * 1.6, 0.68, 1.25)

            def distance(e):
                return (
                    abs(np.log(max(e["centroid"], 1) / cent))
                    + 0.62 * abs(np.log(max(e["tail_ms"], 2) / decay))
                    + 0.35 * abs(np.log(max(e["body_hz"], 20) / body))
                    + 0.009 * max(0, e["attack_ms"] - 16)
                    + 0.025 * abs(e["crest"] - 12)
                )

            e = min(pool, key=distance)
            kit[role] = e["name"]
            pool.remove(e)
    return sets


def samples(root, entry):
    sounds = {}
    for role, name in entry.items():
        x = shot(Path(root) / name)
        length = {"kick": 0.30, "snare": 0.38, "hat": 0.20}[role]
        x = x[: round(SR * length)].copy()
        x[-min(550, len(x)) :] *= np.linspace(1, 0, min(550, len(x)))
        # Fixed-window energy, bounded peak gain. Long tails retain their individual feel.
        norm = np.sqrt(np.sum(x * x) / (0.1 * SR))
        x *= min(1.25, {"kick": 0.224, "snare": 0.109, "hat": 0.039}[role] / norm)
        sounds[role] = x.astype(F)
    return sounds
