#!/usr/bin/env python3
"""Prepare, arrange, compare and revise a Jerk Drill production."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from producer import (
    arc,
    articulation,
    audition,
    branches,
    compose_audit,
    direction,
    dynamics,
    exposure,
    foley,
    fx,
    fx_audit,
    fx_score,
    layers,
    longform,
    performance,
    phrase,
    songwriting,
    taste,
    theme,
)
from producer.bank import DEFAULT, catalog
from producer.blind import build
from producer.critic import inspect_session
from producer.feedback import aggregate
from producer.revision import revise
from producer.search import batch
from producer.session import export
from producer.source import analyze, digest, load, save

ROOT = Path(__file__).resolve().parent.parent
HD = "a004b2790d73ffeaa535db458a1a79b539dfdbafbccc31f275d07e632ebd7816"


def prepare(args):
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    if digest(args.demucs) != HD:
        raise ValueError("Expected the pinned TorchAudio checkpoint")
    py = str(args.model_python or sys.executable)

    def launch(script, options):
        subprocess.run(
            [py, str(ROOT / "bench" / script), *map(str, options)], check=True
        )

    launch(
        "production_review/separate.py",
        ["--weights", args.demucs, "--out", out, "--track", "stems", args.input],
    )
    launch(
        "reconstruction/creative/analysis/beat_grid.py",
        ["--model", args.beat_model, "--out", out, "--recording", "source", args.input],
    )
    p = analyze(out / "stems", out / "source-beats.csv", hook=args.hook)
    save(out / "brief.json", p)
    return {
        "clock": p["clock"],
        "hook_seconds": p["bars"][p["hook"]]["start"],
        "returns": p["returns"],
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cmds = cli.add_subparsers(dest="action", required=True)

    def command(name, info, *keys):
        parser = cmds.add_parser(name, help=info)
        for k in keys:
            parser.add_argument("--" + k, type=Path, required=True)
        return parser

    prep = command(
        "prepare",
        "Separate a song and estimate an editable clock and brief.",
        "input",
        "demucs",
        "beat-model",
        "out",
    )
    prep.add_argument("--model-python", type=Path)
    prep.add_argument("--hook", type=float)
    analysis = command(
        "analyze",
        "Analyze aligned stems using a beat CSV or explicit BPM and origin.",
        "stems",
        "out",
    )
    analysis.add_argument("--beats", type=Path)
    analysis.add_argument("--bpm", type=float)
    analysis.add_argument("--origin", type=float)
    analysis.add_argument("--hook", type=float)
    command("index", "Measure and hash a cleared kit directory.", "kit", "out")
    production = command(
        "produce",
        "Render and inspect 72 hooks, write an edited performance and controls.",
        "brief",
        "stems",
        "out",
    )
    production.add_argument("--kit", type=Path, default=DEFAULT)
    production.add_argument("--print-stems", action="store_true")
    production.add_argument(
        "--full",
        type=int,
        choices=range(6),
        default=1,
        help="Number of full prints in order edit, first, other, control, prior",
    )
    production.add_argument("--preference", type=Path)
    production.add_argument("--custom", type=Path)
    command(
        "revise",
        "Compare an existing aligned print to one named release, then apply bounded automation.",
        "mix",
        "reference",
        "out",
    )
    command(
        "blind",
        "Build a level-matched offline browser session and a study manifest.",
        "spec",
        "out",
    )
    command(
        "review",
        "Reopen a session and locate mix risks by time.",
        "brief",
        "session",
        "out",
    )
    midi = command(
        "midi",
        "Write the tempo map, kit, 808 slides and response notes.",
        "brief",
        "session",
        "out",
    )
    midi.add_argument(
        "--version",
        choices=("edit", "first", "other", "prior", "control", "custom"),
        default="edit",
    )
    midi.add_argument(
        "--fx-score", type=Path, help="Add effect markers and written answer notes."
    )
    midi.add_argument(
        "--composition",
        type=Path,
        help="Use a new composition for kit, bass, pluck, harmony and sections.",
    )
    analyze_song = command(
        "song-map",
        "Trace repeated sung contours and transpositions.",
        "brief",
        "session",
        "out",
    )
    analyze_song.add_argument(
        "--anchor", type=int, help="Zero-based start of a four-bar vocal call."
    )
    compose = command(
        "compose",
        "Develop the vocal motif, drum phrases, sub and two-part voicings.",
        "brief",
        "session",
        "vocal-map",
        "out",
    )
    compose.add_argument("--direction", choices=["lift", "drift"], default="lift")
    compose.add_argument("--design", type=Path)
    compose.add_argument("--kit", type=Path, default=DEFAULT)
    direct = command(
        "direct",
        "Plan an entire performance from vocal, drum and bass phrasing.",
        "brief",
        "session",
        "vocal-map",
        "stems",
        "out",
    )
    direct.add_argument("--fx-score", type=Path)
    direct.add_argument(
        "--intent", choices=["kinetic", "intimate", "build", "flow"], default="kinetic"
    )
    direct.add_argument("--direction", choices=["lift", "drift"], default="lift")
    direct.add_argument("--kit", type=Path, default=DEFAULT)
    direct.add_argument("--bass-anchor", type=float, default=0.0)
    direct.add_argument("--strength", type=float, default=1.0)
    play = command(
        "articulate",
        "Play a fixed chart without rewriting its notes.",
        "brief",
        "score",
        "out",
    )
    play.add_argument("--strength", type=float, default=1.0)
    command(
        "branches",
        "Find two earlier continuations of a shared opening in a composition print.",
        "brief",
        "printed",
        "out",
    )
    command(
        "omit-reply",
        "Create a matched space after the final call of a controlled chart.",
        "brief",
        "printed",
        "out",
    )
    contextual = command(
        "context",
        "Build the full-history listening study with an omitted reply.",
        "brief",
        "prints",
        "space",
        "out",
    )
    contextual.add_argument("--title", default="The return")
    history = command(
        "memory",
        "Trace full-song returns and optionally cross two earlier cues with two later replies.",
        "brief",
        "printed",
        "out",
    )
    history.add_argument("--plan", type=Path)
    taste_check = command(
        "taste",
        "Recheck a listen or evolve decision against the original prints.",
        "audit",
    )
    taste_check.add_argument("--print-dir", action="append", type=Path, required=True)
    evolve = command(
        "evolve",
        "Write and compare three related hook entries across the whole performance.",
        "brief",
        "session",
        "parent",
        "models",
        "out",
    )
    evolve.add_argument(
        "--aim", choices=("balanced", "vocal", "movement"), default="balanced"
    )
    evolve.add_argument("--threads", type=int, default=1)
    evolve.add_argument("--kit", type=Path, default=DEFAULT)
    evolve.add_argument("--fx-score", type=Path)
    evolve.add_argument("--bank", type=Path, default=fx_score.STOCK)
    evolve.add_argument("--previous", type=Path)
    listen = command(
        "listen",
        "Compare full prints and optionally test two local rewrites.",
        "brief",
        "session",
        "models",
        "out",
    )
    listen.add_argument(
        "--take", action="append", nargs=2, required=True, metavar=("NAME", "PRINT_DIR")
    )
    listen.add_argument("--retain", required=True)
    listen.add_argument(
        "--aim", choices=("balanced", "vocal", "movement"), default="balanced"
    )
    listen.add_argument("--revise", action="store_true")
    listen.add_argument("--threads", type=int, default=1)
    listen.add_argument("--kit", type=Path, default=DEFAULT)
    listen.add_argument("--fx-score", type=Path)
    listen.add_argument("--bank", type=Path, default=fx_score.STOCK)
    listen.add_argument("--previous", type=Path)

    for name, fields in [("layer-plan", []), ("layer-print", ["score"])]:
        layer = command(
            name,
            "Score or render parallel layers over a verified composition.",
            "brief",
            "session",
            "printed",
            *fields,
            "out",
        )
        layer.add_argument("--kit", type=Path, default=DEFAULT)
        if name == "layer-plan":
            layer.add_argument(
                "--protect-vocal",
                action="store_true",
                help="Try stronger vocal-keyed attenuation of the snare room, brush, reverse vowel and echo.",
            )
        else:
            layer.add_argument("--fx-score", type=Path)
            layer.add_argument("--previous", type=Path)
            layer.add_argument("--bank", type=Path, default=fx_score.STOCK)
            layer.add_argument(
                "--mute", action="append", choices=layers.BUSES, default=[]
            )
            layer.add_argument("--print-stems", action="store_true")
            layer.add_argument(
                "--pack-stems",
                action="store_true",
                help="Zip aligned pre-master 32-bit float WAV tracks, the score and the receipt.",
            )
            layer.add_argument(
                "--controls",
                action="store_true",
                help="Print two matched partial mixes and the isolated unmastered returns.",
            )
    print_song = command(
        "compose-print",
        "Render a new performance over the verified existing mix.",
        "brief",
        "session",
        "score",
        "out",
    )
    print_song.add_argument("--kit", type=Path, default=DEFAULT)
    print_song.add_argument("--fx-score", type=Path)
    print_song.add_argument("--bank", type=Path, default=fx_score.STOCK)
    print_song.add_argument(
        "--previous",
        type=Path,
        help="The prior FLAC with the selected FX and backing controls.",
    )
    print_song.add_argument("--print-stems", action="store_true")
    print_song.add_argument(
        "--contrasts",
        action="store_true",
        help="Also print rhythm only and melody only changes.",
    )
    command(
        "compose-audit",
        "Reopen a composition, check its motif, stems and levels.",
        "brief",
        "session",
        "printed",
        "out",
    )
    feedback = command(
        "feedback",
        "Check exports and test a pairwise preference model.",
        "manifest",
        "out",
    )
    feedback.add_argument("files", nargs="*", type=Path)
    command(
        "fx-scout",
        "Find stable vowel sources and gaps for a written answer.",
        "brief",
        "session",
        "out",
    )
    compare = command(
        "fx-compare",
        "Check two aligned prints against released editions of the same work.",
        "before",
        "candidate",
        "out",
    )
    compare.add_argument("--reference", required=True, type=Path, action="append")
    command(
        "fx-shape",
        "Write editable bar-level kick, bass and backing moves.",
        "score",
        "brief",
        "out",
    )
    command(
        "fx-swap",
        "Change only the sample bank in a cue score.",
        "score",
        "bank",
        "replacement",
        "out",
    )
    command(
        "fx-fetch",
        "Download and verify the optional noncommercial AudioLDM model, about 1.7 GB.",
        "out",
    )
    generate = command(
        "fx-generate",
        "Build a sound bank from prompts, synthesis or cleared files.",
        "spec",
        "out",
    )
    generate.add_argument("--model", type=Path)
    for name, help_text, extra in [
        ("fx-plan", "Find vocal openings and plan transition cues.", []),
        (
            "fx-revise",
            "Review quiet cues, save a bounded revision and preserve the first plan.",
            ["score"],
        ),
        ("fx-print", "Print matched masters with editable effect returns.", ["score"]),
        (
            "fx-audit",
            "Reopen both prints and measure FX overlap and changes at arrivals.",
            ["printed"],
        ),
    ]:
        parser = command(name, help_text, "brief", "session", *extra, "out")
        parser.add_argument("--bank", type=Path, default=fx_score.STOCK)
        if name == "fx-plan":
            parser.add_argument(
                "--version",
                choices=("edit", "first", "other", "prior", "control", "custom"),
                default="edit",
            )
            parser.add_argument("--seed", type=int, default=401)
        if name == "fx-print":
            parser.add_argument("--print-stems", action="store_true")
            parser.add_argument(
                "--keep-rides",
                action="store_true",
                help="Leave earlier send automation in place when muting new returns",
            )
            parser.add_argument(
                "--mute", action="append", choices=fx_score.KINDS, default=[]
            )
    a = cli.parse_args()
    if a.action != "taste":
        a.out.parent.mkdir(parents=True, exist_ok=True)
    if a.action == "compose-audit":
        result = compose_audit.audit(a.brief, a.session, a.printed, a.out)
    elif a.action == "song-map":
        result = theme.inspect(a.brief, a.session, a.out, a.anchor)
    elif a.action == "compose":
        result = songwriting.write(
            a.brief, a.session, a.vocal_map, a.out, a.design, a.direction, a.kit
        )
    elif a.action == "direct":
        result = direction.direct(
            a.brief,
            a.session,
            a.vocal_map,
            a.stems,
            a.out,
            a.fx_score,
            a.intent,
            a.direction,
            a.strength,
            a.kit,
            a.bass_anchor,
        )
    elif a.action == "articulate":
        if a.out.exists():
            raise FileExistsError("Choose a new score path")
        doc = load(a.brief)
        chart = load(a.score)
        if chart["brief"] != digest(a.brief):
            raise ValueError("Use the matching clock")
        performance.validate(chart, doc)
        played = articulation.play(chart, doc["bars"], a.strength)
        performance.validate(played, doc)
        save(a.out, played)
        result = {"strength": a.strength, "events": len(played["events"])}
    elif a.action == "branches":
        result = branches.audit(a.brief, a.printed, a.out)
    elif a.action == "omit-reply":
        result = exposure.omission(a.brief, a.printed, a.out)
    elif a.action == "context":
        result = exposure.build(a.brief, a.prints, a.space, a.out, a.title)
    elif a.action == "memory":
        result = longform.audit(a.brief, a.printed, a.out, a.plan)
    elif a.action == "taste":
        audit = taste.replay(a.audit, a.print_dir)
        result = {
            k: audit[k]
            for k in ("decision", "selection", "listener_votes", "mode", "gaps")
        }
    elif a.action == "evolve":
        result = arc.run(
            a.brief,
            a.session,
            a.parent,
            a.models,
            a.out,
            a.aim,
            a.kit,
            a.fx_score,
            a.bank,
            a.previous,
            a.threads,
        )
    elif a.action == "listen":
        result = audition.run(
            a.brief,
            a.session,
            a.take,
            a.retain,
            a.models,
            a.out,
            a.aim,
            a.kit,
            a.revise,
            a.fx_score,
            a.bank,
            a.previous,
            a.threads,
        )
    elif a.action == "layer-plan":
        result = layers.plan(
            a.brief, a.session, a.printed, a.out, a.kit, a.protect_vocal
        )
    elif a.action == "layer-print":
        result = layers.render(
            a.brief,
            a.session,
            a.printed,
            a.score,
            a.out,
            a.kit,
            a.fx_score,
            a.bank,
            a.previous,
            a.mute,
            a.print_stems,
            a.controls,
            a.pack_stems,
        )
    elif a.action == "compose-print":
        result = performance.render(
            a.brief,
            a.session,
            a.score,
            a.out,
            a.fx_score,
            a.bank,
            a.previous,
            a.kit,
            a.print_stems,
            a.contrasts,
        )
    elif a.action == "fx-scout":
        result = phrase.scout(a.brief, a.session, a.out)
    elif a.action == "fx-compare":
        sys.path.insert(0, str(ROOT / "bench/effects"))
        from compare_prints import compare_prints

        result = compare_prints(a.before, a.candidate, a.reference, a.out)
    elif a.action == "fx-shape":
        result = dynamics.write(a.brief, a.score, a.out)
    elif a.action == "fx-swap":
        result = fx_score.swap(a.score, a.bank, a.replacement, a.out)
    elif a.action == "fx-fetch":
        result = foley.fetch_model(a.out)
    elif a.action == "fx-generate":
        result = foley.build(a.spec, a.out, a.model)
    elif a.action == "fx-plan":
        result = fx_score.plan(a.brief, a.session, a.out, a.bank, a.version, a.seed)
    elif a.action == "fx-revise":
        result = fx.revise(a.brief, a.session, a.score, a.out, a.bank)
    elif a.action == "fx-print":
        result = fx.render(
            a.brief,
            a.session,
            a.score,
            a.out,
            a.bank,
            a.mute,
            a.print_stems,
            a.keep_rides,
        )
    elif a.action == "fx-audit":
        result = fx_audit.audit(a.brief, a.session, a.printed, a.out, a.bank)
    elif a.action == "prepare":
        result = prepare(a)
    elif a.action == "analyze":
        p = analyze(a.stems, a.beats, a.bpm, a.origin, a.hook)
        save(a.out, p)
        result = {
            "clock": p["clock"],
            "hook_seconds": p["bars"][p["hook"]]["start"],
            "returns": p["returns"],
        }
    elif a.action == "index":
        hits = catalog(a.kit)
        save(a.out, hits)
        result = {"samples": len(hits)}
    elif a.action == "produce":
        result = batch(
            a.brief,
            a.stems,
            a.out,
            a.kit,
            a.full,
            a.print_stems,
            a.preference,
            a.custom,
        )
    elif a.action == "revise":
        result = revise(a.mix, a.reference, a.out)
    elif a.action == "review":
        result = inspect_session(a.brief, a.session, a.out)
    elif a.action == "midi":
        result = export(a.brief, a.session, a.version, a.out, a.fx_score, a.composition)
    elif a.action == "blind":
        if a.out.suffix != ".html":
            cli.error("Use an HTML output path")
        m = build(a.spec, a.out)
        result = {"study": m["study"], "pairs": len(m["pairs"])}
    else:
        result = aggregate(a.manifest, a.files, a.out)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
