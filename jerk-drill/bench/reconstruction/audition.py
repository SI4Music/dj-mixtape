"""Export same-timeline, loudness-matched MP3 comparisons and verify decoded levels."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
from render import measure


def slice_wav(path, start, length, output):
    subprocess.run(["ffmpeg","-v","error","-nostdin","-y","-ss",str(start),"-i",str(path),
                    "-t",str(length),"-vn","-c:a","pcm_f32le",str(output)],check=True)


def export_pair(sources, folder, bitrate, start=None, length=None):
    folder.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        src={}
        for name,path in sources.items():
            if start is None:src[name]=path
            else:
                src[name]=Path(tmp)/(name+".wav")
                slice_wav(path,start,length,src[name])
        initial={name:measure(path) for name,path in src.items()}
        goal=min([-16.5]+[v["lufs_i"]-v["true_peak_dbtp"]-1.9 for v in initial.values()])
        for _ in range(4):
            meters={}
            for name,path in src.items():
                gain=goal-initial[name]["lufs_i"]
                for _ in range(4):
                    out=folder/(name+".mp3")
                    cmd=["ffmpeg","-v","error","-nostdin","-y","-i",str(path),"-map","0:a:0","-map_metadata","-1",
                         "-af",f"volume={gain:.5f}dB","-c:a","libmp3lame","-b:a",bitrate,"-ar","44100",str(out)]
                    subprocess.run(cmd,check=True)
                    meters[name]=measure(out)
                    error=goal-meters[name]["lufs_i"]
                    if abs(error)<=.04:break
                    gain+=error
            spread=max(m["lufs_i"] for m in meters.values())-min(m["lufs_i"] for m in meters.values())
            peak=max(m["true_peak_dbtp"] for m in meters.values())
            if spread<=.2 and peak<=-1.2:return {"spread_lu":round(spread,3),"meters":meters}
            goal-=max(.3,peak+1.7)
    raise ValueError("MP3 auditions failed decoded loudness or true-peak checks")


def prepare_listening(folder,item,cue):
    score=json.loads((folder/"score.json").read_text())
    total=score["frames"]/score["sample_rate"]
    # A prior proposed lyric cue is only a listening location. The full reconstruction
    # and fidelity grading use the independently estimated map and the entire target.
    start=float(cue["reference_start_s"]) if cue else total*.37
    start=round(max(0,min(total-12,start)),3)
    length=min(total-start,12.)
    sources={"target":folder/"target/source.wav","reconstruction":folder/"render/reconstruction.wav"}
    dest=folder/"listening"
    suite={"case_id":item["case_id"],"song":item["song"],"artist":item["source_artist"],
           "original_url":item["original"]["page"],"release_url":item["release_url"],
           "target_edition":item["target"]["recording_title"],"target_media_url":item["target"]["page"],
           "duration_s":round(total,3),"cue_s":start,"excerpt_s":length,
           "excerpt":export_pair(sources,dest/"excerpt","160k",start,length),
           "full":export_pair(sources,dest/"full","192k")}
    return suite
