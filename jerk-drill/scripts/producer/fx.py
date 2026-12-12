"""Print versioned FX scores with matched baseline, optional stems and a cue audit."""

from collections import Counter

import numpy as np
import soundfile as sf

from .fx_score import KINDS, STOCK, fingerprint, paths, read_bank
from .fx_sound import arrange_returns, revise_positions
from .search import meter, write_audio
from .sound import master
from .source import SR, db, digest, load, read, rms, save


def inputs(brief, session, scorefile, bank):
    score = load(scorefile)
    if fingerprint(brief, session, score["version"], bank) != score["inputs"]:
        raise ValueError("Input changed since cue planning. Create a new plan")
    roles, data, source = read_bank(bank)
    return score, read(session / "lead.wav"), roles, data, source


def revise(brief, session, scorefile, out, bank=STOCK):
    if out.exists():
        raise FileExistsError("Use a new output file")
    score, lead, roles, data, _ = inputs(brief, session, scorefile, bank)
    new = revise_positions(lead, score, load(brief)["bars"], roles, data)
    new["parent_sha256"] = digest(scorefile)
    save(out, new)
    return {
        "changes": dict(Counter(e["action"] for e in new["changes"])),
        "kept": sum(not e.get("bypass") for e in new["events"]),
    }


def routing(lead, session, version, wet, ride, send, stems=None):
    # Rebuild the pre-master with exactly the original summing order.
    files = paths(session, version)
    bed = lead.copy()
    change = wet.copy()
    for lane in ("music", "motif", "sends"):
        z = read(files[lane])
        bed += z
        if lane == "sends":
            amount = send
        else:
            amount = ride ** (0.55 if lane == "music" else 0.81)
        change += z * (amount - 1)[:, None]
        del z
    drum = read(files["drums"])
    bed += drum
    change += drum * (ride - 1)[:, None]
    del drum
    bass = read(files["kick"], True) + read(files["sub"], True)
    bed += bass[:, None]
    change += (bass * (ride - 1))[:, None]
    if stems:
        stems.mkdir(parents=True, exist_ok=True)
        for lane, signal in [
            ("before-bus", bed),
            ("returns", wet),
            ("backing-delta", change - wet),
        ]:
            sf.write(stems / (lane + ".wav"), signal, SR, subtype="FLOAT")
    return bed, change


def null_error(x, path):
    """Allow a single delivery gain on the earlier master. Reject missing or changed stems."""
    if sf.info(path).frames != len(x) or sf.info(path).samplerate != SR:
        raise ValueError("Changed print timebase")
    ref = read(path)
    gain = float(
        np.sum(x * ref, dtype=np.float64)
        / np.maximum(np.sum(x * x, dtype=np.float64), 1e-12)
    )
    err = float(db(rms(ref - x * gain) / rms(ref)))
    if not 0.25 <= gain <= 1.02 or err > -88:
        raise ValueError(f"Previous master fails reconstruction, residual {err:.2f} dB")
    return {"residual_db": round(err, 3), "gain": round(gain, 7)}


def match(original, prior, signal, dest):
    write_audio(dest / "mix.flac", signal)
    first = meter(dest / "mix.flac")
    target = min(
        -15.0, *(d["lufs_i"] - d["true_peak_dbtp"] - 1.5 for d in (prior, first))
    )
    receipt = {}
    for name, y, info in [("before", read(original), prior), ("mix", signal, first)]:
        p = dest / (name + ".flac")
        gain = target - info["lufs_i"]
        for _ in range(3):
            write_audio(p, y * 10 ** (gain / 20))
            result = meter(p)
            if abs(result["lufs_i"] - target) <= 0.101:
                break
            gain += target - result["lufs_i"]
        if (
            result["true_peak_dbtp"] > -1.2
            or sf.info(p).frames != len(signal)
            or abs(result["lufs_i"] - target) > 0.101
        ):
            raise ValueError("Delivery gate failed")
        receipt[name] = dict(**result, sha256=digest(p), gain_db=round(gain, 4))
    spread = abs(receipt["mix"]["lufs_i"] - receipt["before"]["lufs_i"])
    if spread > 0.20001:
        raise ValueError("A/B loudness differs")
    return receipt


def render(
    brief, session, scorefile, out, bank=STOCK, mute=(), stems=False, keep_rides=False
):
    if out.exists() and any(out.iterdir()):
        raise FileExistsError("Keep the previous print. Choose a new directory")
    score, lead, roles, data, source = inputs(brief, session, scorefile, bank)
    stamp = digest(scorefile)
    wet, raw, ride, send, log, warnings = arrange_returns(
        lead, score, roles, data, mute, keep_rides
    )
    del raw
    version = score["version"]
    path = session / (version + ".flac")
    out.mkdir(parents=True, exist_ok=True)
    bed, delta = routing(
        lead, session, version, wet, ride, send, out / "stems" if stems else None
    )
    if score.get("shape") is not None:
        from .dynamics import delta as performance_delta

        shape = performance_delta(score["shape"], load(brief), session, version, ride)
        delta += shape
        if stems:
            sf.write(
                out / "stems" / "performance-delta.wav", shape, SR, subtype="FLOAT"
            )
        del shape
    check = null_error(master(bed), path)
    old = meter(path)
    mix = master(bed + delta)
    del bed, delta
    results = match(path, old, mix, out)
    if stems:
        for family in KINDS[:-1]:
            if family in mute or not any(
                e["kind"] == family and not e.get("bypass") for e in score["events"]
            ):
                continue
            x = arrange_returns(
                lead, score, roles, data, [k for k in KINDS if k != family]
            )[0]
            sf.write(out / "stems" / (family + ".wav"), x, SR, subtype="FLOAT")
            del x
    (out / "score.json").write_bytes(scorefile.read_bytes())
    report = {
        "schema": "drill-fx-print-1",
        "score_sha256": stamp,
        "source_bank": score["inputs"]["bank"],
        "engine": source["origin"]["model"],
        "license": source["origin"]["license"],
        "lead_sha256": score["inputs"]["stems"]["lead"],
        "previous_master": check,
        "frames": len(mix),
        "delivery": results,
        "mute": list(mute),
        "keep_rides": keep_rides,
        "events": log,
        "review": warnings,
        "listener_status": "unrated",
    }
    save(out / "print.json", report)
    return {
        "delivery": results,
        "events": len(log),
        "review": len(warnings),
        "baseline_residual_db": check["residual_db"],
    }
