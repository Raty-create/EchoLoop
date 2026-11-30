# EchoLoop 환경 아트

## 구멍 함정 타일

[구멍 함정 아틀라스](../assets/lab_pit_tiles.png)는 320×240 RGBA PNG입니다. EchoLoop의 맵 한 칸과 같은 40×40픽셀 타일 47개를 8열에 배치했습니다. 테두리 바깥은 투명해서 스테이지 바닥 위에 얹을 수 있습니다.

현재 칸에 인접한 구멍의 방향을 더해 해당 마스크의 칸을 선택합니다. 상·우·하·좌는 각각 `1`, `2`, `4`, `8`입니다. 우상·우하·좌하·좌상은 각각 `16`, `32`, `64`, `128`이며, 대각선을 이루는 두 변도 구멍일 때만 그 값을 더합니다. 예를 들어 `0`은 단독 구멍, `10`은 양옆이 이어진 구간, `255`는 구멍 내부입니다.

```text
  0   1   2   3   4   5   6   7
  8   9  10  11  12  13  14  15
 19  23  27  31  38  39  46  47
 55  63  76  77  78  79  95 110
111 127 137 139 141 143 155 159
175 191 205 207 223 239 255   —
```

행과 열은 왼쪽 위부터 0으로 셉니다. pico2d의 `clip_draw`에 전달하는 소스 사각형은 `(열 × 40, (5 − 행) × 40, 40, 40)`입니다.

내장 ImageGen으로 원본을 만들고, 그 이미지에서 테두리와 안쪽 면을 추출해 이어지는 변의 픽셀을 맞췄습니다.

<details>
<summary>구멍 함정 생성 프롬프트</summary>

> Use case: stylized-concept
>
> Asset type: source artwork for modular pit hazard tiles in EchoLoop, a low top-down 2.5D pixel-art industrial laboratory escape game.
>
> Primary request: one square opening cut through the laboratory's steel floor into a deep, dark shaft. All four sides are straight with restrained stepped steel cut edges, a beveled lip and a few small recessed bolts. There is genuine depth on the inner walls, with short descending bands ending in a near-black blue void.
>
> Composition: a single centered square pit in a square canvas, viewed directly overhead, aligned to the image axes. The rectangular opening extends about from x=14% to 86% and from y=14% to 86%, with equal margins and exact right-angle corners. Very long straight wall segments across each side, edge details are small and understated. Outer floor is flat muted slate olive-gray steel. The central 42% of the canvas is a nearly uniform dark navy void, with extremely subtle diffuse tonal variation and no marks. Near and far lips differ slightly in highlight and depth, but the square silhouette is rigid. Keep the whole shape in-frame. This is a production source to crop into repeatable corners, edges and center tiles.
>
> Style: crisp, mature low-resolution top-down game pixel art, compact deliberate pixel clusters, soft cyan-gray reflections on cool green steel, limited palette of blue charcoal, navy black and brushed gray. The recess reads clearly at a 40-pixel game tile scale.
>
> Avoid: frame around the canvas, text or symbols, warning stripes, characters, props, diagonal perspective, perspective convergence, floor tiling seams in the surrounding floor, rubble spilling outside, glowing center, visible bottom, ornamental edge features, water, spikes.

</details>


## 구역별 벽 랜턴

내장 ImageGen으로 [벽 랜턴 아틀라스](../assets/lab_wall_lanterns.png)를 만들었습니다. 실험동의 법랑 벽등, 기록 보관소의 황동 랜턴, 냉각실의 청록 방수등, 공방의 보호망 작업등, 물류 구역의 복숭아빛 격자등, 코어실의 연보라 차폐등을 사용합니다. 노출된 벽 앞면에 달고 빛은 등 주변과 그 아래 바닥에 따로 그립니다.

랜턴과 열린 출구는 위치와 높이를 가진 광원입니다. 벽과 고정 설비의 바닥 그림자는 광원별로 한 번 계산해 저장합니다. 플레이어, 분신, 스위치 문은 광원 범위에 들어왔을 때만 움직이는 그림자에 반영합니다. 캐릭터는 머리·몸통·다리의 외곽선을 바닥에 투영하고 걸음 주기에 맞춰 발의 위치를 바꿉니다. 발밑에는 약한 접촉 그림자를 그립니다. 광원의 다섯 지점에서 투영하면 발 가까이에서는 윤곽이 모이고, 멀리 떨어진 그림자 끝에서는 퍼집니다.

냉각실의 두 환기팬은 화면에 그리는 날개와 투영하는 그림자에 같은 각도를 사용합니다. [환기팬 금속 프레임](../assets/lab_vent_fan.png)은 내장 ImageGen으로 만들었습니다.

<details>
<summary>환기팬 프레임 생성 프롬프트</summary>

> Use case: stylized-concept. One original compact industrial ventilation fan housing sprite for EchoLoop, a low-top-down pixel-art time lab. Genuine transparent RGBA with generous empty outer margins. North-up orthographic, front-facing with a tiny visible top lip, roughly square, housing only. Squared dark graphite and blue-petrol steel flange with four large restrained corner fasteners, a round wide shallow recessed circular fan chamber covering most of the center with concentric worn steel rings. The central chamber should be completely empty and smoothly dark charcoal, so separately animated blades can be composited inside it. No blade, grille, safety cross, turbine, motor axle, text, letters, labels, glow, floor or shadows outside the silhouette. Moody and hand-shaped industrial pixel clusters, legible at 27 by 27 game pixels, matches an underground coolant plant or turbine room.

</details>

<details>
<summary>벽 랜턴 생성 프롬프트</summary>

> Use case: stylized-concept. Six original small WALL-MOUNTED LANTERN sprites for EchoLoop, a moody low-top-down 2D pixel-art underground time laboratory. A full-width landscape 3:2 component atlas consisting of exactly 3 columns by 2 rows of equal square cells. One complete sconce centered in each cell with 12 percent genuinely transparent RGBA gutter; no art beyond the six isolated props. Orthographic SOUTH facing front elevations, all upright, a very slight visible top mounting bevel, no perspective rotation. Readable coherent chunky pixel shapes at a target of 13–24 game pixels. Each light has a visible lit glass lens INSIDE its fixture, softly saturated and pale, with no glow outside the hardware silhouette. Top left: clinical pale sage and ivory enamel oblong wall light, frosted champagne-white lens. Top middle: dark aubergine archive antique brass rectangular lantern with honey amber lens and two rails. Top right: deep teal steel submarine-style watertight octagonal fixture with an aqua porthole and steel bars. Bottom left: olive steel workshop caged work light, muted honey-yellow glass with dark crossed protective grid, squat profile. Bottom middle: freight bulkhead wall light in worn russet and gray housing with ribbed warm peach lens and side hooks. Bottom right: graphite-blue ceramic reactor wall luminaire, compact rounded violet aperture flanked by cold indigo side fins, pale lilac center. Small purposeful utilitarian designs consistent with retro-industrial lab. No text, logo, wire trailing outside, background, ground, shadow, or unconnected highlights. Render crisp steel construction, strong silhouettes, restrained luminance.

</details>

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

내장 ImageGen으로 [구역별 바닥](../assets/lab_zone_floors.png)과 [대표 설비](../assets/lab_zone_equipment.png)를 생성했습니다. 공간에 따라 조명과 배경 사물의 움직임을 다르게 구성하는 데 Graytail의 개발 일지를 참고했습니다. [Concode 개발 일지](https://steamcommunity.com/app/2888960/announcements/)

### 실험동 바닥과 구역별 벽

실험동 입구는 [전용 에폭시 바닥](../assets/lab_entry_floor.png)을 사용하고 매립 레일은 설비가 놓인 줄에 띄엄띄엄 배치합니다. [벽 상판](../assets/lab_zone_wall_caps.png)과 [벽 앞면](../assets/lab_zone_wall_fronts.png)은 여섯 구역에 각각 맞는 재료를 사용합니다. 노출된 옆면의 모서리에 명암을 더해 통로 경계를 읽을 수 있게 했습니다. 세 이미지는 내장 ImageGen으로 제작했습니다.

<details>
<summary>실험동 바닥과 벽 생성 프롬프트</summary>

> Use case: stylized-concept. Original seamless floor material for stage 1 of EchoLoop, an underground experimental time research facility, overhead orthographic 2D pixel art video game. One completely full-bleed SQUARE material texture, no atlas divisions, no frame. Matte cool gray-green epoxy clean-room floor, subtly desaturated eucalyptus with a few lighter adjoining engineered anti-slip panels. A restrained dark graphite recessed service channel with twin narrow muted mint cable guide stripes crossing straight horizontally near one third of the image, a straight slim crosswise panel joint, subtle wear near a few maintenance fasteners. Use broad low-contrast fields, distinct precise manufacturing seams, sparse clean pixel clusters. Keep most floor open and quiet for small character and key gameplay. Seamless edges repeat with the same alignment, no tiles or slabs shaped like stones, no speckled aggregate, brick, masonry, cobblestone, rugs, isolated props, words, perspective or shadows. Looks clinical, technical and subtly aged, not a plaza. RGB.

> Use case: stylized-concept. Original architectural WALL CAP / TOP SURFACE material atlas for EchoLoop. All six are flat upward-facing wall top surfaces, bright enough to give height against flooring, exactly stationary orthographic full-bleed metal/cement materials without shading as a standalone box. 1 smooth baked enamel slabs with sage sealing seams and countersunk fasteners; 2 broad purple-gray archive cover plates with rare brass fastening plates; 3 joined blue-gray waterproof steel with bolted gaskets; 4 olive worn steel bracing and inset ochre mechanical strips; 5 faded red-brown insulated cladding with gray corner rails; 6 slate-indigo reactor ceramic blocks with restrained violet insulating seams. Exactly 3 columns by 2 rows of identical square cells, landscape 3:2 full-bleed, aligned to exact thirds and halves, no gutters, blank spaces or labels. These are six separate full-bleed square textures for matching research-lab areas, not little objects on backgrounds. Identity order, top left to bottom right: 1 CLEAN LAB, desaturated pale warm gray enamel with washed sage-green trim; 2 RECORDS ARCHIVE, dark muted graphite aubergine powder-coated metal with brass details; 3 COOLING PLANT, oxidized deep petrol-blue waterproof steel with blue-green fittings; 4 WORKSHOP, dull olive paint and dark forged steel with muted ochre wear; 5 FREIGHT, worn rust-orange composite sheet and matte dark steel with warm gray structure; 6 REACTOR, indigo ceramic shielding with charcoal titanium and restrained cool-violet detailing. Crafted premium authored pixel art, readable at around 40 game pixels per tile; sparse chunky pixel clusters, deliberate broad planes, horizontal edges can meet side-to-side without a dramatic seam. No text, logos, scenery, characters, shadows beyond the texture, perspective diagonals, bloom or transparency. Opaque RGB.

> Use case: stylized-concept. Original architectural SOUTH VERTICAL WALL FACE material atlas for EchoLoop. Show six flat straight-on front elevation textures with a narrow highlight at the very top and clear dark material separation below it. These facades will be compressed to 15 game pixels high, so emphasize strong broad metal shapes, small subdued practical highlights, and readable pixel silhouettes. 1 sage-sealed warm gray enamel with clean vertical panel breaks and discreet floor trunking; 2 dark mulberry graphite wall with horizontal bands and slender archive vents; 3 deep teal vertical radiator ribs and wet fittings; 4 dark olive industrial bracing with ochre braces and occasional muted rivets; 5 dark russet corrugated loading-dock panel with a pale safety kick strip; 6 dark graphite indigo shield plates with slim pale-violet power seams. Exactly 3 columns by 2 rows of identical square cells, landscape 3:2 full-bleed, aligned to exact thirds and halves, no gutters, blank spaces or labels. These are six separate full-bleed square textures for matching research-lab areas, not little objects on backgrounds. Identity order, top left to bottom right: 1 CLEAN LAB, desaturated pale warm gray enamel with washed sage-green trim; 2 RECORDS ARCHIVE, dark muted graphite aubergine powder-coated metal with brass details; 3 COOLING PLANT, oxidized deep petrol-blue waterproof steel with blue-green fittings; 4 WORKSHOP, dull olive paint and dark forged steel with muted ochre wear; 5 FREIGHT, worn rust-orange composite sheet and matte dark steel with warm gray structure; 6 REACTOR, indigo ceramic shielding with charcoal titanium and restrained cool-violet detailing. Crafted premium authored pixel art, readable at around 40 game pixels per tile; sparse chunky pixel clusters, deliberate broad planes, horizontal edges can meet side-to-side without a dramatic seam. No text, logos, scenery, characters, shadows beyond the texture, perspective diagonals, bloom or transparency. Opaque RGB.

</details>

<details>
<summary>구역별 바닥과 설비 생성 프롬프트</summary>

> Use case: stylized-concept. Production atlas of six ORIGINAL floor textures for EchoLoop, a low top-down pixel-art time research bunker. Exactly 3 columns by 2 rows of six square cells in a 3:2 full-bleed canvas, exactly equal width and height, edges aligned; no crop, gutters, labels, separating bars, or margins. Every cell is a DIFFERENT material repeated seamlessly with itself on all four edges. Orthographic from directly above, strict unrotated ground only, shapes at 40px tile scale, sparse coherent pixel clusters, quiet fine details and deliberate outlines. Make the six materials distinct in pattern and palette while keeping character and gold keys readable. TOP left: warm sand-gray terrazzo with large off-white inset rectangular circulation pavers and wear along seams, reception. TOP middle: aubergine charcoal smooth anti-static raised floor, recurring muted plum square panel grid and subtle copper corner pins, archives. TOP right: blue-petrol wet sealed metal slabs with a dark transverse ribbed drainage groove, irregular subtle wet patches, coolant plant. BOTTOM left: warm desaturated olive and ochre cast steel service plates, clearly broad embossed ribs and worn edges, workshop. BOTTOM middle: burnt umber clay-brown concrete divided by long pale warm gray aggregate strips, chipped slab edges, freight. BOTTOM right: deep blue-violet ceramic panels with restrained periodic midnight-purple inlaid circuits and a hairline dusty indigo seam, reactor. Low to medium contrast within each tile, distinct pattern size, broad atmosphere, original premium pixel-art RPG production craft. NO large objects, direction arrows, diagonal diamonds, text, glow, windows or scenery. Opaque RGB.

> Use case: stylized-concept. ORIGINAL isolated prop atlas for EchoLoop, moody low top-down orthographic 2.5D pixel art in an underground time laboratory. Canvas exactly 3 columns × 2 rows of six equal square cells, 3:2 aspect ratio, genuine transparent RGBA. One complete prop per cell with at least 8% transparent gutter, no duplicated props or silhouettes crossing cells. Axes straight on with front and top visible, architecture-friendly, no dramatic perspective. Designed for 45 to 100 pixel high in-game sprites, intentional chunky pixel clusters, industrial wear and restrained metal details, dark outlines and strong silhouettes. TOP LEFT: cream enamel angled reception terminal with an amber CRT, long two-tier console and reddish upholstered back, bronze base. TOP MIDDLE: purple graphite archive cabinet with a bank of recessed tape spools, magenta status rows and dark slate drawers, upright. TOP RIGHT: blue-green upright coolant tank with transparent circular glass front, aqua liquid and pipes, squat radiator bolted to one side; tank is one object. BOTTOM LEFT: heavy olive/ochre hydraulic workbench with visible hydraulic arm and brass flywheel, wide, no loose props. BOTTOM MIDDLE: orange-brown freight pallet with one strapped group of yellow and charcoal industrial crates, top panels and worn lower skids. BOTTOM RIGHT: tall midnight-blue reactor column with three purple-blue energy windows, pale steel frame and broad dark pedestal. Same slightly from northwest lighting. No background, floor surfaces, glow outside silhouettes, text, letters, numbers, markers, or shadows outside props.

</details>

## 여닫이 방폭문

내장 ImageGen으로 [여닫이 방폭문 아틀라스](../assets/lab_hinged_doors.png)를 생성했습니다. 문짝 앞면과 뒷면을 경첩 기준으로 회전시키고, 문틀과 문턱은 고정합니다. 일반 문과 이동 벽은 기존 개방 진행량을 회전 각도에 적용합니다. 통로를 다 열면 경첩 쪽 표시등이 주황색에서 민트색으로 바뀝니다.

<details>
<summary>방폭문 생성 프롬프트</summary>

> Use case: stylized-concept. Original production component atlas for ECHOLOOP, a moody low-top-down pixel-art game in a submerged brutalist time laboratory. Square 2-by-2 grid with four equal quadrants, truly transparent RGBA, no text and no scenery, individual components centered with generous transparent gutters. Strongly crafted steel with restrained teal-gray, old copper, muted ochre, visible bolt heads, graphic low resolution pixel clusters, readable at 40 game pixels. Upper left: a WIDE rectangular texture of the FRONT FACE of one heavy HINGED swing door only, straight flat head-on orthographic projection with no visible side, no top, no surrounding frame, exactly axis-aligned rectangular extents, ratio near 1.7:1, gunmetal panels with an inset dark band, short muted ochre hazard stripe at lower edge and one solid compact brass mechanical latch toward the RIGHT end, worn gray metal outline. Upper right: same dimensions and exact silhouette, the BACK face with sparse industrial rib detail and the latch toward LEFT. Lower left: one narrow, unusually robust wall-mounted HINGE JAMB with two large copper hinge knuckles and one empty dark slot for a status lamp, as a complete upright metal post viewed orthographic low top-down, top visible and front visible, straight axis-aligned. Lower right: one slim low industrial threshold floor rail in graphite steel and a couple of bronze bolts, horizontal 5:1 silhouette, directly overhead. Mood and palette coordinated across the four. No cast shadows, glow, text, names, watermarks, separators, or extra objects. Architectural swing door, no sliding mechanism.

</details>

## 벽 높이와 원근 레이어

스테이지 1~6의 벽은 상판과 남쪽 전면을 나누어 그립니다. 벽과 설비, 플레이어, 분신은 각각 바닥에 닿는 위치에 따라 겹칩니다. 정적 벽의 그림자는 타일맵을 바탕으로 생성합니다.

내장 ImageGen으로 [벽 아틀라스](../assets/lab_depth_tiles.png), [시간 연구소 설비](../assets/lab_depth_equipment.png), [저대비 바닥과 통로 표시](../assets/lab_depth_floor.png)를 생성했습니다. 통로 표시는 타일맵에서 문과 이동 벽의 방향을 읽어 자동으로 그립니다. Graytail의 2.5D 원근과 조명은 시각적 방향을 잡는 데 참고했습니다. [Graytail Steam](https://store.steampowered.com/app/2888960/Graytail/) · [Concode 개발 일지](https://steamcommunity.com/app/2888960/announcements/)

<details>
<summary>벽, 바닥, 설비 생성 프롬프트</summary>

> Use case: stylized-concept. Production texture atlas for EchoLoop, an original low-top-down 2D pixel-art game about a brutalist underground time research station. EXACT layout: 3 columns by 2 rows of identical square cells, wide 3:2 aspect ratio, six cells fill the full canvas shore to shore without gutters, no grid outlines, labels, or borders. Top row three seamless square floor tiles: fine-grained worn dark slate teal terrazzo, same material with sparse ochre scratches, same material with a small recessed steel drainage strip. Same teal floor colors along all four edges across all three tiles. Bottom row from left: same teal floor, subtly shaded just at the north edge; a continuous wall upper cap of mineral blue-gray board-formed concrete with occasional irregular embedded steel, north-west lighting on wear and cracks, full-bleed; an uninterrupted SOUTH-FACING deep vertical wall facade with pale worn cap line, blue charcoal ribbed steel/concrete face, subtle warm oxidation, crisp cut horizontal edges, full-bleed. The facade is a wall texture, not a standalone block; it repeats horizontally. Ink-blue shadows, slate and pale cement, sparse warm ochre inlays. Polished authored pixel clusters, strong dark/light plane separation while avoiding noisy microtexturing. Legible and distinct at 40px per tile. Strict straight-on orthographic low top-down axis aligned textures with no diagonal isometric edges. No text, lettering, scenery, characters, margins, light bloom, or transparency.

> Use case: stylized-concept. Production sprite atlas for EchoLoop, an original low top-down time-research facility. Exact 3 columns by 2 rows of equal square cells, one fully isolated prop per cell centered, generous transparent gutters, genuine transparent alpha background. Fixed north-up orthographic low-top-down 2.5D camera, tops visible and south-facing vertical sides clearly visible; no diagonal isometric diamonds, each prop casts no separate drop shadow, same north-west light. Original atmospheric, tightly authored 32-bit pixel art with legible silhouettes at 40–70 px. Worn deep navy steel, bone white enamel, tarnished copper, amber and dim cyan instruments. TOP ROW: one upright rack of stacked old oscilloscopes with amber glass; one compact ivory-and-copper transformer with ribbed housing and bent conduits; one upright graphite temporal diagnostic column with thin cyan glass. BOTTOM ROW: a shallow squat coolant manifold with pale ceramic pipes; two bundled copper cable coils and a service case; a small industrial rolling cabinet with slate panels and a warm indicator. Small intentional chunky pixel clusters, clear highlights, strong form and material separation. No dividers, floor tiles, scenes, logos, writing, other props, or text.

> Use case: stylized-concept. Original production FLOOR TEXTURES for EchoLoop, a sober low top-down time-research facility in a concrete bunker. Exact 3:2 canvas with 3 columns by 2 rows of equal square cells, full bleed with no lines dividing the six cells. Only flat ground orthographic, no objects with height. Render as a deliberately restrained 40x40 pixel texture enlarged with nearest-neighbor per cell, not HD detail. Keep at least 85 percent of each tile almost smooth and low contrast: broad cloudy patches of dark blue gray/iron teal terrazzo, few coherent worn clusters and faint warm flecks; use about 5 close shades, no grain, no stippling, no salt-and-pepper pixels, no visual noise. Match all four boundary colors tile to tile. First three top row cells are mutually seamless: same material plain slab, same material with a short subtle irregular hairline joining two broad paint stains, same material with one SMALL flush drain inset centered (dark grate occupying no more than a quarter of tile width). Bottom row left repeats plain slab with a shallow dark navy shadow from top edge fading into SAME floor. Bottom row middle is the same floor with a slightly worn pair of narrow, broken ochre painted lane stripes along the center, horizontal across it, muted and desaturated. Bottom row right is that same floor with equivalent vertical lane stripes. Crisp 16-bit shape clusters at actual 40px tile scale. No giant marks, no borders, bevels, words, lettering, emblems, furniture or perspective. Standard opaque RGB.

</details>

## 지하 연구소 개편

Graytail의 원근과 조명에서 공간감을 만드는 방식을 살펴봤습니다. EchoLoop는 2D 맵에 월드 좌표 기준 조명을 합성하고, 각 구역의 벽에 관측 장비·배전반·시간 동기화 코일을 배치합니다. [Graytail Steam](https://store.steampowered.com/app/2888960/Graytail/) · [Concode 개발 업데이트](https://steamcommunity.com/app/2888960/allnews/)

내장 ImageGen으로 생성한 [콘크리트 벽과 바닥](../assets/lab_bunker.png), [퍼즐 오브젝트](../assets/lab_bunker_objects.png), [벽 장비](../assets/lab_bunker_landmarks.png)를 스테이지 1~3에 사용합니다.

<details>
<summary>지하 연구소 생성 프롬프트</summary>

> Use case: stylized-concept. Create an original production environment atlas for EchoLoop, a low-top-down 2D industrial time research station built into a subterranean concrete bunker. Landscape 3:2, exact 3 columns by 2 rows, six equal square cells completely filling the image, no gutters or borders between cells. Readable at 40px each; hand-painted pixel clusters with selective, nonuniform detail, restrained desaturated mineral teal and graphite, muted chalk green and worn pale limestone for surfaces. Top row all three variants of the SAME seamless continuous dark petrol-gray cast-concrete walkway: plain subtly mottled aggregate; same material with faint irregular hairline cracks and some scratches; same floor with a SMALL flush brass drainage grate off-center. MATCH ALL FOUR EDGE COLORS between each floor tile using identical dark teal gray at the edges so a room looks like a continuous floor, no square grid outline, no bevel on floors. Bottom row: same floor with a soft architectural contact shadow falling from the north edge, a mass of pale moss-gray slab concrete capping a thick wall with worn chipped edges, and matching wall piece with a pale top occupying upper 58 percent and a dark SOUTH-facing deep side with mineral streaks and inset narrow copper conduit in lower 42 percent. Wall tiles fill the entire cell; solid masonry architectural depth, sober cinematic material lighting, original visual identity. Uniform orthographic square tile grid. No lettering, glow, character, diagonal isometric tile, margins or extra elements.

> Use case: stylized-concept. Original tightly art-directed EchoLoop game sprite atlas for a subterranean time research bunker. Transparent RGBA, exact four-column by three-row equal square grid; one isolated centered prop per cell, wide transparent gutters, no dividers. Low top-down orthographic with visible south-facing relief, richly hand-rendered HD pixel art, worn olive-gray concrete housings and graphite enamel, brass and oxidized copper trim, a small crisp screen or practical indicator where relevant. Legible at 40px. Row 1: numbered by position only, horizontal closed amber-striped blast gate; exact matching horizontal open gate with only side jambs and lintel and a transparent opening; vertical closed north-south brass-ribbed armored gate; matching vertical open gate with end jambs and transparent passage. Row 2: three nearly identical horizontal golden ward keys for a gentle float animation; a compact unlit bronze pressure plate. Row 3: same pressed pressure plate with a clear turquoise light; closed circular vault hatch on a graphite square base; same exit hatch with a clear luminous mint core; a compact square trench of four steel spikes with restrained copper-red edges. Strong state silhouettes, subtly weathered industrial surfaces, no extra prop, no writing, no scene or floor, true transparent background.

> Use case: stylized-concept. Original transparent three-sprite atlas for an atmospheric low-top-down 2D pixel-art game named EchoLoop, inside a subterranean time research bunker. Exact 3-column one-row layout, one fully isolated horizontal wall-mounted landmark per square cell, generous transparent gutter. All assets are wide and shallow, orthographic top surfaces with front bevels, roughly 3:1 silhouettes. Left: observation station with long worn olive steel chassis and three lit warm amber instrument windows. Middle: heavy power distribution station with weathered brass cable bundles, chipped slate housing, little turquoise control lights. Right: unusual original time-synchronization array, a row of four flattened chunky steel coils in a warm copper cage, dim blue glow at its center. HD pixel art selective detail and hand painted materials, worn concrete and metal, desaturated heritage industrial color palette. Designed to be placed on top of an already solid two or three tile wall strip, so every object fits its clear wide silhouette. No floors, no characters, no labels, numbers, writing, scenery, or backgrounds. Genuine transparent RGBA.

</details>

## 초기 연구소 아틀라스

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
