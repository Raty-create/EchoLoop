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

타이틀 화면에서 `Enter`를 누르면 스테이지 1을 시작합니다. 게임 창에서 `Esc`를 누르면 종료됩니다.
방향키로 플레이어를 8방향으로 이동할 수 있습니다.
`Space`를 누르고 있는 동안 스위치가 활성화됩니다.
문을 통과 중이면 스위치가 해제되어도 캐릭터가 문 밖으로 나갈 때까지 문이 열려 있습니다.
스테이지 2~6의 기록 라운드에서는 어디서든 `Enter`로 기록을 종료하고 분신을 생성할 수 있습니다.
`R`은 현재 스테이지를 처음 라운드부터 다시 시작합니다.
`F3`은 AABB 히트박스 표시를 켜거나 끕니다. 주황색은 벽·닫힌 문, 녹색은 상호작용 범위, 민트색은 플레이어, 보라색은 분신, 붉은색은 함정·각성 분신입니다.
`Q`는 디버그용 시야 전환입니다. 시야를 끄면 맵과 분신을 모두 확인할 수 있습니다. 설정은 스테이지 전환과 재시작을 거쳐 유지되며, 시야가 꺼진 동안에는 탐색 기억이 갱신되지 않습니다.
`V`는 모든 스테이지에서 원근 카메라와 기존 2.5D 화면을 전환합니다. 설정은 스테이지를 이동해도 유지됩니다.
`C`는 다음 스테이지로, `B`는 이전 스테이지로 이동하는 디버그 키입니다. 이동한 스테이지는 처음부터 시작하며, 첫 스테이지의 `B`와 마지막 스테이지의 `C`는 동작하지 않습니다.

모든 스테이지에서 벽, 닫힌 문과 이동 벽이 시야를 가립니다. 한 번 본 지형과 스위치·장벽 위치는 시야 밖에서도 희미하게 남습니다. 라운드를 되감아도 탐색 기억은 이어지며, `R`로 스테이지를 재시작하면 초기화됩니다.

스테이지 1~6의 텍스트 맵은 `src/stages/`의 `test_map.txt`와 `stage2_map.txt`부터 `stage6_map.txt`에 있습니다.
스테이지 1에서는 노란색 열쇠를 획득한 뒤 초록색 출구로 이동하면 클리어됩니다.
카메라는 플레이어가 이동하는 방향의 앞쪽을 부드럽게 보여 주고, 멈추면 플레이어를 중심으로 돌아옵니다. 스테이지를 클리어하면 페이드아웃과 함께 출구 쪽으로 이동합니다. 전체화면에서는 화면 비율에 맞춰 논리 화면 폭을 조정합니다.
각 스테이지는 연구소 벽·바닥 타일, 벽 설비, 인터랙션 오브젝트를 스프라이트 시트에서 불러옵니다.
접수 구역, 기록 보관소, 냉각실, 정비 공방, 물류 구역, 시간 코어실마다 바닥 재질과 설비, 환경 애니메이션이 다릅니다.
이미지와 생성 프롬프트는 [환경 아트 문서](docs/lab-art.md)에 정리되어 있습니다.

### 스테이지 2 플레이 방법

1. 기록 라운드에서 오른쪽 아래 스위치로 이동한 뒤 `Space`를 눌러 스위치를 누릅니다.
2. 스위치를 누른 채 `Enter`를 누르면 기록이 끝나고 파란 분신이 생성됩니다.
3. 분신이 같은 이동을 재생해 스위치를 계속 누르는 동안, 플레이어는 왼쪽 열쇠를 획득하고 오른쪽 문을 지나 출구로 이동합니다.
4. 실패하거나 다른 기록을 시도하려면 `R`로 스테이지 2를 다시 시작합니다.

문은 출구 구역으로 이어지는 유일한 통로이므로 분신 없이는 통과할 수 없습니다.
스위치에서 `Space`를 누른 채 기록을 마치면 분신이 재생을 끝낸 뒤에도 스위치를 계속 누릅니다.

스테이지 2는 협동 기초 구간이므로 분신이 각성하지 않습니다. 클리어하면 스테이지 3으로 이동합니다.
입력 기록은 `src/systems/input_recorder.py`, 분신 재생은
`src/entities/clone.py`, 라운드와 스위치·문 상태는 `src/stages/stage2.py`에서 관리합니다.
화면 상단 HUD에는 현재 목표, 열쇠 보유 여부, 재시작 조작을 표시합니다.

### 스테이지 3 플레이 방법

스테이지 3은 36×22 타일입니다. 스위치 앞의 벽과 가시 구역에 각각 위·아래 우회로가 있습니다.

1. 시작 지점 오른쪽 벽을 돌아 스위치까지 이동하고 `Space`를 누른 채 `Enter`를 누릅니다. 상단 HUD의 게이지에서 예상 각성 시간을 확인할 수 있습니다.
2. 분신이 스위치를 누르고 있는 동안 문을 통과해 열쇠를 얻습니다. 열쇠를 얻으면 문이 열린 채로 유지됩니다.
3. 가시를 위나 아래로 우회한 뒤, 가시와 같은 높이의 반대편에서 기다립니다. 각성한 분신이 추격하다 가시에 닿으면 출구가 활성화됩니다. 오른쪽 벽 아래를 돌아 출구로 이동합니다.

플레이어가 가시나 각성한 분신에 닿으면 실패 사유가 표시되고 처음 라운드부터 자동으로 재시작합니다.

각성 1초 전에는 분신이 깜빡이며, 합성한 두 음으로 구성된 경고음 `assets/awakening_warning.wav`가 재생됩니다.

### 스테이지 4 플레이 방법

1. 시작 구역 아래쪽의 토글 스위치에서 `Space`를 한 번 눌러 이동 벽을 엽니다. 자리를 떠나도 열려 있고, 다시 누르면 닫힙니다.
2. 열린 벽을 지나 중간 구역 아래쪽 압력판으로 이동합니다. 압력판 위에서 `Space`를 누른 채 `Enter`를 눌러 두 장치를 차례로 조작하는 분신을 기록합니다.
3. 기록을 저장하면 두 장치가 초기화되고 분신이 처음부터 행동을 재생합니다. 열려 있는 통로로 지나가 오른쪽 열쇠를 얻고 출구로 이동합니다. 두 장치를 분신 둘에게 나눠 맡길 수도 있습니다.

토글 스위치와 이동 벽에는 마름모가, 압력판과 두 번째 문에는 가로 두 줄이 표시됩니다. 장치가 눌리거나 문이 완전히 열리면 해당 표시의 테두리가 밝아집니다.

### 스테이지 5 플레이 방법

1. 시작 구역의 책상 세 곳에서 `F`로 문서를 읽고, 앞뒤 관계를 조합해 기호 발판 네 개의 순서를 추리합니다. 문서를 읽는 동안 게임이 멈추며 `F`나 `Esc`로 닫습니다. 플레이어가 각 발판에서 직접 `Space`를 누릅니다. 네 번 입력한 뒤 순서가 맞으면 첫 장벽이 열리고, 오답이면 모든 발판이 초기화됩니다.
2. 기록을 저장해도 첫 장벽은 열려 있습니다. 건너편 압력판 두 곳은 각각 분신에게 맡길 수 있습니다.
3. 최종 라운드에서 첫 이동 벽은 시작 지점 높이로, 두 번째 이동 벽은 아래쪽으로 통과합니다. 오른쪽 문 앞에서 위로 올라가 열린 문을 지나 열쇠와 출구로 이동합니다.
4. HUD에서 분신의 각성 시간을 확인할 수 있습니다.

### 스테이지 6 플레이 방법

1. 위쪽 압력판 A는 첫 이동 벽을 엽니다. 두 번째 이동 벽은 A와 아래쪽 압력판 B가 동시에 눌려야 열립니다. 각 압력판을 분신에게 맡기고 두 번째 벽 건너편 책상에서 `F`로 전원 전환 절차를 읽습니다.
2. A와 B가 눌려 있고 C가 비어 있을 때 전환기에서 플레이어가 `Space`를 누릅니다. 그 뒤 C가 눌리면 마지막 문이 열립니다. 기록을 새로 저장하면 전원 전환이 초기화되므로 C를 맡긴 분신이 도착하기 전에 플레이어가 전원을 전환할 수 있도록 동선을 계획합니다.
3. 문 너머에서 열쇠를 얻은 뒤 가시를 돌아 반대편에서 각성한 분신을 유인합니다. 분신이 가시에 닿아 소멸하면 오른쪽 아래 출구가 열립니다.

## 플레이어 스프라이트

플레이어는 [`assets/character_sprite_sheet.png`](assets/character_sprite_sheet.png)를 사용합니다.
왼쪽 위부터 시계 방향으로 `IDLE`, `MOVE`, `DEAD`, `INTERACT`에 해당합니다.
각 구역은 방향별로 8행이며, `IDLE`은 첫 프레임을 사용합니다. `MOVE`와 `INTERACT`는
8프레임을 순환하고, `DEAD`는 한 번 재생합니다. 네 상태는 같은 배율과 발 기준선으로 그립니다.

### 캐릭터 바닥 그림자

플레이어와 분신은 ImageGen으로 생성한 [`assets/character_shadow.png`](assets/character_shadow.png)를 발밑에 사용합니다.

<details>
<summary>그림자 생성 프롬프트</summary>

> Use case: stylized-concept. Asset type: one transparent ground-shadow sprite for EchoLoop, a top-down pixel-art videogame. Generate only a short, horizontally flattened contact shadow suitable for directly under boots at a low isometric camera angle. The silhouette is a single low oval approximately three times as wide as it is high, charcoal indigo almost black, with a slightly denser center and a very small soft falloff on the rim. Use a restrained pixel-art edge with clean pixel clusters that read when displayed around 38 by 13 game pixels. Center the oval on a genuinely transparent RGBA canvas with clear transparent margin around all sides. The darkness of the shadow should come from colored pixels with varying alpha. Include no character, floor, background color, glow, outer line, text, checkerboard, or other shapes.

</details>
