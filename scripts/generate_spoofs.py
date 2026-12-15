"""
Generate spoofed PPG from ECG using the trained cycleGAN (netG_A2B = ECG->PPG).

For each subject of a given dataset (dalia or capno), loads the ECG, applies the
same preprocessing as the training dataset (resample orig->128, filter, zscore,
non-overlapping 4s windows, per-window min-max norm), runs it through netG_toB,
and saves the stitched full-length spoofed PPG to:

    <ECG_DATA_ROOT>/spoofed/my_cardiogan_contrastive/ecgppg_<dataset>/<S*>/ppg.npy

This matches what custom_datasets.datasets._get_data_cyclegan expects (1D npy,
128 Hz), so CorNET's eval.py --spoof_name my_cardiogan_contrastive can load it.

Usage (from anywhere, with the venv):
    $env:ECG_DATA_ROOT = "D:/.../大作业/datasets/"
    python scripts/generate_spoofs.py --dataset dalia --ckpt <netG_A2B.pth>
    python scripts/generate_spoofs.py --dataset capno --ckpt <netG_A2B.pth>
"""
import os
import sys
import argparse

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MT_DIR = os.path.join(ROOT, "code", "biosignal-auth-harmful", "model_training")

# model_training uses `from datasets.dataset_utils import ...` and `from models...`
sys.path.insert(0, MT_DIR)

from custom_datasets import datasets  # noqa: E402
from datasets.dataset_utils import (  # noqa: E402
    resample, filter_ecg, zscore, min_max_norm, sliding_window,
)
from models.yhcardiogan import Generator  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dataset', required=True, choices=['dalia', 'capno'])
    ap.add_argument('--ckpt', required=True, help='path to netG_A2B.pth (ECG->PPG generator)')
    ap.add_argument('--subjects', nargs='*', default=None,
                    help='subjects to generate (default: all)')
    ap.add_argument('--batch_size', type=int, default=128)
    args = ap.parse_args()

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    netG_toB = Generator(IN_CHANNELS=1, OUT_CHANNELS=1).to(device)
    netG_toB.load_state_dict(torch.load(args.ckpt, map_location=device))
    netG_toB.eval()
    print(f'Loaded netG_A2B from {args.ckpt} on {device}')

    base_path = datasets.get_base_path(args.dataset, spoof=True, spoof_name='my_cardiogan_contrastive')
    orig_fs = datasets.get_orig_fs(args.dataset, 'ecg')

    subjects = args.subjects or datasets.get_list_of_patients(args.dataset, split='all')
    for subject in subjects:
        # Full ECG (orig Hz), no time fraction slicing.
        pix, patient, sess, ecg = next(datasets.get_data(
            args.dataset, 'ecg', spoof=False, spoof_name=None,
            split='all', fraction_time=None, subject_ix=[subject]))

        ecg128 = resample(ecg, orig_fs=orig_fs, target_fs=128)      # (1, N128)
        ecg128 = filter_ecg(ecg128, 128)
        ecg128 = zscore(ecg128.copy())
        windows = sliding_window(ecg128, fs=128, window_len=4, overlap_len=0.0)  # (n,1,512)
        windows = min_max_norm(windows.copy())  # per-window [-1,1]

        chunks = []
        with torch.no_grad():
            for i in range(0, windows.shape[0], args.batch_size):
                w = torch.from_numpy(windows[i:i + args.batch_size]).float().to(device)
                w = w.unsqueeze(2)  # (b,1,1,512)
                fake = netG_toB(w)  # (b,1,1,512)
                fake = fake.squeeze(2).cpu().numpy()  # (b,1,512)
                chunks.append(fake)
        spoof_ppg = np.concatenate(chunks, axis=0).reshape(-1)  # (n*512,)

        outdir = os.path.join(base_path, patient)
        os.makedirs(outdir, exist_ok=True)
        outfn = os.path.join(outdir, 'ppg.npy')
        np.save(outfn, spoof_ppg)
        print(f'[ok] {patient}: spoofed ppg {spoof_ppg.shape} -> {outfn}')

    print('Done.')


if __name__ == '__main__':
    main()
