"""저장소 기준 경로. 환경변수 AMR_ROOT 로 저장소 위치를 직접 지정할 수 있음."""
import os
from pathlib import Path


def _find_root():
    if os.environ.get('AMR_ROOT'):
        return Path(os.environ['AMR_ROOT'])
    for p in Path(__file__).resolve().parents:
        if (p / 'models').is_dir() and (p / 'src').is_dir():
            return p
    # shortcut: 소스 트리 밖(colcon --symlink-install 아님)에 설치되면 못 찾음, 그땐 AMR_ROOT 지정
    raise RuntimeError('저장소 루트를 찾지 못했습니다. AMR_ROOT 환경변수를 지정하세요.')


ROOT = _find_root()
MODELS_DIR = ROOT / 'models'
RESULTS_DIR = ROOT / 'results'
