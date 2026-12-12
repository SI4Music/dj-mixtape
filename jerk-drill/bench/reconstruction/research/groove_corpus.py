"""Fetch a performer-disjoint calibration subset using the official, aligned GMD audio."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import zipfile

import requests

ROOT = 'https://storage.googleapis.com/magentadata/datasets/groove/'
AUDIO = ROOT + 'groove-v1.0.0.zip'
MIDI = ROOT + 'groove-v1.0.0-midionly.zip'


class RemoteZip(io.RawIOBase):
    """Seekable HTTP range reader. Validate the selected byte range and snapshot."""
    def __init__(self, url):
        self.session = requests.Session()
        response = self.session.head(url, timeout=25)
        response.raise_for_status()
        self.length = int(response.headers['Content-Length'])
        self.url = url
        self.generation = response.headers['x-goog-generation']
        self.position = 0
        self.start = self.end = 0
        self.cache = b''

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=os.SEEK_SET):
        self.position = max(0, offset + (self.position if whence == os.SEEK_CUR else self.length if whence == os.SEEK_END else 0))
        return self.position

    def read(self, size=-1):
        a = self.position
        b = self.length if size < 0 else min(self.length, a+size)
        if a >= b:
            return b''
        if not self.start <= a < b <= self.end:
            end = min(self.length, max(b, a+512*1024))
            r = self.session.get(self.url, params={'generation':self.generation,'slice':f'{a}-{end-1}'},
                                 headers={'Range':f'bytes={a}-{end-1}','Accept-Encoding':'identity'},timeout=50)
            r.raise_for_status()
            if r.status_code != 206 or r.headers.get('Content-Range') != f'bytes {a}-{end-1}/{self.length}':
                raise IOError('Archive server returned a different byte range')
            self.cache = r.content
            self.start, self.end = a, end
        self.position = b
        return self.cache[a-self.start:b-self.start]


def fetch(out):
    out.mkdir(exist_ok=True,parents=True)
    mid = out/'groove-midi.zip'
    if not mid.is_file():
        remote = requests.get(MIDI,timeout=40)
        remote.raise_for_status()
        mid.write_bytes(remote.content)
    z = zipfile.ZipFile(mid)
    data = list(csv.DictReader(io.StringIO(z.read('groove/info.csv').decode())))
    remote = RemoteZip(AUDIO)
    audio = zipfile.ZipFile(remote)
    excluded=[]
    episodes=[]
    for number in range(1,11):
        eligible=[x for x in data if x['drummer']==f'drummer{number}' and x['beat_type']=='beat'
                  and x['time_signature']=='4-4' and 12 <= float(x['duration']) <= 65]
        empty=[x['id'] for x in eligible if audio.getinfo('groove/'+x['audio_filename']).file_size<=44]
        excluded.extend(empty)
        eligible=[x for x in eligible if x['id'] not in empty]
        eligible.sort(key=lambda x:hashlib.sha256(('drill-gmd-1:'+x['id']).encode()).hexdigest())
        for x in eligible[:4]:
            episodes.append({**x,'role':'training' if number<=5 else 'validation' if number<=7 else 'test'})
    with audio:
        for x in episodes:
            name=hashlib.sha256(x['id'].encode()).hexdigest()[:12]
            folder=out/name
            folder.mkdir(exist_ok=True)
            for archive,key,local in ((z,'midi_filename','events.mid'),(audio,'audio_filename','kit.wav')):
                path=folder/local
                entry='groove/'+x[key]
                if not path.is_file() or path.stat().st_size != archive.getinfo(entry).file_size:
                    payload=archive.read(entry)
                    tmp=path.with_suffix('.part');tmp.write_bytes(payload);tmp.replace(path)
                x[local+'_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
            x['local_id']=name
    (out/'manifest.json').write_text(json.dumps({'audio_url':AUDIO,'audio_generation':remote.generation,'midi_url':MIDI,'empty_audio_excluded':excluded,'episodes':episodes},indent=2))
    print(f'{len(episodes)} audio/MIDI pairs from {len(set(x["drummer"] for x in episodes))} performers',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    fetch(parser.parse_args().out)
