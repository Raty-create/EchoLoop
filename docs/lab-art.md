# EchoLoop 환경 아트

## 구역별 벽 랜턴

벽 랜턴은 노출된 벽면에 입체 모델로 그립니다. 구역마다 랜턴의 높이와 색이 달라지며 등 주변과 아래쪽 바닥을 밝힙니다.

랜턴과 열린 출구는 위치와 높이를 가진 광원입니다. 벽과 고정 설비의 바닥 그림자는 광원별로 한 번 계산해 저장합니다. 플레이어, 분신, 스위치 문은 광원 범위에 들어왔을 때만 움직이는 그림자에 반영합니다. 캐릭터는 머리·몸통·다리의 외곽선을 바닥에 투영하고 걸음 주기에 맞춰 발의 위치를 바꿉니다. 발밑에는 약한 접촉 그림자를 그립니다. 광원의 다섯 지점에서 투영하면 발 가까이에서는 윤곽이 모이고, 멀리 떨어진 그림자 끝에서는 퍼집니다.

냉각실의 환기팬은 벽에 고정된 입체 프레임에 들어갑니다. 화면에 그리는 날개와 투영하는 그림자가 같은 각도로 회전합니다.

## 벽에 매립된 클리어 출구

각 스테이지의 출구는 벽 앞에 있는 `E` 타일에 배치합니다. 열쇠를 얻으면 문짝 두 장이 양쪽으로 물러납니다. 스테이지 3과 6은 각성 분신을 함정으로 유인하는 조건까지 충족해야 열립니다. 문 안의 빛과 문턱 아래 바닥에 닿는 빛은 서서히 강해지고 서로 다른 속도로 움직입니다.

내장 ImageGen으로 [벽 출구 아틀라스](../assets/lab_wall_exits.png)를 만들었습니다. 법랑 자동문, 황동 모서리 문, 팔각 방수문, 공방 보강문, 화물 도크 문, 원형 차폐문 순서입니다.

<details>
<summary>벽 출구 생성 프롬프트</summary>

> Use case: stylized-concept. Original production sprite atlas for EchoLoop, a low top-down underground time-research laboratory pixel-art game. EXACT 3 columns by 2 rows of six square cells, wide 3:2 canvas, one centered enclosed wall-mounted exit DOOR in each cell, complete isolated silhouettes, ample 8–10 percent genuinely transparent RGBA gutter on all sides; no floor strips, background or drop shadows. Consistent straight-on SOUTH facing front elevations, with a small visible shallow top rim, straight edges and no vanishing point. All six doors are CLOSED, with a clearly identifiable centered box-shaped moving double door slab, two panels meeting at a vertical seam. The interior moving panel is straight rectangular and relatively narrow, approximately middle 53 percent of the whole sprite in width and 70 percent in height. Give each door unique enclosing frame silhouette and materials, retain a crisp dark panel/outer frame seam so the panel can be independently animated at 48–64 game pixels. TOP LEFT: cleanroom square automatic double door, pale warm gray enamel, desaturated green reeds and dark glass viewing slits. TOP MIDDLE: records archive door, chamfered upper corners of outer frame, dark plum powder-coated steel and distinctive brass corner fixtures. TOP RIGHT: coolant plant bulkhead, large octagonal outer frame in oxidized deep petrol teal blue steel, bolts, ribbed gasket and simple dark metal slab. BOTTOM LEFT: maintenance workshop gate, open industrial A-frame gussets forming a square silhouette, olive forged steel and muted yellow bracing, ribbed central moving slab. BOTTOM MIDDLE: freight dock portal with a broad raised gray lintel flanked by rust red corrugated frame shoulders, worn warm metal shipping doors, pale kick strips. BOTTOM RIGHT: a reactor containment door with a circular heavy indigo-blue ring BEHIND a rectangular graphite moving slab, luminous-looking violet ceramic inlay built into the ring but NO emitted glow. Premium hand-shaped pixel clusters, controlled material texture, strong readable forms under top-left light. No writing, text, logos, labels, people, scenery, other props or gutters colored in.

</details>

## 스테이지별 연구소 구역

| 스테이지 | 구역 | 환경 연출 |
| --- | --- | --- |
| 1 | 실험동 입구 | 무광 에폭시, 매립 케이블 레일, 접수 단말의 화면 주사선 |
| 2 | 기록 보관소 | 자주색 정전기 방지 바닥, 회전하는 테이프 릴과 상태등 |
| 3 | 냉각실 | 배수로가 있는 청록 금속 바닥, 흐르는 냉각수와 탱크 기포 |
| 4 | 정비 공방 | 리브 가공한 철판 바닥과 유압 작업대의 불꽃 |
| 5 | 물류 구역 | 적갈색 적재 통로, 화물 상자와 점멸 표시등 |
| 6 | 시간 코어실 | 남보라색 회로 바닥, 에너지 수로와 코어의 맥동 |

맵의 `O`는 구역 대표 설비, `o`는 보조 설비, `~`는 냉각수 또는 에너지 수로입니다. 세 타일은 AABB 통과 판정에 포함됩니다. 바닥은 세 타일 크기로 반복하며 물결과 설비 동작은 월드 좌표에 고정됩니다.

내장 ImageGen으로 [구역별 바닥](../assets/lab_zone_floors.png)을 생성했습니다. 대표 설비와 보조 설비는 구역별 색과 움직임을 적용한 입체 모델을 사용합니다. 공간에 따라 조명과 배경 사물의 움직임을 다르게 구성하는 데 Graytail의 개발 일지를 참고했습니다. [Concode 개발 일지](https://steamcommunity.com/app/2888960/announcements/)

### 실험동 바닥과 구역별 벽

실험동 입구는 [전용 에폭시 바닥](../assets/lab_entry_floor.png)을 사용하고 매립 레일은 설비가 놓인 줄에 띄엄띄엄 배치합니다. [벽 상판](../assets/lab_zone_wall_caps.png)과 [벽 앞면](../assets/lab_zone_wall_fronts.png)은 여섯 구역에 각각 맞는 재료를 사용합니다. 노출된 옆면의 모서리에 명암을 더해 통로 경계를 읽을 수 있게 했습니다. 세 이미지는 내장 ImageGen으로 제작했습니다.

<details>
<summary>실험동 바닥과 벽 생성 프롬프트</summary>

> Use case: stylized-concept. Original seamless floor material for stage 1 of EchoLoop, an underground experimental time research facility, overhead orthographic 2D pixel art video game. One completely full-bleed SQUARE material texture, no atlas divisions, no frame. Matte cool gray-green epoxy clean-room floor, subtly desaturated eucalyptus with a few lighter adjoining engineered anti-slip panels. A restrained dark graphite recessed service channel with twin narrow muted mint cable guide stripes crossing straight horizontally near one third of the image, a straight slim crosswise panel joint, subtle wear near a few maintenance fasteners. Use broad low-contrast fields, distinct precise manufacturing seams, sparse clean pixel clusters. Keep most floor open and quiet for small character and key gameplay. Seamless edges repeat with the same alignment, no tiles or slabs shaped like stones, no speckled aggregate, brick, masonry, cobblestone, rugs, isolated props, words, perspective or shadows. Looks clinical, technical and subtly aged, not a plaza. RGB.

> Use case: stylized-concept. Original architectural WALL CAP / TOP SURFACE material atlas for EchoLoop. All six are flat upward-facing wall top surfaces, bright enough to give height against flooring, exactly stationary orthographic full-bleed metal/cement materials without shading as a standalone box. 1 smooth baked enamel slabs with sage sealing seams and countersunk fasteners; 2 broad purple-gray archive cover plates with rare brass fastening plates; 3 joined blue-gray waterproof steel with bolted gaskets; 4 olive worn steel bracing and inset ochre mechanical strips; 5 faded red-brown insulated cladding with gray corner rails; 6 slate-indigo reactor ceramic blocks with restrained violet insulating seams. Exactly 3 columns by 2 rows of identical square cells, landscape 3:2 full-bleed, aligned to exact thirds and halves, no gutters, blank spaces or labels. These are six separate full-bleed square textures for matching research-lab areas, not little objects on backgrounds. Identity order, top left to bottom right: 1 CLEAN LAB, desaturated pale warm gray enamel with washed sage-green trim; 2 RECORDS ARCHIVE, dark muted graphite aubergine powder-coated metal with brass details; 3 COOLING PLANT, oxidized deep petrol-blue waterproof steel with blue-green fittings; 4 WORKSHOP, dull olive paint and dark forged steel with muted ochre wear; 5 FREIGHT, worn rust-orange composite sheet and matte dark steel with warm gray structure; 6 REACTOR, indigo ceramic shielding with charcoal titanium and restrained cool-violet detailing. Crafted premium authored pixel art, readable at around 40 game pixels per tile; sparse chunky pixel clusters, deliberate broad planes, horizontal edges can meet side-to-side without a dramatic seam. No text, logos, scenery, characters, shadows beyond the texture, perspective diagonals, bloom or transparency. Opaque RGB.

> Use case: stylized-concept. Original architectural SOUTH VERTICAL WALL FACE material atlas for EchoLoop. Show six flat straight-on front elevation textures with a narrow highlight at the very top and clear dark material separation below it. These facades will be compressed to 15 game pixels high, so emphasize strong broad metal shapes, small subdued practical highlights, and readable pixel silhouettes. 1 sage-sealed warm gray enamel with clean vertical panel breaks and discreet floor trunking; 2 dark mulberry graphite wall with horizontal bands and slender archive vents; 3 deep teal vertical radiator ribs and wet fittings; 4 dark olive industrial bracing with ochre braces and occasional muted rivets; 5 dark russet corrugated loading-dock panel with a pale safety kick strip; 6 dark graphite indigo shield plates with slim pale-violet power seams. Exactly 3 columns by 2 rows of identical square cells, landscape 3:2 full-bleed, aligned to exact thirds and halves, no gutters, blank spaces or labels. These are six separate full-bleed square textures for matching research-lab areas, not little objects on backgrounds. Identity order, top left to bottom right: 1 CLEAN LAB, desaturated pale warm gray enamel with washed sage-green trim; 2 RECORDS ARCHIVE, dark muted graphite aubergine powder-coated metal with brass details; 3 COOLING PLANT, oxidized deep petrol-blue waterproof steel with blue-green fittings; 4 WORKSHOP, dull olive paint and dark forged steel with muted ochre wear; 5 FREIGHT, worn rust-orange composite sheet and matte dark steel with warm gray structure; 6 REACTOR, indigo ceramic shielding with charcoal titanium and restrained cool-violet detailing. Crafted premium authored pixel art, readable at around 40 game pixels per tile; sparse chunky pixel clusters, deliberate broad planes, horizontal edges can meet side-to-side without a dramatic seam. No text, logos, scenery, characters, shadows beyond the texture, perspective diagonals, bloom or transparency. Opaque RGB.

</details>

<details>
<summary>구역별 바닥 생성 프롬프트</summary>

> Use case: stylized-concept. Production atlas of six ORIGINAL floor textures for EchoLoop, a low top-down pixel-art time research bunker. Exactly 3 columns by 2 rows of six square cells in a 3:2 full-bleed canvas, exactly equal width and height, edges aligned; no crop, gutters, labels, separating bars, or margins. Every cell is a DIFFERENT material repeated seamlessly with itself on all four edges. Orthographic from directly above, strict unrotated ground only, shapes at 40px tile scale, sparse coherent pixel clusters, quiet fine details and deliberate outlines. Make the six materials distinct in pattern and palette while keeping character and gold keys readable. TOP left: warm sand-gray terrazzo with large off-white inset rectangular circulation pavers and wear along seams, reception. TOP middle: aubergine charcoal smooth anti-static raised floor, recurring muted plum square panel grid and subtle copper corner pins, archives. TOP right: blue-petrol wet sealed metal slabs with a dark transverse ribbed drainage groove, irregular subtle wet patches, coolant plant. BOTTOM left: warm desaturated olive and ochre cast steel service plates, clearly broad embossed ribs and worn edges, workshop. BOTTOM middle: burnt umber clay-brown concrete divided by long pale warm gray aggregate strips, chipped slab edges, freight. BOTTOM right: deep blue-violet ceramic panels with restrained periodic midnight-purple inlaid circuits and a hairline dusty indigo seam, reactor. Low to medium contrast within each tile, distinct pattern size, broad atmosphere, original premium pixel-art RPG production craft. NO large objects, direction arrows, diagonal diamonds, text, glow, windows or scenery. Opaque RGB.

</details>

## 여닫이 방폭문

내장 ImageGen으로 [여닫이 방폭문 아틀라스](../assets/lab_hinged_doors.png)를 생성했습니다. 문짝 앞면과 뒷면을 경첩 기준으로 회전시키고, 문틀과 문턱은 고정합니다. 일반 문과 이동 벽은 기존 개방 진행량을 회전 각도에 적용합니다. 통로를 다 열면 경첩 쪽 표시등이 주황색에서 민트색으로 바뀝니다.

<details>
<summary>방폭문 생성 프롬프트</summary>

> Use case: stylized-concept. Original production component atlas for ECHOLOOP, a moody low-top-down pixel-art game in a submerged brutalist time laboratory. Square 2-by-2 grid with four equal quadrants, truly transparent RGBA, no text and no scenery, individual components centered with generous transparent gutters. Strongly crafted steel with restrained teal-gray, old copper, muted ochre, visible bolt heads, graphic low resolution pixel clusters, readable at 40 game pixels. Upper left: a WIDE rectangular texture of the FRONT FACE of one heavy HINGED swing door only, straight flat head-on orthographic projection with no visible side, no top, no surrounding frame, exactly axis-aligned rectangular extents, ratio near 1.7:1, gunmetal panels with an inset dark band, short muted ochre hazard stripe at lower edge and one solid compact brass mechanical latch toward the RIGHT end, worn gray metal outline. Upper right: same dimensions and exact silhouette, the BACK face with sparse industrial rib detail and the latch toward LEFT. Lower left: one narrow, unusually robust wall-mounted HINGE JAMB with two large copper hinge knuckles and one empty dark slot for a status lamp, as a complete upright metal post viewed orthographic low top-down, top visible and front visible, straight axis-aligned. Lower right: one slim low industrial threshold floor rail in graphite steel and a couple of bronze bolts, horizontal 5:1 silhouette, directly overhead. Mood and palette coordinated across the four. No cast shadows, glow, text, names, watermarks, separators, or extra objects. Architectural swing door, no sliding mechanism.

</details>

## 벽 높이와 원근 레이어

스테이지 1~6의 벽은 상판과 남쪽 전면을 나누어 그립니다. 벽과 설비, 플레이어, 분신은 각각 바닥에 닿는 위치에 따라 겹칩니다. 정적 벽의 그림자는 타일맵을 바탕으로 생성합니다.

벽 상판과 앞면의 재질은 구역별 벽 아틀라스를 사용합니다. 통로 표시는 타일맵에서 문과 이동 벽의 방향을 읽어 자동으로 그립니다. Graytail의 2.5D 원근과 조명은 시각적 방향을 잡는 데 참고했습니다. [Graytail Steam](https://store.steampowered.com/app/2888960/Graytail/) · [Concode 개발 일지](https://steamcommunity.com/app/2888960/announcements/)

## 지하 연구소 개편

Graytail의 원근과 조명에서 공간감을 만드는 방식을 살펴봤습니다. EchoLoop는 2D 맵에 월드 좌표 기준 조명을 합성하고, 각 구역의 벽에 관측 장비·배전반·시간 동기화 코일을 배치합니다. [Graytail Steam](https://store.steampowered.com/app/2888960/Graytail/) · [Concode 개발 업데이트](https://steamcommunity.com/app/2888960/allnews/)

열쇠와 발판은 같은 아틀라스를 사용합니다. 벽 장비는 걸린 위치에 맞춰 입체로 그립니다. [퍼즐 오브젝트](../assets/lab_bunker_objects.png)

<details>
<summary>지하 연구소 생성 프롬프트</summary>

> Use case: stylized-concept. Original tightly art-directed EchoLoop game sprite atlas for a subterranean time research bunker. Transparent RGBA, exact four-column by three-row equal square grid; one isolated centered prop per cell, wide transparent gutters, no dividers. Low top-down orthographic with visible south-facing relief, richly hand-rendered HD pixel art, worn olive-gray concrete housings and graphite enamel, brass and oxidized copper trim, a small crisp screen or practical indicator where relevant. Legible at 40px. Row 1: numbered by position only, horizontal closed amber-striped blast gate; exact matching horizontal open gate with only side jambs and lintel and a transparent opening; vertical closed north-south brass-ribbed armored gate; matching vertical open gate with end jambs and transparent passage. Row 2: three nearly identical horizontal golden ward keys for a gentle float animation; a compact unlit bronze pressure plate. Row 3: same pressed pressure plate with a clear turquoise light; closed circular vault hatch on a graphite square base; same exit hatch with a clear luminous mint core; a compact square trench of four steel spikes with restrained copper-red edges. Strong state silhouettes, subtly weathered industrial surfaces, no extra prop, no writing, no scene or floor, true transparent background.

</details>
