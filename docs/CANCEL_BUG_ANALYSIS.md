# Cancel 버튼 동작 점검 및 해결 계획

## 1. 현상

스캔 중 "Cancel" 버튼을 눌러도 즉시 멈추지 않거나, 취소가 제대로 반영되지 않는 것처럼 보이는 버그.

---

## 2. 점검 결과 (원인 분석)

### 2.1 병렬 스캔 시 `fut.result()` 블로킹 (주요 원인)

**위치**: `disk_scanner.py` 94~102행

```python
for fut in dir_futures:
    if self.cancel_check and self.cancel_check():
        raise InterruptedError("Scan cancelled")
    try:
        child = fut.result()   # ← 여기서 무제한 대기
        ...
```

- `fut.result()`는 **해당 서브디렉터리 스캔이 끝날 때까지** 블로킹한다.
- 예: `C:\Users` 같은 큰 폴더가 한 워커에서 스캔 중이면, 메인 스레드는 그 워커가 끝날 때까지 취소를 다시 확인하지 못한다.
- 따라서 Cancel을 눌러도 “그 큰 서브트리가 끝날 때까지” 반응이 없어 보인다.

### 2.2 `InterruptedError`를 삼켜서 취소가 전파되지 않음 (버그)

**위치**: `disk_scanner.py` 98~102행

```python
except (OSError, PermissionError, InterruptedError):
    pass   # ← InterruptedError까지 무시함
```

- 워커 스레드에서 `cancel_check()`가 True가 되어 `InterruptedError("Scan cancelled")`를 발생시키면, `fut.result()`가 그 예외를 던진다.
- 그런데 위 except에서 **InterruptedError까지 잡아서 `pass`** 하고 있어서, 취소가 상위로 전파되지 않는다.
- 결과: 워커는 멈췄는데, 스캔 오케스트레이션은 “에러 무시하고 다음 future 수집”으로 진행해 버린다. → Cancel이 제대로 동작하지 않는 것처럼 보임.

### 2.3 취소 체크 빈도 (보조)

- 진행 콜백이 300개마다라서, 한 디렉터리 안에 항목이 많으면 그만큼 cancel_check 호출 간격이 벌어진다.
- 단, 항목마다 루프 진입 시 한 번은 `cancel_check()`를 하므로, 병렬이 아닌 경우에는 “한 항목 처리 시간”만큼만 지연된다. 병렬일 때의 블로킹/예외 삼킴이 더 큰 원인.

---

## 3. 해결 계획

| # | 조치 | 목적 |
|---|------|------|
| 1 | **InterruptedError 재발생** | 워커에서 취소 예외가 나오면 그대로 상위로 전파해 스캔 전체를 중단한다. |
| 2 | **result() 대기 시 타임아웃 + 취소 체크** | `fut.result(timeout=0.3)` 등 짧은 타임아웃으로 대기하고, 타임아웃 시 cancel_check() 후 다시 result()를 호출하는 루프를 둔다. 그러면 큰 서브디렉터리를 기다리는 동안에도 주기적으로 취소를 확인할 수 있다. |

### 3.1 구체적 수정 (disk_scanner.py)

1. **dir_futures 수집 루프 (94~102행 부근)**  
   - `fut.result()` 호출을 **짧은 timeout + 반복**으로 변경  
     - `while True:`  
       - `if self.cancel_check and self.cancel_check(): raise InterruptedError(...)`  
       - `try: child = fut.result(timeout=0.25); break`  
       - `except TimeoutError: continue`  
   - `except (OSError, PermissionError, InterruptedError): pass`  
     → **InterruptedError는 다시 raise**, OSError/PermissionError만 pass (또는 로그 후 pass).

2. **(선택)** 취소 시 다른 pending future에 대한 대기 자체를 중단하고 싶다면,  
   첫 번째 InterruptedError에서 나머지 future는 result(timeout=0)으로 빠르게 정리하거나, executor 단위 정책(예: shutdown(cancel_futures=True))을 검토할 수 있음.  
   우선은 “한 번 InterruptedError가 나오면 즉시 재발생시켜 scan() 전체를 종료”하는 것만으로도 Cancel이 “제대로 동작”하게 만들 수 있다.

### 3.2 검증 방법

- C:\ 또는 항목이 많은 폴더로 스캔 시작 → 스캔 중 Cancel 클릭  
  - 기대: 몇 초 이내에 스캔 중단, "Cancelled" 메시지 및 UI 정리.
- 병렬 스캔(scan_workers >= 1)과 비병렬(scan_workers=0) 둘 다에서 동일 테스트.

---

## 4. 적용한 수정 (요약)

- **disk_scanner.py**
  - `dir_futures` 수집 시 `fut.result(timeout=0.25)` + `while True` 루프에서 매번 `cancel_check()` 호출. 타임아웃 시 다시 `result()` 호출해 큰 서브디렉터리 대기 중에도 취소에 반응하도록 함.
  - `InterruptedError`는 `except` 후 **재발생(raise)** 하여 스캔 전체가 즉시 중단되도록 함.
  - `OSError`/`PermissionError` 시 해당 서브트리만 건너뛰고, `child is not None`일 때만 children에 추가.

---

## 5. 요약

- **주요 원인**: (1) 병렬 스캔 시 `fut.result()` 무한 대기로 취소 확인 불가, (2) `InterruptedError`를 catch해서 무시해 취소가 전파되지 않음.
- **해결**: InterruptedError는 반드시 재발생시키고, `result(timeout=...)` + 취소 체크 루프로 대기 구간에서도 취소에 반응하도록 수정.
