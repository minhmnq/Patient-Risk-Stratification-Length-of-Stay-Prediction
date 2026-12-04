from __future__ import annotations

from patient_risk.experiments.gpu_profiles import (
    HardwareSpec,
    catboost_gpu_kwargs,
    resolve_gpu_profile,
    tabicl_kwargs,
    tabpfn_kwargs,
)


def test_blackwell_rtx5080_windows_profile():
    spec = HardwareSpec("cuda", "NVIDIA GeForce RTX 5080", 12, 0, 15.89, 14.3, 84, True, "Windows", 24)
    profile = resolve_gpu_profile(spec)
    assert spec.architecture == "blackwell"
    assert profile.profile_id == "blackwell_16g_wddm"
    assert profile.allow_tf32 is True
    assert profile.amp_dtype == "bfloat16"
    assert profile.tabicl_use_fa3 is False
    assert profile.tabicl_kv_cache == "repr"
    assert profile.catboost_gpu_ram_part == 0.80
    assert profile.tabpfn_memory_saving is True

    cb = catboost_gpu_kwargs(profile, seed=42, depth=7)
    assert cb["task_type"] == "GPU"
    assert cb["gpu_ram_part"] == 0.80
    assert cb["border_count"] == 128

    pfn_opts, pfn_ctx, pfn_val = tabpfn_kwargs(profile, "readmission", 8, "ckpt.pt", 42)
    assert pfn_ctx == 5000
    assert pfn_val == 512
    assert pfn_opts["inference_precision"] == "bfloat16"


def test_turing_t4_colab_disables_bf16_tf32_and_flash():
    spec = HardwareSpec("cuda", "Tesla T4", 7, 5, 15.0, 14.5, 40, False, "Linux", 8)
    profile = resolve_gpu_profile(spec)
    assert spec.architecture == "turing"
    assert profile.profile_id == "turing_t4_16g"
    assert profile.allow_tf32 is False
    assert profile.amp_dtype == "float16"
    assert profile.sdpa_flash is False
    assert profile.sdpa_mem_efficient is True
    assert profile.tabicl_use_fa3 is False
    assert profile.tabicl_batch_size_low_dim == 1
    assert profile.tabpfn_precision == "autocast"


def test_ada_l4_24g_profile():
    spec = HardwareSpec("cuda", "NVIDIA L4", 8, 9, 22.5, 21.8, 58, True, "Linux", 12)
    profile = resolve_gpu_profile(spec)
    assert spec.architecture == "ada"
    assert profile.profile_id == "ada_l4_24g"
    assert profile.allow_tf32 is True
    assert profile.amp_dtype == "bfloat16"
    assert profile.catboost_border_count == 254
    assert profile.tabpfn_ctx_high_dim == 8000


def test_ampere_a100_40g_vs_80g_profiles():
    p40 = resolve_gpu_profile(HardwareSpec("cuda", "NVIDIA A100-SXM4-40GB", 8, 0, 39.6, 38.8, 108, True, "Linux", 12))
    p80 = resolve_gpu_profile(HardwareSpec("cuda", "NVIDIA A100-SXM4-80GB", 8, 0, 79.2, 78.4, 108, True, "Linux", 12))
    assert p40.profile_id == "ampere_a100_40g"
    assert p40.tabicl_kv_cache == "repr"
    assert p80.profile_id == "ampere_a100_80g"
    assert p80.tabicl_kv_cache is True
    assert p80.tabpfn_memory_saving is False
    assert p80.catboost_pinned_memory == "4gb"


def test_hopper_h100_enables_fa3_and_transformer_engine():
    spec = HardwareSpec("cuda", "NVIDIA H100 80GB HBM3", 9, 0, 79.6, 78.5, 132, True, "Linux", 24)
    profile = resolve_gpu_profile(spec)
    assert spec.architecture == "hopper"
    assert profile.profile_id == "hopper_h100_80g"
    assert profile.tabicl_use_fa3 == "auto"
    assert profile.tabicl_kv_cache is True
    assert profile.tabpfn_precision == "auto"
    icl_opts, val_rows = tabicl_kwargs(profile, "los", 8, "ckpt.pt", 42)
    assert icl_opts["batch_size"] == 8
    assert val_rows == 8192


def test_cpu_fallback_profile():
    spec = HardwareSpec("cpu", "x86_64", 0, 0, 0.0, 0.0, 0, False, "Windows", 8)
    profile = resolve_gpu_profile(spec)
    assert profile.profile_id == "cpu_fallback"
    assert profile.catboost_task_type == "CPU"
    assert profile.tabicl_use_amp is False
    assert profile.tabpfn_precision == "float32"
