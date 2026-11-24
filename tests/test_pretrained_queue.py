from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from pretrained_queue import queue_lock, record_worker_failure
from patient_risk.io import read_json, write_json


def test_resource_stop_marks_latest_attempt_failed_without_losing_resume_state(tmp_path):
    first, latest = 'a'*12, 'b'*12
    for experiment in [first, latest]:
        write_json(tmp_path / f'reports/extensions/pretrained/{experiment}/status.json', {'state': 'running'})
    log = tmp_path / 'worker.log'
    log.write_text(f'Pretrained experiment {first}: [0]\nPretrained experiment {latest}: [0,1,2,3,4]\n')
    record_worker_failure(tmp_path, log, 'memory_limit')
    assert read_json(tmp_path / f'reports/extensions/pretrained/{first}/status.json')['state'] == 'running'
    status = read_json(tmp_path / f'reports/extensions/pretrained/{latest}/status.json')
    assert status['state'] == 'failed'
    assert status['stop_reason'] == 'memory_limit'
    assert status['resume_from_verified_batches'] is True


def test_failure_record_does_not_overwrite_completed_science_results(tmp_path):
    experiment = 'c'*12
    status = tmp_path / f'reports/extensions/pretrained/{experiment}/status.json'
    write_json(status, {'state': 'complete'})
    log = tmp_path / 'worker.log'
    log.write_text(f'Pretrained experiment {experiment}: [0,1,2,3,4]\n')
    record_worker_failure(tmp_path, log, 'time_limit')
    assert read_json(status)['state'] == 'complete'


def test_queue_lock_prevents_duplicate_training_and_releases_after_exit(tmp_path):
    with queue_lock(tmp_path):
        with pytest.raises(RuntimeError, match='Another pretrained queue'):
            with queue_lock(tmp_path):
                pass
    with queue_lock(tmp_path):
        pass
