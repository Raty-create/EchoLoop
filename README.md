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
각 스테이지는 여러 방이 연결된 하나의 맵이며, 열쇠를 모으면 HUD에 획득 수가 표시됩니다.
카메라는 플레이어가 이동하는 방향의 앞쪽을 부드럽게 보여 주고, 멈추면 플레이어를 중심으로 돌아옵니다. 스테이지를 클리어하면 페이드아웃과 함께 출구 쪽으로 이동합니다. 전체화면에서는 화면 비율에 맞춰 논리 화면 폭을 조정합니다.
각 스테이지는 연구소 벽·바닥 타일, 벽 설비, 인터랙션 오브젝트를 스프라이트 시트에서 불러옵니다.
접수 구역, 기록 보관소, 냉각실, 정비 공방, 물류 구역, 시간 코어실마다 바닥 재질과 설비, 환경 애니메이션이 다릅니다.
이미지와 생성 프롬프트는 [환경 아트 문서](docs/lab-art.md)에 정리되어 있습니다.

### 스테이지별 진행

1. **접수 구역**에서 중앙 홀을 기준으로 여러 방을 탐색해 열쇠 세 개를 모읍니다.
2. **기록 보관소**에서는 압력판을 분신에게 맡기고, 잠긴 통로 양쪽에서 열쇠를 찾습니다. 이 스테이지의 분신은 각성하지 않습니다.
3. **냉각실**에서는 잠긴 문을 기준으로 양쪽에 열쇠가 있습니다. 분신에게 스위치를 맡기고 아래쪽 열쇠를 먼저 챙기세요. 열쇠를 다 모으면 문이 열린 채로 유지됩니다. 가시를 우회한 뒤 반대편에서 각성 분신을 유인하면 출구가 열립니다.
4. **조립 공방**에서는 마름모가 붙은 토글로 이동 벽을 열고, 가로 두 줄이 붙은 압력판으로 다음 문을 엽니다. 분신이 이 동작을 재생할 동안 조립실 여러 곳에서 열쇠 세 개를 찾습니다.
5. **물류 구역**에서는 여러 방의 책상에서 `F`로 문서 세 장을 읽고, 기호 발판을 순서대로 밟아 `Space`를 누릅니다. 네 번째 입력 뒤 오답이면 발판이 초기화됩니다. 장벽 뒤 기록 발판에 도달하면 분신 기록이 시작됩니다. 이후 각성 분신에게 잡히면 열린 장벽 뒤 기록 발판에서 다시 시도합니다. `R`은 스테이지 전체를 초기화합니다.
6. **시간 코어실**에서는 A와 B를 분신에게 맡깁니다. 두 압력판이 눌려 있고 C가 비어 있을 때 전환기를 조작합니다. C를 맡은 분신이 문을 열면 열쇠를 모으고, 가시를 피해 반대편에서 각성 분신을 유인한 뒤 최종 출구로 이동합니다.

스테이지 3~6에서는 녹화 경로의 이동량에 따라 분신의 각성 시간이 달라집니다. HUD에서 남은 시간을 확인할 수 있습니다.

## 플레이어 스프라이트

플레이어는 ImageGen으로 만든 [`assets/echoloop_technician_sheet.png`](assets/echoloop_technician_sheet.png)를 사용합니다.
시트는 64×64 셀로 구성되며 위쪽부터 `IDLE`, `MOVE`, `INTERACT`, `DEAD` 순으로 각 상태에 여덟 방향을 담았습니다.
걷기는 초당 16프레임으로 재생하고, 벽에 막혀 좌표가 움직이지 않으면 정지 자세를 그립니다. 각 프레임은 발 기준점에 맞췄습니다.

### 캐릭터 바닥 그림자

플레이어와 분신은 ImageGen으로 생성한 [`assets/character_shadow.png`](assets/character_shadow.png)를 발밑에 사용합니다.

<details>
<summary>그림자 생성 프롬프트</summary>

> Use case: stylized-concept. Asset type: one transparent ground-shadow sprite for EchoLoop, a top-down pixel-art videogame. Generate only a short, horizontally flattened contact shadow suitable for directly under boots at a low isometric camera angle. The silhouette is a single low oval approximately three times as wide as it is high, charcoal indigo almost black, with a slightly denser center and a very small soft falloff on the rim. Use a restrained pixel-art edge with clean pixel clusters that read when displayed around 38 by 13 game pixels. Center the oval on a genuinely transparent RGBA canvas with clear transparent margin around all sides. The darkness of the shadow should come from colored pixels with varying alpha. Include no character, floor, background color, glow, outer line, text, checkerboard, or other shapes.

</details>
