# Báo cáo Thực nghiệm Google Colab Ultra GPU (5-Fold Development CV)

- **Phạm vi:** Development only trên đúng 5 fold bệnh nhân đóng băng của `fd45891cfdd2` (79.655 lượt tái nhập viện, 81.613 lượt LOS). **Không dùng tập test gốc để chọn hoặc hiệu chỉnh mô hình.**
- **GPU/Device:** `Google Colab Tesla T4 High-RAM (20/20 fold LOS) & NVIDIA GeForce RTX 5080 sm_120 (25/25 fold Readmission + GPU benchmark + Stages 2–5)`

## 1. Tổng hợp kết quả 5-Fold CV đầy đủ

| task | model | macro_f1_mean | macro_f1_std | early_ap_mean | early_recall_oof | early_precision_oof | mae_mean | mae_std | rmse_mean |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| readmission | catboost_cpu_deployed | 0.4505 | 0.0055 | 0.2350 | 0.4133 | 0.2130 | — | — | — |
| readmission | catboost_gpu_d7_1200 | 0.4540 | 0.0035 | 0.2370 | 0.3992 | 0.2157 | — | — | — |
| readmission | dummy_prior | 0.2300 | 0.0000 | 0.1152 | 0.0000 | 0.0000 | — | — | — |
| readmission | lgbm_full | 0.4521 | 0.0060 | 0.2284 | 0.3683 | 0.2135 | — | — | — |
| readmission | nested_ensemble | 0.4647 | 0.0064 | 0.2373 | 0.3138 | 0.2451 | — | — | — |
| readmission | rf_balanced_base | 0.4334 | 0.0060 | 0.2181 | 0.4578 | 0.1965 | — | — | — |
| readmission | tabicl_full_e8 | 0.3971 | 0.0039 | 0.2301 | 0.0196 | 0.5405 | — | — | — |
| readmission | tabicl_full_e8_prior_adj | 0.4637 | 0.0050 | 0.2308 | 0.2590 | 0.2570 | — | — | — |
| readmission | tabicl_topics_e8 | 0.3928 | 0.0059 | 0.2257 | 0.0141 | 0.5160 | — | — | — |
| readmission | tabicl_topics_e8_prior_adj | 0.4589 | 0.0062 | 0.2263 | 0.2649 | 0.2428 | — | — | — |
| readmission | tabpfn_ctx10k_e8 | 0.3731 | 0.0119 | 0.1867 | 0.0081 | 0.1873 | — | — | — |
| readmission | tabpfn_ctx10k_e8_prior_adj | 0.3864 | 0.0302 | 0.1849 | 0.1830 | 0.1380 | — | — | — |
| los | catboost_cpu_deployed | — | — | — | — | — | 2.2009 | 0.0100 | 3.0200 |
| los | catboost_gpu_multiq | — | — | — | — | — | 2.2042 | 0.0118 | 3.0336 |
| los | dummy_median | — | — | — | — | — | 2.2610 | 0.0125 | 3.0156 |
| los | lgbm_full | — | — | — | — | — | 2.2032 | 0.0108 | 3.0283 |
| los | nested_ensemble | — | — | — | — | — | 2.2008 | 0.0100 | 3.0214 |
| los | tabicl_full_e8 | — | — | — | — | — | 2.2082 | 0.0101 | 3.0162 |
| los | tabpfn_ctx10k_e8 | — | — | — | — | — | 2.2295 | 0.0205 | 3.0131 |

## 2. Hiệu chỉnh xác suất & Recall@Top-K% (<30)

| model | calibration | early_ap | brier_score | ece_10bin | recall_top5pct | precision_top5pct | lift_top5pct | recall_top10pct | precision_top10pct | lift_top10pct | recall_top15pct | precision_top15pct | lift_top15pct | recall_top20pct | precision_top20pct | lift_top20pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| catboost_cpu_deployed | raw | 0.2342 | 0.1343 | 0.1872 | 0.1454 | 0.3349 | 2.9077 | 0.2416 | 0.2783 | 2.4162 | 0.3198 | 0.2456 | 2.1319 | 0.3939 | 0.2269 | 1.9695 |
| catboost_cpu_deployed | nested_platt | 0.2340 | 0.0967 | 0.0033 | 0.1465 | 0.3374 | 2.9295 | 0.2420 | 0.2787 | 2.4195 | 0.3196 | 0.2454 | 2.1305 | 0.3939 | 0.2269 | 1.9695 |
| catboost_cpu_deployed | nested_isotonic | 0.2302 | 0.0967 | 0.0014 | 0.1465 | 0.3374 | 2.9295 | 0.2404 | 0.2769 | 2.4042 | 0.3209 | 0.2464 | 2.1392 | 0.3938 | 0.2268 | 1.9689 |
| catboost_gpu_d7_1200 | raw | 0.2363 | 0.1324 | 0.1807 | 0.1481 | 0.3412 | 2.9622 | 0.2413 | 0.2779 | 2.4129 | 0.3207 | 0.2462 | 2.1377 | 0.3908 | 0.2251 | 1.9542 |
| catboost_gpu_d7_1200 | nested_platt | 0.2361 | 0.0966 | 0.0037 | 0.1482 | 0.3415 | 2.9644 | 0.2407 | 0.2772 | 2.4064 | 0.3209 | 0.2464 | 2.1392 | 0.3900 | 0.2246 | 1.9499 |
| catboost_gpu_d7_1200 | nested_isotonic | 0.2316 | 0.0967 | 0.0005 | 0.1476 | 0.3399 | 2.9513 | 0.2408 | 0.2773 | 2.4075 | 0.3188 | 0.2448 | 2.1254 | 0.3913 | 0.2253 | 1.9564 |
| dummy_prior | raw | 0.1152 | 0.1019 | 0.0000 | 0.0507 | 0.1167 | 1.0136 | 0.0983 | 0.1132 | 0.9830 | 0.1481 | 0.1137 | 0.9875 | 0.2044 | 0.1177 | 1.0218 |
| dummy_prior | nested_platt | 0.1152 | 0.1019 | 0.0001 | 0.0513 | 0.1183 | 1.0266 | 0.1072 | 0.1235 | 1.0724 | 0.1518 | 0.1166 | 1.0122 | 0.2049 | 0.1180 | 1.0245 |
| dummy_prior | nested_isotonic | 0.1152 | 0.1019 | 0.0000 | 0.0507 | 0.1167 | 1.0136 | 0.0983 | 0.1132 | 0.9830 | 0.1481 | 0.1137 | 0.9875 | 0.2044 | 0.1177 | 1.0218 |
| lgbm_full | raw | 0.2277 | 0.1300 | 0.1680 | 0.1468 | 0.3382 | 2.9361 | 0.2320 | 0.2673 | 2.3203 | 0.3116 | 0.2393 | 2.0774 | 0.3803 | 0.2190 | 1.9014 |
| lgbm_full | nested_platt | 0.2275 | 0.0971 | 0.0023 | 0.1468 | 0.3382 | 2.9361 | 0.2318 | 0.2670 | 2.3181 | 0.3118 | 0.2395 | 2.0789 | 0.3803 | 0.2190 | 1.9014 |
| lgbm_full | nested_isotonic | 0.2245 | 0.0971 | 0.0014 | 0.1456 | 0.3354 | 2.9121 | 0.2299 | 0.2648 | 2.2985 | 0.3111 | 0.2389 | 2.0738 | 0.3791 | 0.2183 | 1.8954 |
| rf_balanced_base | raw | 0.2171 | 0.1375 | 0.1987 | 0.1317 | 0.3033 | 2.6331 | 0.2217 | 0.2553 | 2.2168 | 0.3026 | 0.2323 | 2.0171 | 0.3767 | 0.2169 | 1.8834 |
| rf_balanced_base | nested_platt | 0.2169 | 0.0976 | 0.0023 | 0.1299 | 0.2993 | 2.5982 | 0.2215 | 0.2551 | 2.2146 | 0.3018 | 0.2318 | 2.0120 | 0.3762 | 0.2167 | 1.8812 |
| rf_balanced_base | nested_isotonic | 0.2134 | 0.0976 | 0.0014 | 0.1292 | 0.2975 | 2.5829 | 0.2207 | 0.2542 | 2.2069 | 0.3008 | 0.2310 | 2.0055 | 0.3760 | 0.2166 | 1.8801 |
| tabicl_full_e8 | raw | 0.2298 | 0.0971 | 0.0111 | 0.1433 | 0.3302 | 2.8663 | 0.2359 | 0.2717 | 2.3584 | 0.3154 | 0.2422 | 2.1029 | 0.3893 | 0.2242 | 1.9466 |
| tabicl_full_e8 | nested_platt | 0.2296 | 0.0973 | 0.0115 | 0.1438 | 0.3312 | 2.8750 | 0.2356 | 0.2714 | 2.3563 | 0.3160 | 0.2426 | 2.1065 | 0.3893 | 0.2242 | 1.9466 |
| tabicl_full_e8 | nested_isotonic | 0.2262 | 0.0970 | 0.0010 | 0.1411 | 0.3251 | 2.8227 | 0.2334 | 0.2688 | 2.3334 | 0.3155 | 0.2423 | 2.1036 | 0.3868 | 0.2228 | 1.9341 |
| tabicl_topics_e8 | raw | 0.2251 | 0.0973 | 0.0093 | 0.1387 | 0.3196 | 2.7748 | 0.2336 | 0.2690 | 2.3355 | 0.3093 | 0.2375 | 2.0622 | 0.3804 | 0.2191 | 1.9019 |
| tabicl_topics_e8 | nested_platt | 0.2249 | 0.0975 | 0.0118 | 0.1394 | 0.3211 | 2.7878 | 0.2327 | 0.2680 | 2.3268 | 0.3094 | 0.2376 | 2.0629 | 0.3799 | 0.2188 | 1.8997 |
| tabicl_topics_e8 | nested_isotonic | 0.2205 | 0.0973 | 0.0010 | 0.1378 | 0.3173 | 2.7551 | 0.2329 | 0.2683 | 2.3290 | 0.3104 | 0.2384 | 2.0694 | 0.3792 | 0.2184 | 1.8959 |
| tabpfn_ctx10k_e8 | raw | 0.1594 | 0.1028 | 0.0194 | 0.0797 | 0.1835 | 1.5934 | 0.1407 | 0.1621 | 1.4070 | 0.2202 | 0.1691 | 1.4678 | 0.2846 | 0.1639 | 1.4229 |
| tabpfn_ctx10k_e8 | nested_platt | 0.1517 | 0.1047 | 0.0362 | 0.0687 | 0.1582 | 1.3732 | 0.1280 | 0.1474 | 1.2795 | 0.2118 | 0.1626 | 1.4118 | 0.2804 | 0.1615 | 1.4022 |
| tabpfn_ctx10k_e8 | nested_isotonic | 0.1466 | 0.1049 | 0.0232 | 0.0705 | 0.1624 | 1.4103 | 0.1224 | 0.1410 | 1.2239 | 0.1851 | 0.1421 | 1.2338 | 0.2613 | 0.1505 | 1.3063 |

## 3. Tổ hợp đa mô hình (Nested 5-Fold Ensemble)

| task | ensemble_members | macro_f1_mean | macro_f1_std | early_ap_mean | early_ap_std | early_recall_oof | early_precision_oof | brier_isotonic | mean_weights | mae_mean | mae_std | rmse_mean | rmse_std |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| readmission | catboost_cpu_deployed+catboost_gpu_d7_1200+lgbm_full+tabicl_full_e8_prior_adj+tabicl_topics_e8_prior_adj+tabpfn_ctx10k_e8_prior_adj | 0.4647 | 0.0064 | 0.2373 | 0.0108 | 0.3138 | 0.2451 | 0.1227 | {"catboost_cpu_deployed": 0.0, "catboost_gpu_d7_1200": 0.4, "lgbm_full": 0.0, "tabicl_full_e8_prior_adj": 0.6, "tabicl_topics_e8_prior_adj": 0.0, "tabpfn_ctx10k_e8_prior_adj": 0.0} | — | — | — | — |
| los | catboost_cpu_deployed+catboost_gpu_multiq+lgbm_full+tabicl_full_e8+tabpfn_ctx10k_e8 | — | — | — | — | — | — | — | {"catboost_cpu_deployed": 0.68, "catboost_gpu_multiq": 0.12, "lgbm_full": 0.2, "tabicl_full_e8": 0.0, "tabpfn_ctx10k_e8": 0.0} | 2.2008 | 0.0100 | 3.0214 | 0.0165 |

## 4. Khoảng dự báo 80% Conformal Quantile cho LOS

| model | interval_method | los_group | n | median_mae | empirical_coverage | mean_interval_width_days |
| --- | --- | --- | --- | --- | --- | --- |
| catboost_gpu_multiq | raw_quantile_80 | ALL | 81613 | 2.2042 | 0.7613 | 7.2746 |
| catboost_gpu_multiq | raw_quantile_80 | 1-3 | 39416 | 1.4904 | 0.7201 | 7.1590 |
| catboost_gpu_multiq | raw_quantile_80 | 4-7 | 29976 | 1.5158 | 0.9928 | 7.3281 |
| catboost_gpu_multiq | raw_quantile_80 | 8-14 | 12221 | 6.1950 | 0.3267 | 7.5163 |
| catboost_gpu_multiq | conformal_cqr_80 | ALL | 81613 | 2.2042 | 0.8300 | 7.2746 |
| catboost_gpu_multiq | conformal_cqr_80 | 1-3 | 39416 | 1.4904 | 0.8610 | 7.1590 |
| catboost_gpu_multiq | conformal_cqr_80 | 4-7 | 29976 | 1.5158 | 0.9928 | 7.3281 |
| catboost_gpu_multiq | conformal_cqr_80 | 8-14 | 12221 | 6.1950 | 0.3303 | 7.5163 |
| tabicl_full_e8 | raw_quantile_80 | ALL | 81613 | 2.2082 | 0.7805 | 7.3102 |
| tabicl_full_e8 | raw_quantile_80 | 1-3 | 39416 | 1.5167 | 0.7499 | 7.1829 |
| tabicl_full_e8 | raw_quantile_80 | 4-7 | 29976 | 1.5086 | 0.9964 | 7.3703 |
| tabicl_full_e8 | raw_quantile_80 | 8-14 | 12221 | 6.1541 | 0.3496 | 7.5738 |
| tabicl_full_e8 | conformal_cqr_80 | ALL | 81613 | 2.2082 | 0.8002 | 7.3983 |
| tabicl_full_e8 | conformal_cqr_80 | 1-3 | 39416 | 1.5167 | 0.7870 | 7.2696 |
| tabicl_full_e8 | conformal_cqr_80 | 4-7 | 29976 | 1.5086 | 0.9968 | 7.4593 |
| tabicl_full_e8 | conformal_cqr_80 | 8-14 | 12221 | 6.1541 | 0.3604 | 7.6640 |

## 4B. Mondrian Conformal 80% theo tầng dự báo LOS (<3.3, 3.3–4.1, >4.1 ngày)

| model | method | slice_type | slice | n | empirical_coverage | mean_width_days |
| --- | --- | --- | --- | --- | --- | --- |
| hgb_extension_489de08c27f3 | global_conformal_80 | overall | ALL | 81613 | 0.8233 | 6.9967 |
| hgb_extension_489de08c27f3 | global_conformal_80 | pred_stratum | short_lt3_3 | 30537 | 0.9018 | 6.9905 |
| hgb_extension_489de08c27f3 | global_conformal_80 | pred_stratum | standard_3_3_to_4_1 | 49927 | 0.7797 | 7.0005 |
| hgb_extension_489de08c27f3 | global_conformal_80 | pred_stratum | elevated_gt4_1 | 1149 | 0.6301 | 7.0005 |
| hgb_extension_489de08c27f3 | mondrian_conformal_80 | overall | ALL | 81613 | 0.8431 | 7.5893 |
| hgb_extension_489de08c27f3 | mondrian_conformal_80 | pred_stratum | short_lt3_3 | 30537 | 0.9018 | 6.9901 |
| hgb_extension_489de08c27f3 | mondrian_conformal_80 | pred_stratum | standard_3_3_to_4_1 | 49927 | 0.8083 | 7.9069 |
| hgb_extension_489de08c27f3 | mondrian_conformal_80 | pred_stratum | elevated_gt4_1 | 1149 | 0.7972 | 9.7176 |
| catboost_cpu_deployed | global_conformal_80 | overall | ALL | 81613 | 0.7997 | 7.1227 |
| catboost_cpu_deployed | global_conformal_80 | pred_stratum | short_lt3_3 | 26978 | 0.8874 | 7.0038 |
| catboost_cpu_deployed | global_conformal_80 | pred_stratum | standard_3_3_to_4_1 | 44562 | 0.7751 | 7.1815 |
| catboost_cpu_deployed | global_conformal_80 | pred_stratum | elevated_gt4_1 | 10073 | 0.6739 | 7.1809 |
| catboost_cpu_deployed | mondrian_conformal_80 | overall | ALL | 81613 | 0.7999 | 7.4499 |
| catboost_cpu_deployed | mondrian_conformal_80 | pred_stratum | short_lt3_3 | 26978 | 0.7996 | 6.7859 |
| catboost_cpu_deployed | mondrian_conformal_80 | pred_stratum | standard_3_3_to_4_1 | 44562 | 0.8001 | 7.5429 |
| catboost_cpu_deployed | mondrian_conformal_80 | pred_stratum | elevated_gt4_1 | 10073 | 0.7999 | 8.8172 |
| lgbm_full | global_conformal_80 | overall | ALL | 81613 | 0.8001 | 7.0672 |
| lgbm_full | global_conformal_80 | pred_stratum | short_lt3_3 | 29722 | 0.8853 | 6.9747 |
| lgbm_full | global_conformal_80 | pred_stratum | standard_3_3_to_4_1 | 41869 | 0.7761 | 7.1202 |
| lgbm_full | global_conformal_80 | pred_stratum | elevated_gt4_1 | 10022 | 0.6476 | 7.1200 |
| lgbm_full | mondrian_conformal_80 | overall | ALL | 81613 | 0.8007 | 7.4210 |
| lgbm_full | mondrian_conformal_80 | pred_stratum | short_lt3_3 | 29722 | 0.8017 | 6.8682 |
| lgbm_full | mondrian_conformal_80 | pred_stratum | standard_3_3_to_4_1 | 41869 | 0.8003 | 7.5138 |
| lgbm_full | mondrian_conformal_80 | pred_stratum | elevated_gt4_1 | 10022 | 0.7994 | 8.6728 |
| catboost_gpu_multiq | global_cqr_80 | overall | ALL | 81613 | 0.8300 | 7.2746 |
| catboost_gpu_multiq | global_cqr_80 | pred_stratum | short_lt3_3 | 30144 | 0.8806 | 6.6562 |
| catboost_gpu_multiq | global_cqr_80 | pred_stratum | standard_3_3_to_4_1 | 42156 | 0.8054 | 7.4706 |
| catboost_gpu_multiq | global_cqr_80 | pred_stratum | elevated_gt4_1 | 9313 | 0.7771 | 8.3891 |
| catboost_gpu_multiq | mondrian_cqr_80 | overall | ALL | 81613 | 0.8326 | 7.2959 |
| catboost_gpu_multiq | mondrian_cqr_80 | pred_stratum | short_lt3_3 | 30144 | 0.8806 | 6.6562 |
| catboost_gpu_multiq | mondrian_cqr_80 | pred_stratum | standard_3_3_to_4_1 | 42156 | 0.8054 | 7.4706 |
| catboost_gpu_multiq | mondrian_cqr_80 | pred_stratum | elevated_gt4_1 | 9313 | 0.8006 | 8.5758 |
| tabicl_full_e8 | global_cqr_80 | overall | ALL | 81613 | 0.8002 | 7.3983 |
| tabicl_full_e8 | global_cqr_80 | pred_stratum | short_lt3_3 | 23396 | 0.8340 | 6.5675 |
| tabicl_full_e8 | global_cqr_80 | pred_stratum | standard_3_3_to_4_1 | 41929 | 0.7772 | 7.5111 |
| tabicl_full_e8 | global_cqr_80 | pred_stratum | elevated_gt4_1 | 16288 | 0.8107 | 8.3015 |
| tabicl_full_e8 | mondrian_cqr_80 | overall | ALL | 81613 | 0.8004 | 7.4259 |
| tabicl_full_e8 | mondrian_cqr_80 | pred_stratum | short_lt3_3 | 23396 | 0.8002 | 6.5211 |
| tabicl_full_e8 | mondrian_cqr_80 | pred_stratum | standard_3_3_to_4_1 | 41929 | 0.8005 | 7.7149 |
| tabicl_full_e8 | mondrian_cqr_80 | pred_stratum | elevated_gt4_1 | 16288 | 0.8002 | 7.9820 |

## 5. Ablation nhãn cụm trong fold (Đặc tả Mục 5.4)

| fold | variant | macro_f1 | early_ap | early_prevalence |
| --- | --- | --- | --- | --- |
| 0 | without_cluster | 0.4397 | 0.2234 | 0.1152 |
| 0 | with_infold_cluster_k3 | 0.4414 | 0.2243 | 0.1152 |
| 1 | without_cluster | 0.4387 | 0.2288 | 0.1152 |
| 1 | with_infold_cluster_k3 | 0.4385 | 0.2320 | 0.1152 |
| 2 | without_cluster | 0.4255 | 0.2093 | 0.1152 |
| 2 | with_infold_cluster_k3 | 0.4296 | 0.2090 | 0.1152 |
| 3 | without_cluster | 0.4298 | 0.2109 | 0.1152 |
| 3 | with_infold_cluster_k3 | 0.4287 | 0.2046 | 0.1152 |
| 4 | without_cluster | 0.4332 | 0.2181 | 0.1152 |
| 4 | with_infold_cluster_k3 | 0.4316 | 0.2145 | 0.1152 |

## 6. Top 20 đặc trưng TreeSHAP lớp <30

| feature | mean_abs_shap_early30 |
| --- | --- |
| number__number_inpatient | 0.1845 |
| category__discharge_disposition_id_1 | 0.1138 |
| number__number_diagnoses | 0.0425 |
| number__age | 0.0382 |
| number__num_medications | 0.0336 |
| category__diag_1_group_Circulatory | 0.0286 |
| number__number_emergency | 0.0266 |
| number__time_in_hospital | 0.0259 |
| number__num_lab_procedures | 0.0222 |
| category__diag_1_group_Respiratory | 0.0214 |
| category__diabetesMed_Yes | 0.0203 |
| category__discharge_disposition_id_5 | 0.0195 |
| category__insulin_Down | 0.0193 |
| category__discharge_disposition_id_6 | 0.0175 |
| number__num_procedures | 0.0171 |
| category__discharge_disposition_id_22 | 0.0163 |
| category__discharge_disposition_id_3 | 0.0155 |
| category__medical_specialty_Cardiology | 0.0153 |
| category__diabetesMed_No | 0.0137 |
| category__medical_specialty_Missing | 0.0135 |
