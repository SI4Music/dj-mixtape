# Drum library for noncommercial research

These 72 mono hits were generated with [sixf0ur's D1D-Turbo](https://huggingface.co/sixf0ur/D1D-Turbo/tree/71192682bafdaaa249c76a622f1729abef2a7eea), used under [Creative Commons Attribution-NonCommercial 4.0 International](https://creativecommons.org/licenses/by-nc/4.0/). Use this pack for noncommercial work only. The model weights are separate.

Reproduce with [kit_bank.py](../../bench/production_review/kit_bank.py). For index i from 0 to 23 the kick, snare and hi-hat use seeds 37100 + 3i, 37101 + 3i and 37102 + 3i respectively. After resampling to 44.1 kHz and peak normalization, these copies end 300 samples after the last amplitude above 0.002 or at the original end, whichever comes first. The stored format is 16-bit FLAC at 0.99 gain. See index.json for file hashes and measured descriptors.

Replace this directory via --kit with cleared sounds for a commercial project. Check the recording, performance, plugin and model rights separately.
