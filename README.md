# EchoLoop

EchoLoop 게임 프로젝트 저장소입니다.

## 개발 문서

- [PRD.md](PRD.md): 게임 요구사항, 핵심 규칙, 개발 범위 및 완료 기준

## 폴더 구조

```text
EchoLoop/
├─ assets/                 # 이미지, 사운드 등 게임 리소스
├─ docs/
│  └─ presentations/       # 기획서와 발표 자료
├─ src/                    # 게임 소스 코드
└─ tests/                  # 테스트 코드
```

개발이 진행되면 `src`와 `assets` 아래에 기능 또는 리소스 종류별 하위 폴더를 추가합니다. 기획서와 발표 자료는 `docs/presentations`에 보관합니다.

## 실행

Python과 `pico2d`를 설치한 뒤 다음 명령으로 기본 게임 루프를 실행합니다. 게임은 데스크톱 해상도에 맞는 전체화면으로 실행되며, 내부 게임 좌표는 800×600 논리 해상도를 사용합니다.

```powershell
python src/main.py
```

게임 창에서 `Esc`를 누르면 종료됩니다.
방향키로 플레이어를 8방향으로 이동할 수 있습니다.
현재 스테이지 1 맵은 `src/stages/test_map.txt`, 스테이지 2 맵은
`src/stages/stage2_map.txt`에 텍스트 타일 데이터로 정의되어 있습니다.
스테이지 1에서는 노란색 열쇠를 획득한 뒤 초록색 출구로 이동하면 클리어됩니다.
테스트 맵은 32×24 타일로 확장되었으며, 플레이어가 이동하면 카메라가 플레이어를 따라갑니다. 전체화면의 가로세로 비율에 맞춰 논리 화면 폭을 자동 조정해 좌우 여백을 줄입니다.
스테이지 1 맵 타일은 [`assets/stage1_tileset.png`](assets/stage1_tileset.png)에서,
스테이지 2 맵 타일은 [`assets/stage2_tileset.png`](assets/stage2_tileset.png)에서
불러올 수 있습니다. 스위치·열쇠·출구 같은 오브젝트는
[`assets/object.png`](assets/object.png)에서 불러오며, 열쇠는 3개 프레임을 순환합니다.
스테이지 2의 스위치·문 협동 목표 상태는 `src/stages/stage2.py`에서 관리합니다.

## 플레이어 스프라이트

플레이어 시트는 [`assets/player_sheet.png`](assets/player_sheet.png)의 32×32 셀을 사용합니다.
시트의 위 세 행은 아래·좌우·위 방향이고, 마지막 행은 `DEAD` 애니메이션입니다.
`IDLE`과 `INTERACT`는 각 방향의 첫 프레임을 사용하고, `MOVE`는 방향별 6프레임을 순환합니다.
