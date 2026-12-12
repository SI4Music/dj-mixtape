"""Screen local session exports and learn a limited pairwise prior under explicit gates."""

from collections import Counter
import hashlib
import math
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from .blind import stamp
from .source import load, save
from .search import FEATURES


def check(record, manifest):
    if record.get("study") != manifest["study"]:
        raise ValueError("wrong study")
    key = record["session"]
    if not isinstance(key, str) or len(key) < 8:
        raise ValueError("missing session ID")
    rows = record["results"]
    by_id = {r["id"]: r for r in rows}
    if len(by_id) != len(rows) or set(by_id) != {p["id"] for p in manifest["pairs"]}:
        raise ValueError("incomplete or repeated trial")
    decisions = []
    answers = []
    for p in manifest["pairs"]:
        r = by_id[p["id"]]
        a, b = p["sides"]
        if sorted([r["A"], r["B"]]) != sorted([a["sha256"], b["sha256"]]):
            raise ValueError("wrong audio")
        if r["seconds"] != p["seconds"] or r["start"] != p["start"]:
            raise ValueError("wrong passage")
        if not all(
            math.isfinite(r["exposure"][k]) and r["exposure"][k] >= 3
            for k in ("A", "B")
        ):
            raise ValueError("insufficient exposure")
        marked = r.get("marked")
        if marked is not None and (
            marked["side"] not in ("A", "B")
            or not p["start"] - 0.01
            <= marked["songSeconds"]
            <= p["start"] + p["seconds"] + 0.01
        ):
            raise ValueError("invalid time marker")
        dec = r["decision"]
        if (
            dec not in ("A", "B", "Both", "Neither", "Unsure")
            or r["picked"] != (r[dec] if dec in ("A", "B") else dec)
            or not r["reason"]
        ):
            raise ValueError("invalid response")
        if p["identity"]:
            if dec in ("A", "B"):
                raise ValueError("directional identity vote")
            continue
        answers.append((p["id"], dec, r["reason"], r["picked"]))
        if dec not in ("A", "B") or "stats" not in a or "stats" not in b:
            continue
        diff = [a["stats"][k] - b["stats"][k] for k in FEATURES]
        sign = 1 if r["picked"] == a["sha256"] else -1
        decisions.append((p["artist"].casefold().strip(), key, np.array(diff) * sign))
    return decisions, answers


def split_label(s):
    return hashlib.sha256(s.encode()).hexdigest()


def fit(rows):
    artists = sorted({r[0] for r in rows}, key=split_label)
    sessions = sorted({r[1] for r in rows}, key=split_label)
    out = dict(
        status="insufficient evidence",
        decisions=len(rows),
        artists=len(artists),
        sessions=len(sessions),
    )
    if len(rows) < 80 or len(artists) < 7 or len(sessions) < 12:
        return out
    unseen = set(artists[: max(2, len(artists) // 4)])
    fresh = set(sessions[: max(3, len(sessions) // 4)])
    x = np.array([v for a, s, v in rows if a not in unseen and s not in fresh])
    y = np.array([v for a, s, v in rows if a in unseen and s in fresh])
    out.update(train=len(x), test=len(y), held_out_artists=sorted(unseen))
    if len(x) < 40 or len(y) < 12:
        return out
    # A signed difference points to the chosen side. No intercept or letter feature.
    scale = np.maximum(np.sqrt(np.mean(x * x, axis=0)), 0.01)
    z = x / scale

    def objective(w):
        return np.logaddexp(0, -z @ w).sum() + 2 * (w @ w), -z.T @ expit(-z @ w) + 4 * w

    fitted = minimize(objective, np.zeros(x.shape[1]), jac=True, method="L-BFGS-B")
    if not fitted.success:
        return dict(out, status="fit failed")
    weights = fitted.x / scale
    loss = np.logaddexp(0, -y @ weights).mean()
    accuracy = np.mean(y @ weights > 0)
    out.update(
        log_loss=float(loss), chance_log_loss=float(np.log(2)), accuracy=float(accuracy)
    )
    if loss < np.log(2) and accuracy > 0.5:
        out.update(
            status="validated", features=list(FEATURES), weights=weights.tolist()
        )
    else:
        out.update(status="held-out check failed")
    return out


def aggregate(manifest_path, paths, dest):
    m = load(manifest_path)
    if m["study"] != stamp({k: v for k, v in m.items() if k != "study"}) or not any(
        p["identity"] for p in m["pairs"]
    ):
        raise ValueError("Use the unmodified study manifest with an identity trial")
    accepted = set()
    rejections = Counter()
    rows = []
    counts = Counter()
    reasons = Counter()
    choices = Counter()
    for p in paths:
        try:
            r = load(p)
            if r["session"] in accepted:
                raise ValueError("duplicate session")
            observations, answers = check(r, m)
            accepted.add(r["session"])
            rows.extend(observations)
            for trial, answer, reason, picked in answers:
                counts[answer] += 1
                reasons[reason] += 1
                choices[trial + " " + picked] += 1
        except (
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            OSError,
            OverflowError,
        ) as err:
            rejections[str(err)] += 1
    model = fit(rows)
    model.update(
        study=m["study"],
        accepted_sessions=len(accepted),
        rejections=dict(rejections),
        choices=dict(choices),
        counts=dict(counts),
        reasons=dict(reasons),
    )
    save(dest, model)
    return model
