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

타이틀 화면에서 `Enter`를 누르면 스테이지 1을 시작합니다. 현재 빌드는 스테이지 3까지 플레이할 수 있습니다.

| 키 | 조작 |
| --- | --- |
| 방향키 | 8방향 이동 또는 장치 화면에서 조작 |
| F | 가까운 장치의 추출·연결 화면 열기 또는 정차한 화물 리프트 탑승 |
| Space | 장치 화면에서 검사·확인 |
| Enter | 현재 위치에서 분신 녹화 시작 또는 녹화를 끝내고 분신 재생 |
| Backspace | 녹화 취소 및 현재 분신 제거 |
| R | 현재 스테이지 재시작 |
| Esc | 장치 작업 취소 또는 게임 종료 |
| F3 | AABB 히트박스 표시 전환 |
| Q / V | 디버그 시야 및 원근 카메라 전환 |
| B / C | 이전 / 다음 구현 스테이지로 이동 |

움직이는 장치에서 움직임을 꺼내면 장치가 그 위치에 멈춥니다. 휴대한 움직임을 다른 장치에 넣으면 그 장치가 같은 이동·정지 주기로 작동합니다. 화면 위에는 지금 해야 할 행동과 휴대 중인 움직임이 표시됩니다. 초록색 마름모는 이번 목표와 관련된 장치나 통로를 표시합니다.

### 스테이지별 진행

장치에 가까이 가면 위에 `F` 아이콘이 표시됩니다. 밝을 때 `F`를 눌러 장치 작업을 엽니다. 작업 화면에는 성공했을 때 장치가 어떻게 바뀌는지와 최대 정지 시간이 표시됩니다. 이송 발판의 위치가 맞지 않으면 `Esc`로 닫은 뒤 맞닿을 때 다시 여세요. 작업 중에는 월드가 멈추고, 취소하면 패턴 상태를 그대로 유지합니다.

`Enter`로 녹화를 시작하고 파란 압력판까지 걸으세요. 판 위에서 `Enter`를 다시 누르면 플레이어와 분신이 녹화 시작 위치에 놓입니다. 분신은 녹화한 이동을 재생하고 마지막 위치에 남아 판을 누릅니다. 장치와 휴대 상태는 이어집니다. 분신은 한 번에 하나만 유지할 수 있고, 각성 시간이 지나면 붉게 변해 추격합니다.

1. **접수 구역**에서 이송기를 통로와 맞닿은 위치에 멈춥니다. 뽑아낸 패턴을 방화 셔터에 연결하세요. 분신이 아래쪽 압력판을 누르고 셔터가 올라간 동안 통과하세요.
2. **기록 보관소**에서는 이송기의 패턴으로 화물 리프트를 가동합니다. 정차 중 발판에 올라서거나 근처에서 `F`를 눌러 2층으로 올라가세요. 분신을 2층 압력판에 두고 격문 너머 열쇠를 얻은 뒤 반대편 계단으로 내려가세요.
3. **냉각실**에서는 위층에서 배수 밸브의 주기를 바꾸고 아래층으로 내려갑니다. 물이 빠지면 긴 정지 패턴으로 직선 통로를, 짧은 왕복 패턴으로 북쪽 우회로를 건널 수 있습니다. 분신이 중앙 발판의 압력판을 누르는 동안 다시 물이 차면 부유 발판을 건너세요. 다음 배수 때 낮은 바닥에서 열쇠를 챙겨 높은 발판으로 돌아오세요.

층을 이동해도 장치의 주기와 휴대 중인 패턴은 이어집니다. 낮은 바닥에 있다가 물이 차오르거나, 부유 발판을 건너는 중 발판이 가라앉으면 스테이지를 다시 시작합니다. 스테이지 데이터는 `src/stages/motion1.json`부터 `motion3.json`에 있습니다. 스테이지 4~6은 PRD의 후속 구현 범위입니다.

플레이어의 발 기준 히트박스 면적의 50% 이상이 계단 입구와 겹치면 자동으로 이동이 시작됩니다. 캐릭터는 도착층의 계단에서 지정된 위치까지 걸어 나옵니다.

```powershell
python -m unittest discover -s tests -q
```

## 플레이어 스프라이트

플레이어는 ImageGen으로 만든 [`assets/echoloop_technician_sheet.png`](assets/echoloop_technician_sheet.png)를 사용합니다.
시트는 64×64 셀로 구성되며 위쪽부터 `IDLE`, `MOVE`, `INTERACT`, `DEAD` 순으로 각 상태에 여덟 방향을 담았습니다.
걷기는 초당 16프레임으로 재생하고, 벽에 막혀 좌표가 움직이지 않으면 정지 자세를 그립니다. 각 프레임은 발 기준점에 맞췄습니다.

### 캐릭터 바닥 그림자

플레이어는 ImageGen으로 생성한 [`assets/character_shadow.png`](assets/character_shadow.png)를 발밑에 사용합니다.

<details>
<summary>그림자 생성 프롬프트</summary>

> Use case: stylized-concept. Asset type: one transparent ground-shadow sprite for EchoLoop, a top-down pixel-art videogame. Generate only a short, horizontally flattened contact shadow suitable for directly under boots at a low isometric camera angle. The silhouette is a single low oval approximately three times as wide as it is high, charcoal indigo almost black, with a slightly denser center and a very small soft falloff on the rim. Use a restrained pixel-art edge with clean pixel clusters that read when displayed around 38 by 13 game pixels. Center the oval on a genuinely transparent RGBA canvas with clear transparent margin around all sides. The darkness of the shadow should come from colored pixels with varying alpha. Include no character, floor, background color, glow, outer line, text, checkerboard, or other shapes.

</details>
