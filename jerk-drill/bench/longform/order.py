"""Compare a song with alternative paths having exactly the same ordered adjacent pairs."""

import csv
import hashlib
import io
import sys
import zipfile
from collections import Counter, defaultdict
from itertools import combinations, pairwise

import numpy as np

# isort: split
from common import interval, write

# isort: split
from producer import form_memory as fm


def alternatives(path):
    seen = set()
    # Three occurrences of the same role delimit two closed walks. Exchange the walks.
    for i, j, k in combinations(range(len(path)), 3):
        if path[i] != path[j] or path[j] != path[k]:
            continue
        other = (
            path[: i + 1] + path[j + 1 : k + 1] + path[i + 1 : j + 1] + path[k + 1 :]
        )
        if other == path or other in seen:
            continue
        assert Counter(other) == Counter(path) and Counter(pairwise(path)) == Counter(
            pairwise(other)
        )
        assert path[0] == other[0] and path[-1] == other[-1]
        seen.add(other)
        yield other


def load(path):
    with zipfile.ZipFile(path) as z:
        root = z.namelist()[0]
        if "64abeb509429e73d74559fb98e621dac866efea1" not in root:
            raise ValueError("Expected pinned Harmonix Set archive")
        for row in csv.DictReader(
            io.StringIO(z.read(root + "dataset/metadata.csv").decode())
        ):
            lines = (
                z.read(root + "dataset/segments/" + row["File"] + ".txt")
                .decode()
                .splitlines()
            )
            raw = [x.split()[1].lower() for x in lines if len(x.split()) >= 2]
            roles = tuple(fm.canon(r) for r in raw if r not in ["silence", "end"])
            artist = row["Artist"].lower().strip()
            fold = int(hashlib.sha256(artist.encode()).hexdigest(), 16) % 8
            yield artist, row["Genre"], roles, fold, row["Title"].lower().strip()


def bits(path, counts):
    return np.array(
        [
            [
                -np.log2(p[fm.ROLES.index(x)])
                for p in fm.probabilities(path[:i], counts).values()
            ]
            for i, x in enumerate(path)
        ]
    ).sum(0)


def triples(path):
    return Counter(zip(path, path[1:], path[2:]))


def run(data):
    rows = []
    strict = []
    for f in range(8):
        titles = {t for a, g, p, k, t in data if k == f}
        train = fm.train([p for a, g, p, k, t in data if k != f and t not in titles])
        for a, g, path, k, t in data:
            if k != f:
                continue
            controls = list(alternatives(path))
            if not controls:
                continue
            margins = np.array([bits(c, train) for c in controls]) - bits(path, train)
            assert np.max(abs(margins[:, 0])) < 1e-8
            votes = (0.5 + 0.5 * np.sign(np.round(margins, 8))).mean(0)
            rows.append((a, g, len(controls), votes))
            match = [triples(c) == triples(path) for c in controls]
            if any(match):
                hard = margins[match]
                # The first two tokens must match to keep the initial-context backoff identical.
                hard = hard[[c[:2] == path[:2] for c, m in zip(controls, match) if m]]
                if len(hard):
                    assert np.max(abs(hard[:, :2])) < 1e-8
                    strict.append(
                        (
                            a,
                            g,
                            len(hard),
                            (0.5 + 0.5 * np.sign(np.round(hard, 8))).mean(0),
                        )
                    )

    def summary(sub):
        artists = defaultdict(list)
        for a, g, n, v in sub:
            artists[a].append(v)
        by_artist = np.stack([np.mean(v, 0) for v in artists.values()])
        return {
            "songs": len(sub),
            "artists": len(artists),
            "controls": sum(x[2] for x in sub),
            "agreement": {
                name: interval(score)
                for name, score in zip(fm.probabilities([], {}).keys(), by_artist.T)
            },
            "paired_vs_trigram": interval(by_artist[:, 3] - by_artist[:, 1]),
        }

    return {
        "corpus": len(data),
        "all": summary(rows),
        "same_triples": summary(strict),
        "hip_hop": summary([r for r in rows if r[1] == "Hip-Hop"]),
    }


if __name__ == "__main__":
    data = list(load(sys.argv[1]))
    write(sys.argv[2], run(data))
    write(
        sys.argv[3],
        {
            "source": "Harmonix Set section transitions",
            "roles": fm.ROLES,
            "counts": fm.train([p for _, _, p, _, _ in data]),
        },
    )
