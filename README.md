# Godot Ink Lighthouse V2

这是一个独立的 Godot 4.7.1 风格渲染实验：把低模 3D 灯塔处理成深蓝纸面上的微缩建筑蚀刻插画。

## 效果预览

<p align="center">
  <img
    src="renders/ink-lighthouse-v2.png"
    alt="深蓝纸面微缩蚀刻风格灯塔最终渲染"
    width="520"
  />
</p>

### 动态岸浪

<p align="center">
  <img
    src="renders/wave-qa/wave-phases-preview.gif"
    alt="墨线风格动态岸浪预览"
    width="420"
  />
</p>

岸浪由真实岛岸距离场驱动；运行项目后还可以按住鼠标左键环绕灯塔，观察不同侧面。

当前成片：

- `renders/ink-lighthouse-v2.png`：1024 × 1536 最终图
- `renders/ink-lighthouse-v2-2x.png`：2048 × 3072 超采样原图
- `renders/ink-lighthouse-v2-static-golden.png`：加入海浪前的静态金标
- `renders/reference-vs-v2.png`：参考图与当前渲染对照
- `renders/wave-qa/wave-phases-preview.gif`：岸浪阶段预览

完整的制作方法、参数表、复用流程和常见问题已经整理在
[`STYLE_GUIDE.md`](STYLE_GUIDE.md)。

动态海浪、泡沫和水滴的实现记录在
[`WAVE_SYSTEM.md`](WAVE_SYSTEM.md)。

第二个独立场景（浮动木屋，灯塔管线）见
[`HOUSE_SCENE.md`](HOUSE_SCENE.md)。

另外四个小岛（茶室 / 风车 / 温泉 / 热气球）也走同一套墨线管线，可在 lookdev cycle 里左右切换。不影响本灯塔场景。

## 直接运行

想多个场景串着看时，双击 `RUN_LOOKDEV_CYCLE.bat`，然后用键盘：

- `←` / `→`：灯塔 → 木屋 → 茶室 → 风车 → 温泉 → 热气球
- 左上角会显示当前是第几个场景

只想体验灯塔画面时，双击 `RUN_PREVIEW.bat` 直接运行。

需要编辑工程时，双击 `OPEN_PROJECT.bat`，或在 Godot 4.7.1 中打开 `project.godot`。

预览操作：

- 鼠标左键左右拖动：相机围绕灯塔看不同侧面
- 鼠标左键上下拖动：在 15°–55° 之间调整俯视角
- 鼠标滚轮：缩放
- `R`：恢复参考构图
- `W`：显示或隐藏动态岸浪
- `Space`：暂停或继续当前浪面
- `T`：使用固定种子重新开始浪潮循环

双击 `RENDER_FINAL.bat` 会重新渲染最终 PNG。

## 开发依赖

- Godot 4.7.1 Forward+
- Blender 4.4（只在重新生成 GLB 时需要）
- Python 3.11+
- Pillow 与 NumPy：

```powershell
python -m pip install pillow numpy
```

项目已经提交运行所需的 GLB、纹理和岸线距离场；普通预览不需要先运行 Python 或 Blender。

## 技术路线

这版没有继续套用外部免费灯塔模型，而是用 `tools/build_model.py` 在 Blender 中程序化生成了专用低模模型。这样可以准确控制细长塔身、开放灯室、弧形台阶、破碎岛缘和礁石分布，也没有第三方模型授权问题。

渲染由六层组成：

1. 正交相机锁定微缩模型感，主体约占画面宽度 30%，四周保留大面积深蓝海洋。
2. 2048 × 3072 的 `SubViewport` 先渲染，再 Lanczos 缩小为 1024 × 1536。
3. `illustration_surface.gdshader` 使用柔和包裹式 Lambert 光照、物体空间断续排线和哑光材质。
4. `ink_postprocess.gdshader` 根据深度与法线分离外轮廓和内部结构线；外轮廓使用更深的蓝黑墨色，但不额外加粗。
5. 全屏纸纤维、低角度方向光和长投影共同形成安静的版画/建筑插画质感。
6. 岛岸距离场驱动较宽的断续浪脊、碰岸泡沫和低面数 3D 水滴；动态只发生在近岸，不改变大片纸面留白。

## 关键文件

- `scripts/main.gd`：场景、相机、光照、材质分配、后处理和导出
- `tools/build_model.py`：可重复生成的灯塔与岩岛模型
- `assets/lighthouse_v2.glb`：生成后的模型
- `shaders/illustration_surface.gdshader`：物体材质与排线
- `shaders/ink_postprocess.gdshader`：轮廓、结构线、纸面合成
- `shaders/ocean_paper.gdshader`：无地平线的深蓝海洋纸面

## 重新生成模型

```powershell
& "C:\Program Files\Blender Foundation\Blender 4.4\blender.exe" `
  --background `
  --python tools\build_model.py `
  -- assets\lighthouse_v2.glb
```

纸纹与排线遮罩可以通过 `tools/generate_textures.py` 重新生成。`page_paper.png` 是从项目参考图空白海面区域提取的中性高频纸纹；它已经作为冻结资产提交。若替换参考图，使用 `tools/extract_reference_paper.py` 重新提取。
