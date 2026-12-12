"""An authored reference-clock revision, using only the previous original-derived session."""

from pathlib import Path
import sys, argparse
import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from producer.sound import SR, read, ornaments, contour, filt, rhythm, window
from producer.source import save, load, digest
from producer.bank import catalog, palettes, samples, DEFAULT
from producer.search import meter, write_audio

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "production_review"))
from print_mix import master

BAR = 240 / 110
UNIT = BAR / 16


def render(src, dest):
    dest.mkdir(exist_ok=True, parents=True)
    plan = load(Path(__file__).resolve().parent.parent / "production_review/score.json")
    lead, back, motif, fx = [
        read(src / (k + ".wav")) for k in ["lead", "backing", "motif", "sends"]
    ]
    if lead.shape != (plan["frames"], 2):
        raise ValueError("Use the archived original edit at 110 BPM")
    t = np.arange(len(lead)) / SR

    def curve(points):
        return np.interp(
            t, np.array(points)[:, 0] * BAR, np.array(points)[:, 1]
        ).astype("float32")[:, None]

    events = []
    answers = []

    def place(bar, lane, slot, level, duration=0.0, lag=0.0, pan=0, **kwargs):
        e = dict(
            bar=bar,
            lane=lane,
            slot=slot,
            gain=level,
            duration=duration * UNIT,
            time=bar * BAR + slot * UNIT + lag,
            pan=pan,
            **kwargs,
        )
        (answers if lane in ("keys", "vowel", "swell") else events).append(e)

    # Retain the recognizable first three low accents. Open a different pocket on returns.
    for e in plan["variations"]["skip"]:
        i, s, lane = e["bar"], e["slot"], e["voice"]
        g = e["velocity"]
        solo = 34 <= i <= 48
        k = i - (82 if i >= 82 else 50 if i >= 50 else 9)
        dense = i in (16, 24, 57, 65, 81)
        if lane in ("kick", "sub") and not solo and not dense and i >= 9:
            if k % 8 == 7 and s >= 6:
                continue
            if i >= 50 and k % 4 == 2 and s == 3:
                s = 3.5
            if i in (32, 73, 88) and s > 3:
                continue
        if lane == "sub":
            key = e["key"]
            duration = e["gate"]
            dest_key = key
            if i >= 9 and not dense and not solo:
                if s == 6 and k % 4 == 1:
                    duration = 4.25
                    dest_key = key - 3
                elif s == 10 and k % 4 == 0:
                    dest_key = key + 2
                elif s == 14:
                    dest_key = key - 7
                if s == 3.5:
                    duration = 2.32
            if solo:
                key += 12
                dest_key = key
            place(
                i,
                lane,
                s,
                g * (1.28 if solo else 1.68),
                duration,
                key=key,
                glide=dest_key,
                lag=0.008,
            )
        elif lane == "kick":
            place(i, "kick", s, g * 0.80)
        elif lane == "clap":
            place(i, "snare", s, g * 0.83, lag=0.008)
            if s == 12 and k % 4 in (0, 2) and not solo:
                place(i, "clap", s, 0.27, lag=0.019, pan=-0.33)
        elif lane == "hat":
            if i >= 9 and k % 8 == 7 and s >= 11:
                continue
            place(
                i,
                lane,
                s,
                g * 0.88,
                lag=e.get("lag", 0) + (0.009 if s % 2 == 1 else 0),
                pan=e.get("pan", 0),
            )
        elif lane == "rim":
            place(i, "snare", s, 0.17, pan=0.36)
    # The falling three-note response comes back displaced and inverted after the solo.
    # Use the singer's own timbre in short, gated answers. Leave the first phrase exposed.
    for j, i in enumerate((12, 20, 28, 53, 61, 69, 85)):
        offsets = (10, 11.5, 13.5) if j % 2 == 0 else (9.5, 12, 14.5)
        melody = [72, 67, 63] if j < 3 else [63, 67, 72]
        if j == 6:
            melody = [75, 72, 67]
        for z, (s, pitch) in enumerate(zip(offsets, melody)):
            place(
                i,
                "vowel" if z != 1 else "keys",
                s,
                [0.78, 0.65, 0.56][z],
                1.4,
                key=pitch,
                pan=[-0.36, 0.29, 0.05][z],
            )
    for i in (8, 33, 49, 80):
        place(i, "swell", 6, 0.66, 10)
    kit = palettes(catalog(DEFAULT), 0.12)[1]
    k, b, d = rhythm(events, samples(DEFAULT, kit), len(lead))
    ornament, meta = ornaments(answers, dict(bars=[dict(start=BAR * 9)], hook=0), lead)
    # The dry lead stays exact. Sidechain the response and rhythm's bright band instead.
    voiced = np.clip(contour(lead.mean(1), 0.082) / 0.103, 0, 1)[:, None]
    ornament *= 1 - 0.73 * voiced
    d -= 0.22 * filt(d, [1500, 4900], "bandpass") * voiced
    back -= 0.14 * filt(back, [1250, 3900], "bandpass") * voiced
    back *= curve(
        [
            (0, 1),
            (7, 0.99),
            (8.84, 0.53),
            (9, 1),
            (32.4, 1),
            (33.86, 0.47),
            (34, 1),
            (49, 0.64),
            (50, 1),
            (73.5, 1),
            (78, 0.79),
            (80.9, 0.34),
            (81, 1),
        ]
    )
    fx *= curve([(0, 1), (77, 1), (80.87, 0.39), (81, 1)])
    drums = d + k[:, None]
    # Short slap after the last word of the turnarounds. No full-mix reverb.
    for i in (8, 32, 49, 73, 80):
        n = round(0.34 * SR)
        a = round((i + 0.39) * BAR * SR)
        delay = round(0.75 * BAR / 4 * SR)
        clip = filt(lead[a : a + n], [470, 4900], "bandpass")
        fx[a + delay : a + delay + n] += (
            clip * window(n, 0.022, 0.044)[:, None] * [0.16, 0.28]
        )
    music = back + motif + ornament
    buses = dict(
        lead=lead, accompaniment=music, returns=fx, drums=drums, sub=b[:, None]
    )
    for lane, x in buses.items():
        sf.write(dest / (lane + ".wav"), x, SR, subtype="FLOAT")
    mix = master(sum(buses.values()))
    write_audio(dest / "reprise.flac", mix)
    assert np.array_equal(lead, read(dest / "lead.wav"))
    save(
        dest / "reprise.json",
        dict(
            mode="authored on the release timeline",
            events=events,
            answers=answers,
            voice=meta,
            kit=kit,
            lead=digest(src / "lead.wav"),
            dry_lead_null=True,
            meter=meter(dest / "reprise.flac"),
            digest=digest(dest / "reprise.flac"),
        ),
    )
    print(meta, meter(dest / "reprise.flac"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--session", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    render(a.session, a.out)
