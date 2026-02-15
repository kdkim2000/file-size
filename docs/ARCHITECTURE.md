# Tree-Size 아키텍처

**참조**: [PRD.md](PRD.md)  
**버전**: 0.3  
**최종 수정**: 2025-02-14 (상용 수준 업그레이드: TreeSize Free 벤치마크 반영)

---

## 1. 개요 및 원칙

### 1.1 문서 목적

본 문서는 PRD 요구사항(빠른 스캔, 트리 뷰, 백그라운드 스캔, 정렬·필터, 이동·휴지통)을 구현하기 위한 아키텍처와 설계 결정을 정리한다. 구현 시 결정 사항을 한곳에서 참조하고, 스레딩·데이터 흐름을 명확히 하여 최적 구현이 가능하도록 한다.

### 1.2 핵심 원칙

- **UI 반응성**: 스캔·파일 조작 등 무거운 작업은 워커 스레드(또는 Flet 비동기 모델)에서 수행하고, 메인 루프에서는 UI만 처리한다.
- **스캔 속도**: `os.scandir` 사용, 디스크 I/O 최소화; 대용량 시 `concurrent.futures`로 서브트리 병렬 스캔을 검토한다.
- **데이터·뷰 분리**: 트리 데이터(도메인 모델)와 Flet 트리/뷰를 분리하여, 도메인은 GUI 없이 단위 테스트·검증이 가능하도록 한다.

### 1.3 경쟁 제품 대응 원칙 (TreeSize Free)

- **목표**: TreeSize Free 수준의 기능·체감 품질을 지원할 수 있도록 **확장 가능한 모듈 구조**와 **성능(병렬 스캔, 점진적 표시)** 원칙을 유지한다. 기능은 v1 → v1.1 → v2로 단계적 추가한다.
- **Windows 긴 경로**: Infrastructure 계층에서 **긴 경로(260자/MAX_PATH 초과)** 지원을 요구사항으로 둔다. Windows에서는 `pathlib.Path` + long path 활성화(레지스트리·매니페스트) 또는 `\\\\?\\` 프리픽스 사용을 검토한다. `DiskScanner` 및 파일 조작 시 LongPathHandler 또는 동일 계약을 만족하는 구현을 사용한다.

---

## 2. 고수준 아키텍처

### 2.1 계층 구분

| 계층 | 역할 | 주요 요소 |
|------|------|------------|
| **Presentation (UI)** | 사용자 입력·화면 표시 | Flet 기반 페이지·트리/리스트 위젯, 툴바 |
| **Application (Use cases)** | 유스케이스 오케스트레이션 | 스캔 시작/취소, 정렬·필터, 이동·휴지통; v1.1: 검색, 내보내기, 일괄 이름 변경, 중복 검색 |
| **Domain** | 비즈니스·데이터 모델 | TreeNode, 크기 단위 변환(SizeFormatter), 필터/정렬 규칙 |
| **Infrastructure** | 외부·시스템 연동 | 디스크 스캔(경로 순회·크기 집계), 파일 이동·휴지통(OS별) |

### 2.2 의존성 방향

- **UI → Application → Domain**, **Infrastructure → Domain**
- Domain은 Flet 등 GUI 프레임워크에 의존하지 않는다.

### 2.3 계층 다이어그램

```mermaid
flowchart TB
  subgraph presentation [Presentation]
    MainWindow
    TreeView
    Toolbar
  end
  subgraph application [Application]
    ScanUseCase
    SortFilterUseCase
    MoveTrashUseCase
  end
  subgraph domain [Domain]
    TreeNode
    SizeFormatter
  end
  subgraph infrastructure [Infrastructure]
    DiskScanner
    FileOperations
  end
  MainWindow --> ScanUseCase
  TreeView --> SortFilterUseCase
  ScanUseCase --> TreeNode
  ScanUseCase --> DiskScanner
  MoveTrashUseCase --> FileOperations
  DiskScanner --> TreeNode
```

확장(v1.1·v2) 시 Application에 SearchUseCase, ExportUseCase, BulkRenameUseCase, DuplicateFinderUseCase; Presentation에 TreemapView; Infrastructure에 MetadataProvider가 추가되며, 동일한 의존성 방향(UI → Application → Domain ← Infrastructure)을 유지한다.

---

## 3. 핵심 컴포넌트

| 컴포넌트 | 책임 | PRD 연계 |
|----------|------|----------|
| **DiskScanner** | `os.scandir`로 재귀 순회 또는 **1단계만** `scan_one_level()`; 파일·폴더 크기 집계, 진행/취소 콜백 | FR-2, FR-5, FR-6 |
| **TreeModel** | 트리 노드 계층 구조 보유, 정렬·필터 적용 결과 유지, Flet 트리/리스트 위젯에 바인딩 | FR-1, FR-7, FR-8 |
| **TreeView** | Flet 트리(ExpansionTile) 표시, **드릴링**(확장 시 해당 폴더만 1단계 로드), **우클릭 컨텍스트 메뉴**(휴지통 삭제, 이동), 선택 시 **액션 툴바**(Delete / Move to…) | FR-1, FR-3 |
| **ScanWorker** | 별도 스레드(threading.Thread 또는 Flet 비동기)에서 DiskScanner 실행, 콜백 또는 상태 업데이트로 UI에 진행·노드·완료 전달 | FR-5 |
| **FileOperations** | 파일/폴더 이동(`shutil.move`), 복사(`shutil.copy`), 휴지통(OS별 API 또는 `send2trash`) | Should: 이동·휴지통·복사 |

### 3.2 핵심 컴포넌트 확장 (v1.1·v2)

TreeSize Free 대비 기능 패리티를 위한 추가·확장 컴포넌트:

| 컴포넌트 | 책임 | PRD 연계 |
|----------|------|----------|
| **MetadataProvider** | 파일/폴더 메타데이터(크기, 최종 수정/접근일, 소유자) 조회, OS별 차이 흡수 | FR-9 상세 컬럼 |
| **SearchService** | 이름·패턴(와일드카드·정규식) 검색, 긴 경로 포함 스캔 결과 필터 | FR-11 검색·긴 경로 |
| **DuplicateFinder** | 크기 기반 후보 수집, MD5/SHA256 해시 비교, 중복 그룹 반환 | FR-18 중복 파일 검색 |
| **ExportService** | CSV·Excel·PDF 등 형식별 내보내기(템플릿·옵션) | FR-13 내보내기 |
| **TreemapView** | 선택 노드 하위 크기 비율을 트리맵 위젯으로 시각화 | FR-10 트리맵 |
| **BulkRenameUseCase** | 패턴·치환 규칙에 따른 일괄 이름 변경 실행 | FR-12 일괄 이름 변경 |

스캔 **포함/제외** 옵션은 `DiskScanner` 또는 Application 레이어의 스캔 옵션으로 구현한다.

---

## 4. 스레딩·비동기 모델

### 4.1 메인 루프(UI 스레드)

- Flet 메인 루프가 동작하는 스레드에서 **UI만** 처리한다.
- 트리 모델 갱신, 위젯 표시/숨김, 다이얼로그 표시는 모두 UI 스레드에서 수행한다.

### 4.2 스캔

- **threading.Thread** + **ScanWorker**에서 **DiskScanner**를 실행하거나, Flet에서 UI를 블로킹하지 않는 비동기 방식으로 실행한다.
- Worker는 **콜백** 또는 **Flet 상태 업데이트**를 통해 UI에 전달한다:
  - `progress(percent: int, message: str)` — 진행률·상태 메시지
  - `nodeAdded(node: TreeNode)` — (점진적 표시 시) 노드 추가 시
  - `finished()` — 스캔 완료 또는 취소 시
- UI는 이 콜백/업데이트로 진행 표시를 갱신하고, 트리 모델에 노드를 반영한다.

### 4.3 드릴링 스캔(Quick 1-Level + 백그라운드 용량 채우기 + 확장 시 로드)

- **목적**: 전체 파일을 한 번에 스캔하지 않고, **1단계를 즉시 표시**한 뒤 폴더 전체 용량을 백그라운드에서 점진적으로 채우고, 필요한 폴더만 펼쳐 트리 형태로 상세를 확인한다.
- **1단계 로드(두 단계)**:
  1. **즉시 표시**: `start_one_level(path)` → `scan_one_level(path)`만 수행 후 **즉시** `on_finished(root)` 호출. UI는 1단계 트리(파일 용량 + 폴더 "…")를 그린다. C:\ 등 대형 루트에서도 1단계 목록은 2~3초 이내에 표시한다.
  2. **백그라운드 용량 채우기**: 이어서 `_fill_folder_sizes(root)` 실행. 각 폴더에 대해 `get_folder_size()`를 병렬 수행하고, **폴더 하나라도 용량이 갱신될 때마다** `on_sizes_updated(root)`를 호출해 UI가 트리를 다시 그려 폴더 용량이 점진적으로 표시되도록 한다. `ScanUseCase` 생성 시 선택 콜백 `on_sizes_updated`를 넘긴다.
- **드릴다운**: 사용자가 폴더를 펼치면 `load_children(node, on_loaded)`로 해당 폴더만 `scan_one_level()` 후, 같은 방식으로 하위 폴더들의 전체 용량을 채우고 노드 용량을 합으로 갱신. 트리로 펼쳤을 때도 각 항목이 전체 용량을 가진 트리 형태로 표시된다.
- **TreeNode**: `children_loaded`, `is_expanded`로 로드·펼침 상태 유지.
- **재귀 깊이 회피**: `get_folder_size`는 재귀 호출을 사용하지 않고, 명시적 스택(리스트)으로 디렉터리를 순회하는 **반복(iterative) 구현**을 사용한다. 깊은 경로에서 Python의 maximum recursion depth를 초과하지 않는다. 전체 재귀 스캔 `_scan_dir`도 깊은 트리 대응 시 스택 기반 전환을 검토한다.

### 4.4 점진적 표시(선택)

- (기존) 스캔 완료를 기다리지 않고 **상위 레벨부터** `nodeAdded`로 트리 모델에 삽입하는 방식은 드릴링으로 대체·보완한다.

### 4.5 이동·휴지통

- **TreeSize 스타일 UX**: 트리 항목 **우클릭** 시 컨텍스트 메뉴에서 "Delete (to Trash)", "Move to…" 제공. 항목 **선택(클릭)** 시 상단에 **액션 툴바**("Selected: Delete (to Trash)", "Move to…")를 노출해 삭제/이동을 직관적으로 수행.
- 이동 시 대상 폴더는 `FilePicker.get_directory_path()`로 선택. 휴지통은 `send2trash`(FileOperations) 사용.
- 이동·휴지통 작업이 무거우면(대량 파일 등) **별도 스레드**에서 실행하고, 완료 시 콜백 또는 상태 업데이트로 UI에 알린다.

---

## 5. 데이터 모델

### 5.1 TreeNode

- **path**: 전체 경로 (`pathlib.Path` 또는 `str`)
- **name**: 표시 이름(파일/폴더명)
- **size_bytes**: 바이트 단위 크기(폴더는 하위 합산; 미로드 시 0)
- **is_dir**: 디렉터리 여부
- **children**: 자식 노드 리스트
- **parent**: (선택) 부모 노드 참조
- **children_loaded**: 폴더의 직계 자식이 이미 로드되었는지(드릴링 스캔용)
- **is_expanded**: UI에서 해당 폴더가 펼쳐진 상태인지
- **last_modified**, **last_accessed**: 최종 수정일/접근일(상세 컬럼·필터용, 선택)
- **owner**: 소유자(OS 지원 시, 선택)
- **file_count**: 폴더인 경우 하위 파일/폴더 개수(선택)

폴더 노드는 하위 항목 크기의 합으로 `size_bytes`를 갱신한다. **드릴링** 시 1단계 스캔으로 직계 자식만 채우고 `children_loaded=True`로 두며, 사용자가 펼칠 때 `load_children()`으로 해당 폴더만 추가 스캔한다.  
**지연 로딩·가상화**: 10만 노드 이상에 대한 가상 스크롤은 PC 관리 수준에서는 적용하지 않는다(PRD 의사결정). 드릴링으로 "폴더별 용량 분포 확인 후 필요한 곳만 펼치기"를 지원한다.

### 5.1.1 스캔 옵션 (ScanOptions)

- **포함/제외 패턴**: glob 또는 정규식으로 특정 파일/폴더를 스캔에서 포함 또는 제외한다.
- **심볼릭 링크**: 따라갈지 여부 옵션(Domain 또는 Application에 옵션 모델 정의).

### 5.2 트리 저장

- 한 루트 경로에 대해 **단일 트리**를 유지한다.
- 정렬은 **뷰/데이터 레벨**에서 자식 리스트를 정렬(기본: 크기 내림차순)하며, Flet에서는 뷰 또는 데이터 레이어에서 정렬·필터를 처리한다.

### 5.3 필터

- 확장자·최소 크기 등 조건은 **프록시 모델**에서 행 숨김으로 처리하거나, Application 레이어에서 노드 목록을 필터링한 결과만 모델에 반영한다.

---

## 6. 디렉터리 구조 (프로젝트 레이아웃)

PRD 및 계층 구조에 맞춘 제안:

```
src/
  main.py                     # 진입점, Flet app + 메인 페이지
  ui/                         # Presentation
    main_page.py
    tree_view.py
    treemap_view.py           # v1.1: 트리맵 시각화
    widgets/                  # 툴바, 경로 선택, 진행 표시, 상세 컬럼/테이블 뷰
  application/                # Application (use cases)
    scan_use_case.py
    sort_filter.py
    move_trash_use_case.py
    search_use_case.py        # v1.1: 검색
    duplicate_finder_use_case.py  # v2: 중복 파일 검색
    export_use_case.py        # v1.1: CSV·Excel·PDF 내보내기
    bulk_rename_use_case.py  # v1.1: 일괄 이름 변경
  domain/                     # Domain
    tree_node.py
    size_formatter.py
  infrastructure/             # Infrastructure
    disk_scanner.py
    file_operations.py
    metadata_provider.py      # v1.1: 메타데이터 조회
    long_path_handler.py      # Windows: 긴 경로 지원 (선택)
docs/
  PRD.md
  ARCHITECTURE.md
```

- **ui/** 는 Flet에 의존한다.
- **domain/** 은 순수 Python으로 유지하여 GUI 없이 단위 테스트·스캔 로직 검증이 가능하도록 한다.

---

## 7. 기술 스택 요약

| 구분 | 선택 |
|------|------|
| **언어** | Python 3.10+ |
| **GUI** | Flet (확정) |
| **스캔** | `pathlib`, `os.scandir`; 대용량 시 `concurrent.futures`로 서브트리 병렬 스캔 검토 |
| **Windows 긴 경로** | `pathlib.Path` + long path 활성화 또는 `\\\\?\\` 프리픽스 |
| **파일 조작** | `shutil.move`(이동), `shutil.copy`(복사), 휴지통은 `send2trash` 또는 OS별 API |
| **내보내기** | CSV(표준 라이브러리), Excel(`openpyxl` 또는 `xlsxwriter`), PDF(`reportlab` 또는 Flet 내보내기) |
| **중복 검색** | `hashlib`(MD5/SHA256), 대용량 시 청크 읽기·비동기 검증 고려 |
| **v1 배포** | PyInstaller를 사용한 실행 파일 패키징 고려 |

---

## 8. 설계 결정 요약 (ADR 스타일)

| 결정 | 이유 |
|------|------|
| **스캔을 별도 스레드로 수행** | UI 정지 방지(FR-5). 메인 스레드에서 긴 디스크 순회를 하면 화면이 멈춘다. |
| **트리 모델을 Domain에 두기** | GUI 없이 단위 테스트·스캔 로직 검증이 가능하고, Flet 등 GUI에 종속되지 않는다. |
| **점진적 표시 채택 여부** | PRD 목표 "5초 이내 첫 레벨 표시"가 있으면 권장. 구현 시 스캔 순서·배치 빈도와 체감 속도·복잡도 트레이드오프를 명시한다. |
| **TreeSize Free 대비 기능 패리티** | 상용·무료 도구에 견줄 수 있도록 모듈(SearchService, ExportService, DuplicateFinder, TreemapView 등)을 분리하여 단계적(v1 → v1.1 → v2) 구현한다. |

---

*이 문서는 Tree-Size 구현 시 아키텍처·설계의 단일 참조 문서이며, PRD와 함께 개발에 활용한다.*
