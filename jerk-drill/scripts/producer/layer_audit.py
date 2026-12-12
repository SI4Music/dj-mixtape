"""Diagnostic projections on known buses. These cannot establish preference or intelligibility."""

import numpy as np

from .source import SR, db, filt, rms


def blocks(x):
    step = SR // 25
    return np.sqrt(
        np.mean(x[: len(x) // step * step].reshape(len(x) // step, -1) ** 2, axis=1)
    )


def presence(x):
    return blocks(filt(x, [1500, 4500], "bandpass", 3))


def quant(x):
    return (
        [round(float(v), 3) for v in np.percentile(x, [10, 50, 90])] if len(x) else []
    )


def audit(lead, before, space, wet):
    direct = presence(lead)
    other = before - lead
    use = direct > max(0.003, float(np.quantile(direct, 0.9)) * 0.25)
    active = blocks(wet) > 0.00316228
    exposed = active & use
    wet_band = presence(wet)
    loud = exposed & (wet_band > direct * 0.5)
    conditions = {}
    for label, x in (
        ("parent", other),
        ("space", other + space),
        ("returns", other + wet),
        ("mix", other + space + wet),
    ):
        competition = presence(x)
        y = x + lead
        delta = db(direct) - db(competition)
        conditions[label] = {
            "margin_db": quant(delta[use]),
            "with_fx_margin_db": quant(delta[exposed]),
            "fold_db": round(float(db(rms(y.mean(1))) - db(rms(y))), 3),
        }
    j = np.flatnonzero(loud)
    if len(j):
        j = j[np.argsort(wet_band[j] / direct[j])[::-1]]
    return {
        "window_s": 0.04,
        "direct_active_s": round(0.04 * use.sum(), 2),
        "returns_above_minus50_s": round(0.04 * active.sum(), 2),
        "together_s": round(0.04 * exposed.sum(), 2),
        "returns_near_direct_s": round(0.04 * loud.sum(), 2),
        "inspect_s": [round(float(t) * 0.04, 2) for t in j[:12]],
        "returns_to_direct_db": quant((db(wet_band) - db(direct))[exposed]),
        "conditions": conditions,
    }
