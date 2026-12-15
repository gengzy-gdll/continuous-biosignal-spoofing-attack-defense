# biosignal-auth-baseline

「连续认证攻防大作业」中 BioForge 伪造攻击复现的 baseline 实验仓库。

基于上游代码 [Ethos-lab/biosignal-auth-harmful](https://github.com/Ethos-lab/biosignal-auth-harmful)（BioForge 论文《Biosignal Authentication Considered Harmful Today》配套代码），在 Windows + NVIDIA RTX 4060 上完成环境搭建、数据准备、代码修复与攻击复现。

## 目录结构

```
├── code/biosignal-auth-harmful/   修复后的上游代码（PPG 认证器 CorNET + cycleGAN 伪造模型）
├── scripts/                       预处理、伪造生成、报告转换脚本
│   ├── preprocess_dalia.py        DALIA 预处理（pkl -> ecg.npy/ppg.npy）
│   ├── generate_spoofs.py         用训好的生成器把 ECG 翻译成伪造 PPG（支持 dalia/capno）
│   └── md_to_docx.py              Markdown 报告转 Word
├── docs/                          攻击复现报告（Markdown + Word）
└── README.md
```

## 实验结论（摘要）

在 PPG-DaLiA 与 CapnoBase 两个数据集上，修复代码 bug 后，cycleGAN 伪造 PPG 的接受率都**显著高于陌生人基线**：

| 数据集 | 真实自己 | 陌生人 | 伪造 | 攻击增量 |
|---|---|---|---|---|
| PPG-DaLiA（15 人） | 77.5% | 26.8% | 36.7% | +9.9pp（显著） |
| CapnoBase（42 人） | 95.0% | 5.6% | 20.6% | +15.0pp（显著） |

结论：攻击成立（伪造信号携带受害者身份），但强度未达到「以假乱真」。

详细结果与配置见 `docs/连续认证攻防大作业-攻击复现报告-最终版.md`（或 Word 版）。

## 对上游代码的修复（8 处）

| # | 位置 | 问题 | 修复 |
|---|---|---|---|
| 1 | `CorNet/datasets.py` | `get_data` 返回 4 元组，按 3 元组解包 | 改 4 元组 |
| 2 | `CorNet/eval.py` | PyTorch 2.6 `torch.load` 默认 `weights_only=True` 拒绝 numpy 标量 | 加 `weights_only=False` |
| 3 | `CorNet/eval.py` | 取样本少 `user_ixs` 索引层，取错样本 | 改 `dset.user_ixs[ix]` |
| 4 | `CorNet/datasets.py` | 心率 L1 项未归一化，主导身份 BCE | `hr/200` |
| 5 | `train_contrastive_cardiogan.py` | SupCon mask 被 `.sum(1)` 压成 [bsz] | 保留 [bsz,bsz] |
| 6 | `train_contrastive_cardiogan.py` | `con_loss(..., label_mask)` 位置参数被当成 labels | 改 `mask=label_mask` |
| 7 | `losses.py` | SupCon 缺 L2 归一化，特征发散→NaN | 加 `F.normalize` |
| 8 | `models/yhcardiogan.py` | 瓶颈 readout 每次前向新建随机层 | 注册为 `self.bottleneck_readout` |

> 注：本仓库代码已包含上述修复；如需看相对上游的 diff，可对照上游仓库逐文件比对。

## 环境与配置

- GPU：NVIDIA RTX 4060 Laptop 8GB；驱动 565.90；PyTorch 2.6.0+cu124
- Python 3.11.9，虚拟环境 `.venv`
- 关键依赖：scipy / pandas / neurokit2 / biosppy / mat73 / pyedflib / wfdb / scikit-learn / librosa / frechetdist / wandb
- 数据：PPG-DaLiA（UCI）、CapnoBase（Borealis DOI 10.5683/SP2/NLB8IT）

## 复现步骤（Windows + GPU）

```powershell
# 1. 建虚拟环境并装依赖
python -m venv .venv
.venv\Scripts\python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124
.venv\Scripts\python.exe -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple scipy pandas neurokit2 biosppy peakutils mat73 pyedflib wfdb scikit-learn librosa frechetdist wandb tqdm matplotlib
cd code\biosignal-auth-harmful\custom_datasets && ..\..\..\.venv\Scripts\python.exe -m pip install -e .

# 2. 准备数据（DALIA 与 CapnoBase），设置 ECG_DATA_ROOT（末尾斜杠不能省）
$env:ECG_DATA_ROOT = "D:/.../大作业/datasets/"

# 3. 训练 CorNET（认证器，含 HR 归一化）
cd code\biosignal-auth-harmful\authentication_systems\PPG\CorNet
..\..\..\..\..\..\.venv\Scripts\python.exe train.py --dataset dalia --save hrnorm --verbose

# 4. 训练 cycleGAN（伪造模型，含修复后的 SupCon）
cd code\biosignal-auth-harmful\model_training
..\..\..\.venv\Scripts\python.exe train_contrastive_cardiogan.py --dataset ecgppg_dalia --exp_name dalia_fix_z05_e25 --epochs 25 --zeta 0.5 --force

# 5. 生成伪造 PPG
..\..\..\.venv\Scripts\python.exe ..\..\scripts\generate_spoofs.py --dataset dalia --ckpt ckpts\ecgppg_dalia\dalia_fix_z05_e25\weights\netG_A2B.pth

# 6. 三对照评估（真实自己 / 陌生人 / 伪造）
cd ..\authentication_systems\PPG\CorNet
..\..\..\..\..\..\.venv\Scripts\python.exe eval.py --dataset dalia --models_dir saved_models/dalia/hrnorm/ --spoof_name original --num_matches 50
..\..\..\..\..\..\.venv\Scripts\python.exe eval.py --dataset dalia --models_dir saved_models/dalia/hrnorm/ --spoof_name original --baseline --num_matches 50
..\..\..\..\..\..\.venv\Scripts\python.exe eval.py --dataset dalia --models_dir saved_models/dalia/hrnorm/ --spoof_name my_cardiogan_contrastive --num_matches 50
```

> CapnoBase 的步骤同理，把 `dalia` 换成 `capno`、`ecgppg_dalia` 换成 `ecgppg_capno` 即可。

## 注意事项

- 数据与训练产物（`datasets/`、`.venv/`、`ckpts/`、`saved_models/`）不入库，需自行下载/生成。
- 本仓库为 baseline 实验分支；上游仓库版权与许可以原仓库为准。
