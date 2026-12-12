"""Regression cases for clock use, null trials, detector output and bass envelopes."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
import unittest
import numpy as np
import soundfile as sf
from audit import RECON
from drum_roles import proposal_grid,score_grid,detect
from transcribe import annotate_dynamics
from rebuild import stock_score, bass_track
from verify_arrangements import compare,verify


class Revision(unittest.TestCase):
    def test_clock(self):
        for bpm in (110,143,156):
            events={"kick":[],"snare":[],"hat":[]}
            for j in range(16):
                for name,slots in (("kick",[0,3,6]),("snare",[4,12]),("hat",[0,3,6,10,11,12,14])):
                    for k in slots:
                        events[name].append([(16*j+k)*15/bpm,1.])
            self.assertAlmostEqual(proposal_grid(events)["bpm"],bpm,places=1)
            with TemporaryDirectory() as folder:
                review=Path(folder)/"grid.json"
                review.write_text(json.dumps(dict(bpm=bpm,downbeat_s=.35)))
                grid=score_grid(events,review)
            score=dict(schema=2,frames=44100*18,rhythm_grid=grid,bass_notes=[],drums=events)
            result=stock_score(score)[0]["kick"]
            self.assertAlmostEqual(result[0][0],.35)
            self.assertTrue(any(abs(t-.35-4*240/bpm)<1e-6 for t,v in result))
            score["rhythm_grid"]=None
            self.assertEqual(stock_score(score)[0],events)
            score["schema"]=1
            self.assertAlmostEqual(stock_score(score)[0]["kick"][0][0],0.)

    def test_identity(self):
        with TemporaryDirectory() as tmp:
            a,b,c=[Path(tmp)/(n+".wav") for n in ("a","b","c")]
            for path,level,freq in ((a,1,78),(b,.2,78),(c,1,83)):
                data=level*np.sin(np.arange(44100)*freq*2*np.pi/44100)
                sf.write(path,data,44100,subtype="FLOAT")
            self.assertFalse(verify({"kick":(a,b)},(a,a),0,1)["valid_rhythm_contrast"])
            self.assertTrue(verify({"kick":(a,c)},(a,a),0,1)["valid_rhythm_contrast"])
            self.assertFalse(verify({"kick":(a,c)},(a,b),0,1)["valid_rhythm_contrast"])
            with self.assertRaises(ValueError):
                compare(a,b,.45,1.1)

    def test_contour(self):
        t=np.arange(44100)/44100
        audio=np.sin(2*np.pi*50*t)*np.exp(-4*t)
        note=dict(at=0,length=1.,velocity=1.,pitches=[[0.,31.]])
        flat=bass_track(len(t),[note])
        annotate_dynamics(np.column_stack([audio,audio]),[note])
        shaped=bass_track(len(t),[note])
        self.assertLess(np.std(shaped[-6000:]),.45*np.std(flat[-6000:]))
        self.assertGreater(np.std(shaped[:6000]),np.std(flat[:6000]))

    def test_silent(self):
        self.assertTrue(all(not hits for hits in detect(np.zeros((44100,2),"f")).values()))
        self.assertIsNone(proposal_grid({"kick":[],"snare":[],"hat":[]}))


if __name__=="__main__":
    unittest.main()
