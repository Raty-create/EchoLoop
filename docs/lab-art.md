# EchoLoop 환경 아트

EchoLoop용 원본 아틀라스 세 장을 내장 ImageGen으로 생성했습니다.

- [벽과 바닥](../assets/lab_environment.png). 금속 바닥, 접촉 그림자, 벽 상판과 남쪽 벽면.
- [인터랙션 오브젝트](../assets/lab_objects.png). 가로·세로 문, 열쇠, 스위치, 출구와 가시 함정.
- [벽 설비](../assets/lab_fixtures.png). 제어 패널, 배관, 서비스 그릴.

환경의 명암과 상호작용 요소의 색 대비를 조사했습니다. [Hyper Light Drifter](https://store.steampowered.com/app/257850/Hyper_Light_Drifter/) · [CrossCode](https://www.radicalfishgames.com/presskit/sheet.php?p=crosscode) · [UNSIGHTED](https://store.steampowered.com/app/1062110/UNSIGHTED/)

## 생성 프롬프트

### 벽과 바닥

> Use case: stylized-concept. Produce a production atlas for an original 2D low-top-down pixel game, EchoLoop, a violet and graphite time research facility. Landscape 3:2 canvas divided into an exact 3-column by 2-row grid of equal square tiles, edge to edge, no gutters, margins, labels, or borders around the sheet. Strict unrotated square grid, no perspective vanishing point, coarse deliberate 16-bit pixel clusters, readable at 40 px per tile. Top row from left: three mutually compatible dark muted indigo metal floor squares: plain plate, subtle fine scuff plate, and a clearly visible recessed small grate plate. Bottom row: matching plain indigo floor square with a soft dark contact shadow cast down from the TOP edge; solid lighter violet-grey seamless wall CAP square with hardware details, filling the entire square; same wall cap but only its top 60 percent, with a darker SOUTH-facing vertical mechanical wall face filling the bottom 40 percent. Wall shapes must fill the entire cell, not standalone objects, and be horizontally repeatable. Aim at material coherence, restrained floor contrast, readable wall silhouettes and a subtle top-left key light. No glowing features, text, characters, isometric diamonds, or background scene.

### 인터랙션 오브젝트

> Use case: stylized-concept. Generate a transparent RGBA production sprite atlas for EchoLoop, an original 2D low-top-down pixel-art game in a violet graphite time-research lab. Landscape 4:3 image laid out as exactly four columns and three rows of equal square cells. 12 centered props, one per cell, each with generous alpha clearance to its cell edges. Strict axis-aligned low-top-down game artwork, coarse 16-bit pixels, designed to read at 40 pixels per cell. Row 1 left to right: closed horizontal amber-striped steel blast door viewed from front; its open counterpart with just the two short side supports and transparent walkable opening; closed vertical amber-striped steel blast door oriented north-south seen from above and slightly from the south; its open counterpart with transparent walkable opening. Row 2 left to right: three consistent animation poses of the SAME small gold key floating horizontally with teeth on right, at positions center, 2 pixels up, center; fourth cell a dark indigo rectangular pressure plate with a small inactive amber indicator. Row 3 left to right: matching pressed pressure plate with vivid cyan indicator; inactive exit floor hatch with muted violet X; active identical exit floor hatch with bright mint circular center; compact square red warning spike trap with bright steel spikes. Use visible silhouettes, subdued industrial metal, yellow for keys, cyan only for a pressed switch, mint only for the active exit, red reserved for trap. Keep everything isolated, genuinely transparent background, no floor under props, no dividers, letters, text, labels or shadows outside the props.

### 벽 설비

> Use case: stylized-concept. Generate a transparent game sprite atlas for EchoLoop's original graphite and muted violet time lab. Exactly three equally spaced square cells in one horizontal row, 3:1 canvas. One small WALL-INSET fixture centered inside each cell with wide transparent gutters: left a low rectangular violet industrial control panel with a tiny desaturated turquoise waveform screen; center a dark metal conduit panel carrying two muted copper stripes; right a recessed ventilation and service grille with three dim warm indicator pixels. Each distinct fixture is a flat projection viewed from directly above with a slight visible south bevel, made to fit inside a 40px square structural wall cap. Deliberate crisp coarse pixel-art clusters, subdued contrasts and lights, matching an indigo graphite industrial wall. No floor, no props outside the three fixtures, no label, text, border, lettering, characters, or background. Genuine transparent alpha.
