# Tree-Size

PC 디스크 드라이브의 트리 구조 폴더별 용량을 빠르게 점검하고, 과도하게 큰 파일을 정리·이동하여 폴더를 효율적으로 관리하기 위한 데스크톱 애플리케이션입니다. JAM Software의 TreeSize Free 등 상용·무료 도구에 견줄 수 있는 기능과 사용성을 목표로 합니다.

## 요구 사항

- **Python 3.10+**
- Windows / macOS / Linux (데스크톱)

## 설치

```bash
# 가상환경 권장
python -m venv venv
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate

pip install -r requirements.txt
```

## 실행

**권장**: 프로젝트 루트(`file-size`)에서 실행

```bash
python -m src.main
```

또는:

```bash
python src/main.py
```

`src/` 디렉터리에서 `python main.py`로 실행해도 동작합니다.

## v1 기능

- 폴더 선택 및 재귀 스캔
- 트리 형태로 폴더/파일 계층 및 크기 표시 (KB/MB/GB)
- 백그라운드 스캔 및 진행 표시
- 크기 기준 정렬 (내림차순)
- 이동·휴지통 (선택 항목)

## 문서

- [PRD](docs/PRD.md) — 제품 요구사항
- [ARCHITECTURE](docs/ARCHITECTURE.md) — 아키텍처 및 디렉터리 구조

## 라이선스

프로젝트 정책에 따릅니다.
