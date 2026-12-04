# Kiến trúc Tối ưu Hóa Đa GPU (`gpu_profiles.py`)

Tài liệu này mô tả chi tiết cấu hình tối ưu theo từng kiến trúc phần cứng GPU trong mô-đun [`src/patient_risk/experiments/gpu_profiles.py`](../src/patient_risk/experiments/gpu_profiles.py), quy trình đo kiểm thực tế trên **NVIDIA GeForce RTX 5080** ([`scripts/benchmark_gpu_profiles.py`](../scripts/benchmark_gpu_profiles.py)), và đối chiếu thời gian thực nghiệm trên **Google Colab Tesla T4** vs **RTX 5080**.

---

## 1. Bảng Đặc tả Phần cứng & Hồ sơ Tối ưu theo Kiến trúc GPU

Mỗi kiến trúc GPU có tập lệnh Tensor Core, băng thông bộ nhớ, hỗ trợ `BF16`/`TF32`/`FlashAttention` và mức hao hụt VRAM của hệ điều hành (Windows WDDM ~`1.5–2.0 GiB` vs Linux headless ~`0.8 GiB`) hoàn toàn khác nhau. Do đó, `resolve_gpu_profile()` tự động đọc `compute_capability`, `total_memory`, `mem_get_info`, `is_bf16_supported(including_emulation=False)` và hệ điều hành để chọn đúng hồ sơ tối ưu:

| Kiến trúc / GPU | Compute Cap | VRAM / Bộ nhớ | BF16 Native | TF32 | SDPA / Attention | `tabicl` (`use_amp`, `use_fa3`, `kv_cache`, `batch_size` LOS/Readm) | `tabpfn` (`precision`, `memory_saving`, `ctx` LOS/Readm, `val_batch`) | `catboost` (`gpu_ram_part`, `border_count`, `pinned_mem`) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Blackwell RTX 5080** (`blackwell_16g_wddm`) | `sm_120` | 15.89 GiB GDDR7 (WDDM ~13.9 GiB khả dụng) | Có | Có | Flash + MemEfficient SDPA (**tắt FA3** — FA3 chỉ hỗ trợ `sm_90`) | `True`, `False`, `"repr"`, `2 / 1` (val `4096`) | `"bfloat16"`, `True`, `10k / 5k`, `2048 / 512` | `0.80`, `128`, `2gb` |
| **Blackwell ≥24 GB** (`blackwell_high_vram`) | `sm_120` / `sm_100` | ≥24 GiB GDDR7/HBM3e | Có | Có | Flash + MemEfficient SDPA (`use_fa3=False`) | `True`, `False`, `"repr"`, `4 / 2` (val `8192`) | `"bfloat16"`, `"auto"`, `10k / 10k`, `2048 / 1024` | `0.80` (Win) / `0.88` (Linux), `254`, `2gb` |
| **Hopper H100** (`hopper_h100_80g`) | `sm_90` | 80 GiB HBM3 | Có | Có | **FlashAttention-3 (`"auto"`)** + Flash/MemEff SDPA | `True`, `"auto"`, **`True`**, `8 / 4` (val `8192`) | `"auto"`, `False`, `10k / 10k`, `4096 / 2048` | `0.92`, `254`, `4gb` |
| **Ampere A100 80 GB** (`ampere_a100_80g`) | `sm_80` | 80 GiB HBM2e | Có | Có | Flash + MemEfficient SDPA (`use_fa3=False`) | `True`, `False`, **`True`**, `4 / 4` (val `8192`) | `"bfloat16"`, `False`, `10k / 10k`, `4096 / 2048` | `0.92`, `254`, `4gb` |
| **Ampere A100 40 GB** (`ampere_a100_40g`) | `sm_80` | 40 GiB HBM2e | Có | Có | Flash + MemEfficient SDPA (`use_fa3=False`) | `True`, `False`, `"repr"`, `4 / 2` (val `8192`) | `"bfloat16"`, `"auto"`, `10k / 10k`, `4096 / 1024` | `0.90`, `254`, `3gb` |
| **Ada Lovelace L4** (`ada_l4_24g`) | `sm_89` | 24 GiB GDDR6 | Có | Có | Flash + MemEfficient SDPA (`use_fa3=False`) | `True`, `False`, `"repr"`, `2 / 2` (val `4096`) | `"bfloat16"`, `"auto"`, `10k / 8k`, `2048 / 1024` | `0.88` (Linux) / `0.82` (Win), `254`, `2gb` |
| **Turing Tesla T4** (`turing_t4_16g`) | `sm_75` | 15–16 GiB GDDR6 | **Không** (FP16 only) | **Không** | **Tắt FlashAttn-2**, dùng MemEfficient SDPA (`xFormers/cutlass`) | `True` (FP16), `False`, `"repr"`, `1 / 1` (val `2048`) | `"autocast"`, `True`, `10k / 5k`, `2048 / 512` | `0.85` (Linux), `128`, `1gb` |
| **CPU Fallback** (`cpu_fallback`) | — | RAM hệ thống | Không | Không | Math SDPA | `False`, `False`, `"repr"`, `1 / 1` (val `512`) | `"float32"`, `True`, `1k / 1k`, `256 / 256` | `task_type="CPU"`, `thread_count=cpu_threads` |

### Lý do kỹ thuật của từng quyết định

1. **Blackwell (`sm_120`, RTX 5080) trên Windows WDDM:**
   - **Tắt `use_fa3`:** FlashAttention-3 được biên dịch chuyên biệt cho WGMMA/TMA của Hopper (`sm_90`); trên `sm_120`, PyTorch `2.11+cu128` cung cấp trực tiếp FlashAttention-2 và Memory-Efficient SDPA tối ưu cho Tensor Core thế hệ 5.
   - **Giữ `kv_cache="repr"` thay vì `True`:** Lưu trữ biểu diễn hàng thay vì toàn bộ ma trận K/V cho từng tầng attention giúp giảm >95% đỉnh VRAM khi ngữ cảnh đạt `63.724`–`65.290` hồ sơ.
   - **Bảo vệ VRAM cho TabPFN trên bài toán nhiều cột (41 đặc trưng Readmission):** Khi chạy mặc định `context=10.000, batch=2048` trên RTX 5080 16 GB WDDM, TabPFN tăng vọt tới `15.2 / 16.3 GiB` VRAM. Hạ xuống `context=5.000`, `val_batch=512`, `memory_saving_mode=True`, `inference_precision="bfloat16"` giữ đỉnh VRAM ổn định ở `~2.4 GiB` và chạy trơn tru 5/5 fold.
   - **Giới hạn `gpu_ram_part=0.80` cho CatBoost trên Windows:** Chừa ~`2.0 GiB` cho WDDM Desktop Window Manager nhằm tránh lỗi cấp phát đột ngột.

2. **Turing (`sm_75`, Google Colab Tesla T4):**
   - Không có phần cứng `BF16` native và không có `TF32`; kích hoạt `allow_tf32=False`, `amp_dtype="float16"`, `sdpa_flash=False`, `sdpa_mem_efficient=True`, `tabpfn_precision="autocast"` tránh lỗi kernel không tương thích hoặc fallback về FP32 chậm.

3. **Hopper H100 (`sm_90`) & Ampere A100 80 GB (`sm_80`):**
   - Bộ nhớ HBM `80 GiB` cho phép bật toàn phần `kv_cache=True`, `memory_saving_mode=False` cho TabPFN, `context=10.000` ngay cả ở không gian 41 đặc trưng, và chỉ bật `use_fa3="auto"` riêng cho Hopper `sm_90`.

4. **CatBoost `MultiQuantile` fallback an toàn:**
   - CatBoost hiện chưa hỗ trợ `Loss=MultiQuantile` với `SymmetricTree` trên backend CUDA. [`scripts/colab_ultra_benchmark.py`](../scripts/colab_ultra_benchmark.py) tự động bắt lỗi này và chuyển mượt sang CPU đa nhân (`~8.9s/fold`), giữ nguyên tính tái lập và kết quả 80% Conformalized Quantile Regression.

---

## 2. Kết quả Đo Kiểm Thực tế Baseline vs Tối ưu trên RTX 5080

Đo bằng [`scripts/benchmark_gpu_profiles.py`](../scripts/benchmark_gpu_profiles.py) trên đúng Fold 0 tập development đóng băng (`fd45891cfdd2`), có bước khởi động (warmup), đồng bộ `torch.cuda.synchronize()`, lặp **3 lần độc lập**, lưu dữ liệu gốc tại [`reports/extensions/colab_ultra/gpu_perf_benchmark.json`](../reports/extensions/colab_ultra/gpu_perf_benchmark.json).

- **Phần cứng đo thực tế:** `NVIDIA GeForce RTX 5080` (`sm_120`, `84 SMs`, `15.89 GiB` tổng VRAM / `14.63 GiB` khả dụng, Windows, CPU 24 luồng, PyTorch `2.11.0+cu128`).

### A. Suy luận TabICLv2 (Readmission, 12.000 hồ sơ ngữ cảnh → 2.048 hồ sơ kiểm định, 4 estimators)

| Cấu hình | Thời gian fit (s) | Trung vị suy luận (s) | Độ lệch chuẩn (s) | Thông lượng (hồ sơ/s) | Đỉnh VRAM (MiB) | Tăng tốc | Giảm VRAM | Early AP (`<30`) | Sai khác xác suất trung bình vs FP32 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Baseline chưa tối ưu** (`FP32`, tắt AMP/TF32/SDPA/KV-cache) | 0.563 | 5.338 | 0.0106 | 383.7 | **11,930.1** | 1.00× | — | 0.21657 | 0.00000 |
| **Tối ưu `blackwell_16g_wddm`** (`BF16 AMP`, `TF32`, Flash+MemEff SDPA, `kv_cache="repr"`) | 1.497 | **0.500** | 0.0059 | **4,095.5** | **494.1** | **10.68×** | **-95.9% (24.1×)** | 0.21624 | 0.00156 |

> **Nhận xét kỹ thuật:** Nếu chạy TabICLv2 ở cấu hình mặc định FP32 không dùng KV-cache trên RTX 5080, chỉ riêng ngữ cảnh `12.000` hồ sơ đã chiếm `11.65 GiB` VRAM — chắc chắn tràn VRAM (OOM) ở ngữ cảnh toàn phần `63.724` hồ sơ. Hồ sơ `blackwell_16g_wddm` giúp **tăng tốc suy luận 10.68×**, **cắt giảm 95.9% đỉnh VRAM** (từ `11.65 GiB` xuống `0.48 GiB`), trong khi sai khác xác suất trung bình so với FP32 chỉ là `0.00156` (Early AP giữ nguyên `0.21657` vs `0.21624`).

### B. Huấn luyện CatBoost Depth-7 (Readmission, 63.724 hồ sơ, 400 cây vs 1.200 cây)

| Cấu hình (400 cây, micro-benchmark 3 lần) | Trung vị (s) | Thông lượng (hồ sơ/s) | Early AP Fold 0 (`<30`) | Ghi chú đánh đổi thực tế |
| --- | ---: | ---: | ---: | --- |
| `catboost_cpu_multicore` (24 luồng CPU) | **2.298** | **27,727.4** | 0.24499 | Không tốn chi phí truyền PCIe + khởi tạo CUDA pool trên chu trình ngắn 400 cây |
| `catboost_gpu_default_b254` (RTX 5080, `border_count=254`) | 3.098 | 20,572.6 | **0.24784** | Early AP cao hơn `+0.00285` nhờ cơ chế lượng tử hóa/bootstrap GPU |
| `catboost_gpu_optimized_blackwell_16g_wddm` (`border_count=128`, `gpu_ram_part=0.80`) | 3.278 | 19,441.6 | **0.24784** | Bảo toàn cùng mức AP `0.24784` và chừa 20% VRAM an toàn cho WDDM |

- Ở quy mô huấn luyện toàn phần 5-fold **`1.200` cây** (`catboost_gpu_d7_1200`), RTX 5080 hoàn tất các fold ổn định trong **`8.91–9.24s/fold`** (sau bước khởi tạo CUDA lần đầu `20.47s`), nhanh hơn cấu hình CPU toàn phần và đạt Early AP cao hơn (`0.2370` vs `0.2350`).

### C. So sánh Đa GPU Thực nghiệm: Google Colab Tesla T4 vs Local RTX 5080

Dữ liệu từ nhật ký 5-fold [`reports/extensions/colab_ultra/cv_results_gpu.csv`](../reports/extensions/colab_ultra/cv_results_gpu.csv):

| Tác vụ & Mô hình | Phần cứng thực thi | Số đặc trưng | Ngữ cảnh / Fold | Thời gian / Fold |
| --- | --- | ---: | ---: | ---: |
| `los / tabicl_full_e8` | Google Colab Tesla T4 (`sm_75`, FP16) | 8 | 65,290 | `642.9–644.4s` (~10.7 phút) |
| `los / tabpfn_ctx10k_e8` | Google Colab Tesla T4 (`sm_75`, autocast) | 8 | 10,000 | `115.1–122.2s` (~1.9 phút) |
| `readmission / tabicl_full_e8` | Local RTX 5080 (`sm_120`, BF16 + TF32) | **41 (gấp 5×)** | 63,724 | **`82.5–98.4s`** (~1.4 phút — **nhanh gấp ~7.8× T4**) |
| `readmission / tabpfn_ctx10k_e8` | Local RTX 5080 (`sm_120`, BF16 + `memory_saving=True`) | 41 | 5,000 | `150.5–170.6s` (~2.4 GiB peak VRAM, 0 OOM) |
| `readmission / catboost_gpu_d7_1200` | Local RTX 5080 (`sm_120`, `gpu_ram_part=0.80`) | 41 (OHE) | 63,724 | `8.9–9.2s` (fold 1–4) |

---

## 3. Khả năng Tái lập và Kiểm thử

- **Kiểm thử đơn vị hồ sơ GPU:** `pytest tests/test_gpu_profiles.py` kiểm chứng cả 6 nhánh kiến trúc (`blackwell_16g_wddm`, `turing_t4_16g`, `ada_l4_24g`, `ampere_a100_40g`, `ampere_a100_80g`, `hopper_h100_80g`, `cpu_fallback`) cùng kiểm soát OOM cho TabPFN và FA3 guard.
- **Đóng gói chạy lại trên Google Colab:** [`scripts/build_colab_bundle.py`](../scripts/build_colab_bundle.py) tự động đóng gói `gpu_profiles.py` vào bundle để dù chạy trên T4, L4, A100 hay H100 trên Colab đều tự nhận diện và tối ưu không cần sửa mã.
- **Kết quả tổng hợp 5-fold:** Xem [`reports/extensions/colab_ultra/SUMMARY_REPORT.md`](../reports/extensions/colab_ultra/SUMMARY_REPORT.md).
