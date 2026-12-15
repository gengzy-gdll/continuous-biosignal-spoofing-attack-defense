"""
Preprocess PPG-DaLiA: extract ECG (chest RespiBAN, 700Hz) and PPG/BVP (wrist E4, 64Hz)
from each subject's synchronized pickle (S*.pkl) into ecg.npy / ppg.npy, matching the
format expected by custom_datasets.datasets._get_data_dalia (which does np.load(...).T).

Usage:
    python preprocess_dalia.py --src <dir with S1..S15> --dst <dir to write S1..S15/{ecg,ppg}.npy>
"""
import os
import glob
import pickle as pkl
import argparse

import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True, help='directory containing S1..S15 folders, each with S*.pkl')
    ap.add_argument('--dst', required=True, help='directory to write S*/ecg.npy and S*/ppg.npy')
    args = ap.parse_args()

    subjects = sorted(d for d in os.listdir(args.src)
                      if os.path.isdir(os.path.join(args.src, d)) and d.upper().startswith('S'))
    done = 0
    for s in subjects:
        sdir = os.path.join(args.src, s)
        pkls = sorted(glob.glob(os.path.join(sdir, '*.pkl')))
        if not pkls:
            print(f'[skip] {s}: no pkl found')
            continue
        pkl_path = pkls[0]
        with open(pkl_path, 'rb') as fp:
            data = pkl.load(fp, encoding='latin1')

        ecg = np.asarray(data['signal']['chest']['ECG'])   # (N,1) @700Hz
        ppg = np.asarray(data['signal']['wrist']['BVP'])   # (M,1) @64Hz

        dstdir = os.path.join(args.dst, s)
        os.makedirs(dstdir, exist_ok=True)
        np.save(os.path.join(dstdir, 'ecg.npy'), ecg)
        np.save(os.path.join(dstdir, 'ppg.npy'), ppg)
        done += 1
        print(f'[ok] {s}: ecg {ecg.shape} ppg {ppg.shape}')
    print(f'Done {done}/{len(subjects)}')


if __name__ == '__main__':
    main()
