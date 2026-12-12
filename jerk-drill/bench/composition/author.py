"""Write the dedicated performance after inspecting the singer's line and source arrangement."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from producer.source import digest, load, save


def make(brief, analysis):
    if (
        digest(brief)
        != "b386cb338cc2989d19291effc12e2757a450df02292869930ecf6609489f913f"
    ):
        raise ValueError("Use the archived Chuc Phuc Cho Em grid")
    if load(analysis)["motif"]["names"] != ["B3", "D4", "E4", "F#4", "G4"]:
        raise ValueError("The source call changed")
    design = {
        "brief": digest(brief),
        "title": "Five notes, three registers",
        "sections": [
            [0, "rest"],
            [9, "space"],
            [15, "rise"],
            [17, "verse"],
            [25, "drive"],
            [31, "space"],
            [33, "drive"],
            [41, "verse"],
            [45, "drive"],
            [48, "rest"],
            [49, "call"],
            [57, "answer"],
            [64, "space"],
            [65, "crest"],
            [73, "drive"],
            [80, "rest"],
            [81, "drive"],
            [89, "verse"],
            [95, "space"],
            [97, "verse"],
            [105, "drive"],
            [110, "rise"],
            [112, "rest"],
            [113, "answer"],
            [121, "call"],
            [128, "rest"],
            [129, "crest"],
            [137, "answer"],
            [143, "space"],
            [145, "rest"],
            [153, "space"],
            [155, "rise"],
            [157, "drive"],
            [160, "rest"],
            [161, "crest"],
            [169, "answer"],
            [177, "rest"],
            [183, "coda"],
            [186, "rest"],
        ],
        "cuts": [
            [24, 12],
            [40, 9],
            [56, 12],
            [72, 11.5],
            [79, 10],
            [88, 12],
            [96, 8],
            [104, 11],
            [120, 11.5],
            [136, 12],
            [142, 10],
            [168, 12],
            [176, 8],
        ],
        "chords": [
            [1, 4, 3],
            [2, 4, 3],
            [17, 4, 3],
            [18, 4, 3],
            [15, 2, 4],
            [47, 4, 3],
            [64, 4, 3],
            [106, 4, 3],
            [114, 4, 3],
            [130, 4, 3],
            [138, 4, 3],
            [144, 4, 3],
        ],
        "strings": [
            [1, 9, 0.63],
            [29, 32, 0.48],
            [49, 57, 0.49],
            [65, 73, 0.65],
            [107, 112, 0.51],
            [125, 129, 0.56],
            [137, 144, 0.61],
            [145, 152, 0.76],
            [153, 161, 0.66],
            [161, 169, 0.79],
            [173, 177, 0.64],
            [183, 187, 0.36],
        ],
        "statements": [],
    }

    def line(bar, slots, order, end, gain, reason, **opts):
        design["statements"].append(
            dict(
                bar=bar,
                slots=slots,
                order=order,
                end=end,
                gain=gain,
                reason=reason,
                **opts,
            )
        )

    def sub(bar, slots, order, end, gain, reason, **opts):
        line(bar, slots, order, end, gain, reason, lane="sub", octave=-2, **opts)

    # A recognizable attack pattern with a held first note. Save a high answer for later.
    line(
        1,
        [2, 7.5, 10, 13, 17],
        [0, 1, 2, 3, 4],
        5.5,
        1.09,
        "State the singer’s pickup on a plucked string",
    )
    line(
        3,
        [3, 6, 8.5, 13],
        [3, 2, 1, 0],
        3.5,
        0.86,
        "Fold down to B while the bass is absent",
    )
    line(7, [1, 4, 6, 10], [4, 3, 1, 0], 5, 0.80, "Omit E and hold the third of G")
    line(10, [7, 10.5, 13], [2, 1, 0], 2.4, 0.71, "Shorten to three attacks")
    line(
        20,
        [1.5, 4, 6],
        [3, 2, 1],
        3.25,
        0.79,
        "Answer the line before the old vocal chop enters",
    )
    line(
        32,
        [0.5, 3, 4.5, 7],
        [0, 1, 2, 1],
        2.6,
        0.89,
        "Turn back to D before the second verse",
    )
    line(40, [4, 6.5, 8, 11], [4, 3, 2, 1], 3, 0.81, "End on the fifth of G")
    sub(
        47,
        [1, 5, 7, 9.5, 12],
        [0, 1, 2, 3, 4],
        3.5,
        0.92,
        "Give the pickup to the 808 before the first unaccompanied call",
        land=2,
    )
    line(54, [7.5, 9, 10.75], [3, 2, 1], 1.65, 0.56, "Two quick passing tones into D")
    sub(
        63,
        [1.5, 7, 9.5, 12],
        [0, 1, 2, 4],
        3.45,
        0.92,
        "Compress the call into the long held E",
        land=2,
    )
    line(77, [5, 6.5, 8], [4, 3, 2], 2.5, 0.65, "Play the high descent in the breath")
    line(
        88,
        [4, 8.5, 10, 12],
        [0, 1, 3, 4],
        3,
        0.61,
        "A short refrain between denser lines",
    )
    line(
        95,
        [10, 12.5, 14, 17, 20],
        [0, 1, 2, 3, 4],
        4.5,
        0.90,
        "Let the notes cross a bar line into the return",
    )
    line(109, [5.5, 7, 9], [4, 3, 2], 2.2, 0.78, "A descending response on A minor")
    sub(
        119,
        [0, 6, 8, 11],
        [4, 3, 1, 0],
        4.5,
        0.93,
        "Invert the register of the answer on G",
        land=4,
    )
    line(125, [5, 7, 8.5], [4, 3, 2], 2.7, 0.70, "Recall the first chorus")
    sub(
        127,
        [1.5, 7, 9, 11.5, 13.5],
        [0, 1, 2, 3, 4],
        2.2,
        0.95,
        "Restore the five-note ascent before silence",
        land=2,
    )
    line(
        143, [2, 5.5, 8, 12], [4, 2, 1, 2], 5, 0.79, "Open the bridge with a wider fall"
    )
    line(
        146,
        [2.5, 5, 8, 10.5],
        [0, 1, 2, 4],
        4.5,
        0.73,
        "Light ascending answer over the exposed singer",
        octave=0,
    )
    line(
        151,
        [1, 3.5, 6.5, 10.5],
        [4, 3, 1, 0],
        3.5,
        0.74,
        "Echo the opening in the softer register",
        octave=0,
    )
    line(
        154,
        [3, 6.5, 8, 10],
        [0, 1, 2, 3],
        2.6,
        0.78,
        "Stop short of G so the vocal can finish it",
    )
    sub(
        159,
        [1, 5.5, 8, 11, 13],
        [0, 1, 2, 3, 4],
        2.65,
        0.92,
        "Last low statement in E minor",
        land=2,
    )
    line(
        162,
        [2, 4.5, 6, 10],
        [0, 1, 2, 4],
        3,
        0.60,
        "Answer in the new key, omitting the passing tone",
        shift=2,
    )
    line(
        166,
        [6.5, 8, 9.75],
        [3, 2, 1],
        2,
        0.65,
        "Resolve to E on the major chord",
        shift=2,
    )
    sub(
        175,
        [0, 5.5, 8, 10.5, 13],
        [0, 1, 2, 3, 4],
        2.65,
        1.0,
        "End the bass phrase one whole tone higher",
        land=2,
        shift=2,
    )
    line(
        182,
        [0, 2, 4],
        [3, 2, 1],
        2.5,
        0.49,
        "Last pickup before the singer holds F sharp",
        shift=2,
    )
    return design


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("brief", "analysis", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    if a.out.exists():
        raise FileExistsError(a.out)
    save(a.out, make(a.brief, a.analysis))
