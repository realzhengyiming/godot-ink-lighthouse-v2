# Floating House — Lighthouse Pipeline Scene

独立于灯塔的木屋场景：同一套深蓝纸海 + 墨线后期 + 动态岸浪。

## 预览

<p align="center">
  <img src="renders/ink-floating-house-lighthouse-pipeline.png" alt="浮动木屋灯塔管线渲染" width="420" />
</p>

参考图：`references/floating-house-style-reference.png`

## 运行

- 双击 `RUN_LOOKDEV_CYCLE.bat`，用 `←` / `→` 切换：灯塔 → 木屋 → 茶室 → 风车 → 温泉 → 热气球
- 或 `RUN_HOUSE_LIGHTHOUSE_PIPELINE.bat` / `RUN_HOUSE_SCENE3.bat` 直接进木屋
- 渲染：`RENDER_HOUSE.bat`

灯塔场景不受影响，仍用原来的 `RUN_PREVIEW.bat` / `main.tscn`。

额外四个小岛场景共用 `scripts/ink_diorama_scene.gd`：`scene_01_teahouse` … `scene_04_balloon`。

## 做法

```text
tools/build_house_model.py
        ↓
assets/floating_house_v1.glb
        ↓
scripts/house_lighthouse_pipeline.gd
        ↓
复用 illustration_surface / ocean_paper / ink_postprocess
+ raft_shoreline_field 驱动的动态岸浪
```

### 重新生成模型

```powershell
& "C:\Program Files\Blender Foundation\Blender 4.4\blender.exe" `
  --background `
  --python tools\build_house_model.py `
  -- assets\floating_house_v1.glb

python tools\generate_raft_shoreline_field.py
```
