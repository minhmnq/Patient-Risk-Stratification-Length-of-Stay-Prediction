"""Hardware-aware GPU optimization profiles for Blackwell, Hopper, Ampere, Ada, Turing, and CPU.

Detects exact CUDA compute capability, VRAM capacity, OS/WDDM headroom, and native
BF16/TF32/FlashAttention-3 support to configure PyTorch, TabICLv2, TabPFN v2, and
CatBoost GPU safely without OOMs or suboptimal fallback kernels.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import os
import platform
from typing import Any


@dataclass(frozen=True)
class HardwareSpec:
    device: str  # "cuda" or "cpu"
    name: str
    compute_major: int
    compute_minor: int
    total_vram_gb: float
    free_vram_gb: float
    sm_count: int
    bf16_native: bool
    os_name: str
    cpu_threads: int

    @property
    def compute_cap(self) -> tuple[int, int]:
        return (self.compute_major, self.compute_minor)

    @property
    def architecture(self) -> str:
        if self.device != "cuda":
            return "cpu"
        cc = self.compute_cap
        if cc >= (12, 0) or cc == (10, 0):
            return "blackwell"
        if cc >= (9, 0):
            return "hopper"
        if cc == (8, 9):
            return "ada"
        if cc >= (8, 0):
            return "ampere"
        if cc >= (7, 5):
            return "turing"
        return "legacy_cuda"


@dataclass(frozen=True)
class GPUProfile:
    spec: HardwareSpec
    profile_id: str
    usable_vram_gb: float
    # PyTorch runtime knobs
    allow_tf32: bool
    matmul_precision: str  # "highest" | "high" | "medium"
    cudnn_benchmark: bool
    amp_dtype: str  # "bfloat16" | "float16" | "float32"
    sdpa_flash: bool
    sdpa_mem_efficient: bool
    # TabICLv2 knobs
    tabicl_use_amp: bool
    tabicl_use_fa3: Any  # False | "auto"
    tabicl_kv_cache: Any  # True | "repr"
    tabicl_batch_size_low_dim: int
    tabicl_batch_size_high_dim: int
    tabicl_val_batch_rows: int
    # TabPFN v2 knobs
    tabpfn_precision: str  # "auto" | "bfloat16" | "autocast" | "float32"
    tabpfn_memory_saving: Any  # True | False | "auto"
    tabpfn_ctx_low_dim: int
    tabpfn_ctx_high_dim: int
    tabpfn_val_batch_low_dim: int
    tabpfn_val_batch_high_dim: int
    # CatBoost GPU knobs
    catboost_task_type: str  # "GPU" | "CPU"
    catboost_gpu_ram_part: float
    catboost_border_count: int
    catboost_pinned_memory: str
    catboost_cat_storage: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def detect_hardware(device_index: int = 0) -> HardwareSpec:
    """Detect live local/Colab GPU & host specifications safely without requiring CUDA."""
    os_name = platform.system()
    cpu_threads = max(1, os.cpu_count() or 4)
    try:
        import torch

        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(device_index)
            total_gb = props.total_memory / (1024**3)
            try:
                free_bytes, _ = torch.cuda.mem_get_info(device_index)
                free_gb = free_bytes / (1024**3)
            except Exception:
                free_gb = total_gb * (0.85 if os_name == "Windows" else 0.94)
            try:
                bf16_native = bool(torch.cuda.is_bf16_supported(including_emulation=False))
            except TypeError:
                bf16_native = bool(props.major >= 8 and torch.cuda.is_bf16_supported())
            return HardwareSpec(
                device="cuda",
                name=props.name,
                compute_major=int(props.major),
                compute_minor=int(props.minor),
                total_vram_gb=round(total_gb, 2),
                free_vram_gb=round(free_gb, 2),
                sm_count=int(props.multi_processor_count),
                bf16_native=bf16_native,
                os_name=os_name,
                cpu_threads=cpu_threads,
            )
    except Exception:
        pass
    return HardwareSpec(
        device="cpu",
        name=platform.processor() or "CPU",
        compute_major=0,
        compute_minor=0,
        total_vram_gb=0.0,
        free_vram_gb=0.0,
        sm_count=0,
        bf16_native=False,
        os_name=os_name,
        cpu_threads=cpu_threads,
    )


def resolve_gpu_profile(spec: HardwareSpec | None = None) -> GPUProfile:
    """Select an architecture-specific optimization profile from measured hardware specs."""
    if spec is None:
        spec = detect_hardware()

    if spec.device != "cuda":
        return GPUProfile(
            spec=spec,
            profile_id="cpu_fallback",
            usable_vram_gb=0.0,
            allow_tf32=False,
            matmul_precision="highest",
            cudnn_benchmark=False,
            amp_dtype="float32",
            sdpa_flash=False,
            sdpa_mem_efficient=False,
            tabicl_use_amp=False,
            tabicl_use_fa3=False,
            tabicl_kv_cache="repr",
            tabicl_batch_size_low_dim=1,
            tabicl_batch_size_high_dim=1,
            tabicl_val_batch_rows=512,
            tabpfn_precision="float32",
            tabpfn_memory_saving=True,
            tabpfn_ctx_low_dim=1024,
            tabpfn_ctx_high_dim=1024,
            tabpfn_val_batch_low_dim=256,
            tabpfn_val_batch_high_dim=256,
            catboost_task_type="CPU",
            catboost_gpu_ram_part=0.0,
            catboost_border_count=254,
            catboost_pinned_memory="512mb",
            catboost_cat_storage="CpuPinnedMemory",
        )

    arch = spec.architecture
    # Account for Windows WDDM desktop compositor overhead (~1.5-2.0 GiB) vs headless Linux (~0.8 GiB)
    os_overhead = 2.0 if spec.os_name == "Windows" else 0.8
    usable = round(max(1.0, min(spec.free_vram_gb, spec.total_vram_gb - os_overhead)), 2)

    # Hopper H100 (sm_90, 80GB HBM3, FlashAttention-3 + Transformer Engine)
    if arch == "hopper" and spec.total_vram_gb >= 64.0:
        return GPUProfile(
            spec=spec,
            profile_id="hopper_h100_80g",
            usable_vram_gb=usable,
            allow_tf32=True,
            matmul_precision="high",
            cudnn_benchmark=True,
            amp_dtype="bfloat16",
            sdpa_flash=True,
            sdpa_mem_efficient=True,
            tabicl_use_amp=True,
            tabicl_use_fa3="auto",
            tabicl_kv_cache=True,
            tabicl_batch_size_low_dim=8,
            tabicl_batch_size_high_dim=4,
            tabicl_val_batch_rows=8192,
            tabpfn_precision="auto",
            tabpfn_memory_saving=False,
            tabpfn_ctx_low_dim=10000,
            tabpfn_ctx_high_dim=10000,
            tabpfn_val_batch_low_dim=4096,
            tabpfn_val_batch_high_dim=2048,
            catboost_task_type="GPU",
            catboost_gpu_ram_part=0.92,
            catboost_border_count=254,
            catboost_pinned_memory="4gb",
            catboost_cat_storage="GpuRam",
        )

    # Ampere A100 80GB (sm_80, HBM2e 2TB/s, BF16 + TF32)
    if arch == "ampere" and spec.total_vram_gb >= 64.0:
        return GPUProfile(
            spec=spec,
            profile_id="ampere_a100_80g",
            usable_vram_gb=usable,
            allow_tf32=True,
            matmul_precision="high",
            cudnn_benchmark=True,
            amp_dtype="bfloat16",
            sdpa_flash=True,
            sdpa_mem_efficient=True,
            tabicl_use_amp=True,
            tabicl_use_fa3=False,
            tabicl_kv_cache=True,
            tabicl_batch_size_low_dim=4,
            tabicl_batch_size_high_dim=4,
            tabicl_val_batch_rows=8192,
            tabpfn_precision="bfloat16",
            tabpfn_memory_saving=False,
            tabpfn_ctx_low_dim=10000,
            tabpfn_ctx_high_dim=10000,
            tabpfn_val_batch_low_dim=4096,
            tabpfn_val_batch_high_dim=2048,
            catboost_task_type="GPU",
            catboost_gpu_ram_part=0.92,
            catboost_border_count=254,
            catboost_pinned_memory="4gb",
            catboost_cat_storage="GpuRam",
        )

    # Ampere A100 40GB (sm_80, 40GB HBM2e, BF16 + TF32)
    if arch == "ampere" and spec.total_vram_gb >= 32.0:
        return GPUProfile(
            spec=spec,
            profile_id="ampere_a100_40g",
            usable_vram_gb=usable,
            allow_tf32=True,
            matmul_precision="high",
            cudnn_benchmark=True,
            amp_dtype="bfloat16",
            sdpa_flash=True,
            sdpa_mem_efficient=True,
            tabicl_use_amp=True,
            tabicl_use_fa3=False,
            tabicl_kv_cache="repr",
            tabicl_batch_size_low_dim=4,
            tabicl_batch_size_high_dim=2,
            tabicl_val_batch_rows=8192,
            tabpfn_precision="bfloat16",
            tabpfn_memory_saving="auto",
            tabpfn_ctx_low_dim=10000,
            tabpfn_ctx_high_dim=10000,
            tabpfn_val_batch_low_dim=4096,
            tabpfn_val_batch_high_dim=1024,
            catboost_task_type="GPU",
            catboost_gpu_ram_part=0.90,
            catboost_border_count=254,
            catboost_pinned_memory="3gb",
            catboost_cat_storage="GpuRam",
        )

    # Blackwell RTX 5080 / 5090 (sm_120, GDDR7, native BF16 + TF32, FA3 disabled)
    if arch == "blackwell":
        high_vram = spec.total_vram_gb >= 24.0
        return GPUProfile(
            spec=spec,
            profile_id="blackwell_high_vram" if high_vram else "blackwell_16g_wddm" if spec.os_name == "Windows" else "blackwell_16g_linux",
            usable_vram_gb=usable,
            allow_tf32=True,
            matmul_precision="high",
            cudnn_benchmark=True,
            amp_dtype="bfloat16" if spec.bf16_native else "float16",
            sdpa_flash=True,
            sdpa_mem_efficient=True,
            tabicl_use_amp=True,
            tabicl_use_fa3=False,  # FA3 targets Hopper sm_90; use PyTorch sm_120 Flash/MemEfficient SDPA
            tabicl_kv_cache="repr",
            tabicl_batch_size_low_dim=4 if high_vram else 2,
            tabicl_batch_size_high_dim=2 if high_vram else 1,
            tabicl_val_batch_rows=8192 if high_vram else 4096,
            tabpfn_precision="bfloat16" if spec.bf16_native else "autocast",
            tabpfn_memory_saving="auto" if high_vram else True,
            tabpfn_ctx_low_dim=10000,
            tabpfn_ctx_high_dim=10000 if high_vram else 5000,
            tabpfn_val_batch_low_dim=2048,
            tabpfn_val_batch_high_dim=1024 if high_vram else 512,
            catboost_task_type="GPU",
            catboost_gpu_ram_part=0.80 if spec.os_name == "Windows" else 0.88,
            catboost_border_count=254 if high_vram else 128,
            catboost_pinned_memory="2gb",
            catboost_cat_storage="GpuRam",
        )

    # Ada Lovelace L4 / RTX 40xx (sm_89, 24GB GDDR6, BF16 + TF32)
    if arch == "ada" and spec.total_vram_gb >= 20.0:
        return GPUProfile(
            spec=spec,
            profile_id="ada_l4_24g",
            usable_vram_gb=usable,
            allow_tf32=True,
            matmul_precision="high",
            cudnn_benchmark=True,
            amp_dtype="bfloat16" if spec.bf16_native else "float16",
            sdpa_flash=True,
            sdpa_mem_efficient=True,
            tabicl_use_amp=True,
            tabicl_use_fa3=False,
            tabicl_kv_cache="repr",
            tabicl_batch_size_low_dim=2,
            tabicl_batch_size_high_dim=2,
            tabicl_val_batch_rows=4096,
            tabpfn_precision="bfloat16" if spec.bf16_native else "autocast",
            tabpfn_memory_saving="auto",
            tabpfn_ctx_low_dim=10000,
            tabpfn_ctx_high_dim=8000,
            tabpfn_val_batch_low_dim=2048,
            tabpfn_val_batch_high_dim=1024,
            catboost_task_type="GPU",
            catboost_gpu_ram_part=0.88 if spec.os_name != "Windows" else 0.82,
            catboost_border_count=254,
            catboost_pinned_memory="2gb",
            catboost_cat_storage="GpuRam",
        )

    # Turing Tesla T4 (sm_75, 15-16GB GDDR6, FP16 Tensor Cores only — NO BF16/TF32/FlashAttn-2)
    return GPUProfile(
        spec=spec,
        profile_id="turing_t4_16g" if arch == "turing" else "cuda_midrange_16g",
        usable_vram_gb=usable,
        allow_tf32=bool(spec.compute_major >= 8),
        matmul_precision="high" if spec.compute_major >= 8 else "highest",
        cudnn_benchmark=True,
        amp_dtype="bfloat16" if spec.bf16_native else "float16",
        sdpa_flash=bool(spec.compute_major >= 8),
        sdpa_mem_efficient=True,
        tabicl_use_amp=True,
        tabicl_use_fa3=False,
        tabicl_kv_cache="repr",
        tabicl_batch_size_low_dim=1,
        tabicl_batch_size_high_dim=1,
        tabicl_val_batch_rows=2048 if arch == "turing" else 4096,
        tabpfn_precision="bfloat16" if spec.bf16_native else "autocast",
        tabpfn_memory_saving=True,
        tabpfn_ctx_low_dim=10000,
        tabpfn_ctx_high_dim=5000,
        tabpfn_val_batch_low_dim=2048,
        tabpfn_val_batch_high_dim=512,
        catboost_task_type="GPU",
        catboost_gpu_ram_part=0.85 if spec.os_name != "Windows" else 0.78,
        catboost_border_count=128,
        catboost_pinned_memory="1gb",
        catboost_cat_storage="GpuRam",
    )


def apply_pytorch_runtime(profile: GPUProfile) -> dict[str, Any]:
    """Apply architecture-specific PyTorch CUDA/cuDNN/TF32/SDPA knobs cleanly."""
    applied: dict[str, Any] = {"profile_id": profile.profile_id, "device": profile.spec.device}
    if profile.spec.device != "cuda":
        return applied
    import torch

    torch.backends.cuda.matmul.allow_tf32 = profile.allow_tf32
    torch.backends.cudnn.allow_tf32 = profile.allow_tf32
    torch.backends.cudnn.benchmark = profile.cudnn_benchmark
    if hasattr(torch, "set_float32_matmul_precision"):
        torch.set_float32_matmul_precision(profile.matmul_precision)
    if hasattr(torch.backends.cuda, "enable_flash_sdp"):
        torch.backends.cuda.enable_flash_sdp(profile.sdpa_flash)
    if hasattr(torch.backends.cuda, "enable_mem_efficient_sdp"):
        torch.backends.cuda.enable_mem_efficient_sdp(profile.sdpa_mem_efficient)
    applied.update({
        "allow_tf32": profile.allow_tf32,
        "matmul_precision": profile.matmul_precision,
        "cudnn_benchmark": profile.cudnn_benchmark,
        "amp_dtype": profile.amp_dtype,
        "sdpa_flash": profile.sdpa_flash,
        "sdpa_mem_efficient": profile.sdpa_mem_efficient,
    })
    return applied


def tabicl_kwargs(profile: GPUProfile, task: str, n_estimators: int, checkpoint_path: str, seed: int) -> tuple[dict[str, Any], int]:
    high_dim = task == "readmission"
    bs = profile.tabicl_batch_size_high_dim if high_dim else profile.tabicl_batch_size_low_dim
    opts = {
        "n_estimators": n_estimators,
        "device": profile.spec.device,
        "batch_size": bs,
        "kv_cache": profile.tabicl_kv_cache,
        "use_amp": profile.tabicl_use_amp,
        "use_fa3": profile.tabicl_use_fa3,
        "random_state": seed,
        "model_path": checkpoint_path,
        "allow_auto_download": False,
    }
    return opts, profile.tabicl_val_batch_rows


def tabpfn_kwargs(profile: GPUProfile, task: str, n_estimators: int, checkpoint_path: str, seed: int) -> tuple[dict[str, Any], int, int]:
    high_dim = task == "readmission"
    ctx = profile.tabpfn_ctx_high_dim if high_dim else profile.tabpfn_ctx_low_dim
    val_bs = profile.tabpfn_val_batch_high_dim if high_dim else profile.tabpfn_val_batch_low_dim
    opts = {
        "model_path": checkpoint_path,
        "device": profile.spec.device,
        "n_estimators": n_estimators,
        "random_state": seed,
        "ignore_pretraining_limits": True,
        "memory_saving_mode": profile.tabpfn_memory_saving,
        "inference_precision": profile.tabpfn_precision,
        "n_preprocessing_jobs": 1,
    }
    return opts, ctx, val_bs


def catboost_gpu_kwargs(profile: GPUProfile, seed: int, **overrides: Any) -> dict[str, Any]:
    opts: dict[str, Any] = {
        "random_seed": seed,
        "verbose": False,
        "allow_writing_files": False,
        "task_type": profile.catboost_task_type,
        "border_count": profile.catboost_border_count,
    }
    if profile.catboost_task_type == "GPU":
        opts.update({
            "gpu_ram_part": profile.catboost_gpu_ram_part,
            "pinned_memory_size": profile.catboost_pinned_memory,
            "gpu_cat_features_storage": profile.catboost_cat_storage,
        })
    else:
        opts["thread_count"] = profile.spec.cpu_threads
    opts.update(overrides)
    return opts
