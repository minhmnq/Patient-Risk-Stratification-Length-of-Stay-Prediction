"""Build/execute a portable extension notebook from completed aggregate reports."""
import hashlib
import json
import os
from pathlib import Path
import sys

print("Loading notebook dependencies...", flush=True)
import nbformat as nbf
from nbclient import NotebookClient
from jupyter_client import KernelManager
from jupyter_client.kernelspec import KernelSpecManager

ROOT = Path(__file__).resolve().parents[1]


def main():
    completed, hashes = [], {}
    for folder in sorted((ROOT / "reports/extensions/pretrained").iterdir()):
        status = folder / "status.json"
        if status.is_file() and json.loads(status.read_text())["state"] == "complete":
            completed.append(folder.name)
            for filename in ["manifest.json", "cv_summary.csv", "cv_results.csv"]:
                source = folder / filename
                hashes[source.relative_to(ROOT).as_posix()] = hashlib.sha256(source.read_bytes()).hexdigest()
            comparison = folder / "screen_against_deployed_summary.csv"
            if comparison.is_file():
                hashes[comparison.relative_to(ROOT).as_posix()] = hashlib.sha256(comparison.read_bytes()).hexdigest()
    for name in ['configs/pretrained_checkpoints.json', 'deploy/shared/deployment.json',
                 'reports/extensions/pretrained/452996191a04/runtime.json',
                 'reports/extensions/pretrained/452996191a04/promotion.json',
                 'reports/extensions/pretrained/452996191a04/release_checks.json',
                 'reports/extensions/pretrained/452996191a04/fast_bootstrap_verification.json',
                 'reports/extensions/pretrained/452996191a04/los_oof_intervals.json',
                 'reports/extensions/pretrained/452996191a04/readmission_oof_intervals.json']:
        hashes[name] = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
    cache = ROOT / ".delivery-cache"
    cache.mkdir(exist_ok=True)
    os.environ["MPLCONFIGDIR"] = str(cache / "matplotlib")
    os.environ["IPYTHONDIR"] = str(cache / "ipython")
    os.environ["JUPYTER_RUNTIME_DIR"] = str(cache / "runtime")
    setup = '''from pathlib import Path
import hashlib, json, os
ROOT = Path.cwd()
if not (ROOT / 'README.md').exists(): ROOT = ROOT.parent
os.environ['MPLCONFIGDIR'] = str(ROOT / '.delivery-cache/matplotlib')
import pandas as pd
import matplotlib.pyplot as plt
from IPython.display import display, Markdown
COMPLETED = ''' + repr(completed) + '''
EXPECTED = ''' + repr(hashes) + '''
for name, expected in EXPECTED.items():
    assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
REPORTS = ROOT / 'reports/extensions/pretrained'
FULL = REPORTS / '452996191a04'
def record(path): return json.loads(path.read_text(encoding='utf-8'))
print('Verified aggregate files:', len(EXPECTED))
print('Completed experiments in this snapshot:', COMPLETED)
'''
    content = [
        ("md", "# 08. Pretrained models và nâng cấp dự báo\n\nNotebook đọc các lượt đã hoàn tất, không tự huấn luyện lại hoặc tải weights. Không cần CSV bệnh nhân hay GPU để xem/chạy các bảng và hình. Chỉ số là development CV; test ban đầu không được dùng lại để chọn cấu hình. Các lượt đang chạy không có trong snapshot này."),
        ("code", setup),
        ("md", "## Checkpoint, giấy phép và ngân sách\n\nTabICLv2 và TabPFN v2 đã chạy thật trên CPU với checkpoint có revision/SHA-256 cố định. TabPFN-3.5 không được dùng cho web do điều khoản hosted service. CatBoost là đối chứng huấn luyện trên dữ liệu của đồ án, không phải pretrained. Máy phát triển có 8 GiB RAM và không có CUDA."),
        ("code", '''checkpoint_config = record(ROOT / 'configs/pretrained_checkpoints.json')
checkpoints = [{'family': family, 'repo': model['repo'], 'revision': model['revision'],
                'checkpoint': item['name'], 'sha256': item['sha256'], 'MiB': item['bytes']/2**20}
               for family, model in checkpoint_config.items() for item in model['files']]
display(pd.DataFrame(checkpoints))
display(pd.DataFrame(record(FULL / 'runtime.json')['jobs']))'''),
        ("md", "## Đối chiếu đầy đủ năm fold\n\nGiữ nguyên danh sách bệnh nhân, cohort và thời điểm đầu vào. LOS chỉ dùng tám biến nhập viện. Mỗi lượt development được dự báo ngoài phần học đúng một lần. Baseline lấy từ OOF gốc, không dự báo bằng model refit trên chính dữ liệu học."),
        ("code", '''full = pd.read_csv(FULL / 'cv_summary.csv')
display(full)
assert full.loc[full.task == 'los', 'validation_rows'].eq(81613).all()
assert full.loc[full.task == 'readmission', 'validation_rows'].eq(79655).all()
assert full.folds_complete.eq(5).all()'''),
        ("code", '''fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
for ax, task, metric, title, maximum in [
    (axes[0], 'los', 'mae', 'LOS: MAE (days)', 3.),
    (axes[1], 'readmission', 'macro_f1', 'Readmission: Macro-F1', 1.),
    (axes[2], 'readmission', 'early_ap', 'Readmission: AP <30', 1.)]:
    table = full[full.task == task].copy()
    table = table.sort_values(metric+'_mean', ascending=metric!='mae')
    colors = ['#187f85' if str(name).startswith('catboost') else '#7e8997' for name in table.model]
    labels = table.model.map({'dummy':'Dummy', 'current_hgb':'HGB previous', 'current_rf':'RF previous',
                             'catboost_depth5':'CatBoost depth 5', 'catboost_depth7':'CatBoost depth 7'})
    ax.barh(labels, table[metric+'_mean'], xerr=table[metric+'_std'], color=colors, capsize=3)
    for index, value in enumerate(table[metric+'_mean']):
        ax.text(value+maximum*.025, index, f'{value:.4f}', va='center', fontsize=9)
    ax.set(title=title, xlim=(0, maximum))
    ax.grid(axis='x', alpha=.2)
fig.suptitle('Development grouped CV: mean and fold SD; no new test evaluation')
fig.tight_layout()
fig.savefig(FULL / 'cv_comparison.png', dpi=150, bbox_inches='tight')
plt.show()'''),
        ("md", "## Pretrained trên tập con validation\n\nKhông so điểm của tập con với full 80 nghìn lượt. Mỗi bảng dưới có baseline trên cùng những hồ sơ đó. Số dòng ngữ cảnh và số lượt validation khác nhau cần được giữ trong phần diễn giải; đây là cấu hình theo ngân sách CPU, không phải toàn bộ khả năng của pretrained. Các trọng số phối hợp nếu có được thăm dò sau khi xem screening, không đủ để tự động triển khai."),
        ("code", '''for experiment in COMPLETED:
    folder = REPORTS / experiment
    manifest = record(folder / 'manifest.json')
    if manifest['config'].get('validation_limit') is not None:
        display(Markdown(f"### Lượt {experiment}: validation_limit={manifest['config']['validation_limit']}"))
        display(pd.read_csv(folder / 'cv_summary.csv'))
        comparison = folder / 'screen_against_deployed_summary.csv'
        if comparison.exists(): display(pd.read_csv(comparison))'''),
        ("md", "## Bất định và điều kiện triển khai\n\nKhoảng bootstrap lấy mẫu theo bệnh nhân, giữ mọi lượt của người được chọn. Đây là khoảng OOF thăm dò sau lựa chọn, chưa gồm bất định chọn mô hình và phụ thuộc giữa các phần học của fold. Không diễn giải thành xác nhận lâm sàng."),
        ("code", '''for task in ['los', 'readmission']:
    interval = record(FULL / f'{task}_oof_intervals.json')
    print(task, 'OOF difference from previous model:', interval['difference_from_current'])
promotion = record(FULL / 'promotion.json')
display(pd.DataFrame([{'task': task, 'model': item['model'], 'approved': item['approved'],
                      'winning_folds': item['winning_folds'], 'CV_before': item['current_cv_mean'],
                      'CV_after': item['candidate_cv_mean'], 'deployed': item['deployed']}
                     for task, item in promotion['tasks'].items()]))
display(pd.Series(record(FULL / 'fast_bootstrap_verification.json')))'''),
        ("md", "## Web dùng chung và tái lập\n\nModel được refit trên development, kiểm checksum rồi xuất sang JavaScript. Bản web không mang CSV bệnh nhân, ID hoặc ngữ cảnh pretrained. Dữ liệu biểu mẫu/CSV được xử lý trong trình duyệt. Đã đối chiếu 347 yêu cầu Python–web và kiểm thử Web Worker công khai với 1.000 hồ sơ giả, gồm đầu vào số không hợp lệ. Không dùng Computer Use; chưa kiểm tra trực quan bố cục của phiên bản này."),
        ("code", '''deployment = record(ROOT / 'deploy/shared/deployment.json')
display(pd.Series({key: deployment[key] for key in ['url', 'version_number', 'model_experiment', 'status', 'verified_at']}))
display(pd.Series(record(FULL / 'release_checks.json')))
display(Markdown(f"[Mở web dùng chung]({deployment['url']})"))
print('Tái lập benchmark: scripts/run_pretrained.ps1')
print('Chi tiết và giới hạn: docs/PRETRAINED.md')'''),
    ]
    notebook = nbf.v4.new_notebook(cells=[nbf.v4.new_markdown_cell(text) if kind == "md" else nbf.v4.new_code_cell(text)
                                       for kind, text in content], metadata={
        "kernelspec": {"display_name": "Python 3 (patient-risk .venv)", "language": "python", "name": "python3"},
        "language_info": {"name": "python"}, "experiment_ids": completed, "aggregate_only": True})
    spec = cache / "kernels/python3"
    spec.mkdir(parents=True, exist_ok=True)
    (spec / "kernel.json").write_text(json.dumps({"argv": [sys.executable, "-X", "utf8", "-m", "ipykernel_launcher", "-f", "{connection_file}"],
        "display_name": "Patient Risk local environment", "language": "python"}), encoding="utf-8")
    manager = KernelManager(kernel_name="python3", ip="127.0.0.1", kernel_spec_manager=KernelSpecManager(kernel_dirs=[str(spec.parent)]),
        connection_file=str(cache / "pretrained-notebook-connection.json"))
    client = NotebookClient(notebook, km=manager, timeout=180, startup_timeout=45, allow_errors=False,
        resources={"metadata": {"path": str(ROOT)}})
    client.on_cell_start = lambda cell, cell_index: print(f"Executing notebook cell {cell_index+1}/{len(notebook.cells)}", flush=True)
    print("Starting local notebook kernel...", flush=True)
    try:
        client.execute()
    finally:
        if manager.has_kernel:
            manager.shutdown_kernel(now=True)
        manager.cleanup_resources()
    nbf.validate(notebook)
    code_cells = [cell for cell in notebook.cells if cell.cell_type == "code"]
    assert all(cell.execution_count is not None for cell in code_cells)
    assert not any(output.output_type == "error" for cell in code_cells for output in cell.outputs)
    target = ROOT / "notebooks/08_pretrained_model_comparison.ipynb"
    nbf.write(notebook, target)
    (ROOT / "reports/extensions/pretrained/452996191a04/notebook_execution.json").write_text(json.dumps({
        "notebook": target.relative_to(ROOT).as_posix(), "code_cells": len(code_cells), "error_outputs": 0,
        "completed_experiments": completed}, indent=2), encoding="utf-8")
    print(f"Executed {target.name}: {len(code_cells)} code cells, no errors.")


if __name__ == "__main__":
    main()
