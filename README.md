# Render Pipeline Framework

A modular render pipeline framework inspired by Unity's modern rendering architecture.

**三层架构:**
- **Volume** (数据层): 美术参数定义与空间混合
- **Render Feature** (逻辑层): 渲染功能模块注入
- **Render Graph** (执行层): 高效资源管理与 Pass 调度

## 为什么选择这个框架?

- 🎨 **分层清晰**: 三层架构职责分明,易于理解和扩展
- 🚀 **性能优化**: 自动 Pass 剔除、资源复用、依赖分析
- 🔌 **引擎无关**: Python 实现,易于集成到任何 C++/Rust 引擎
- 📐 **声明式 API**: Render Graph 提供清晰的资源依赖声明
- 🔧 **即插即用**: Volume 驱动 Feature,无需修改核心管线

## 快速开始

### 1. 安装

```bash
# 使用 pip
pip install render-pipeline-framework

# 或者从本地安装
cd render-pipeline-framework
pip install -e .
```

### 2. 基础使用

```python
from render_pipeline import Pipeline, VolumeComponent, RenderFeature, RenderGraphBuilder, TextureHandle, ResourceUsage
from dataclasses import dataclass
from enum import auto
from typing import Optional

# Step 1: 定义 Volume (数据层)
class MyBloomVolume(VolumeComponent):
    def __init__(self, intensity: float = 1.0, threshold: float = 0.8):
        super().__init__()
        self.intensity = intensity
        self.threshold = threshold

    @classmethod
    def component_id(cls) -> str:
        return "MyBloomVolume"

    @property
    def is_active(self) -> bool:
        return self.intensity > 0

# Step 2: 定义 Render Feature (逻辑层)
class MyBloomFeature(RenderFeature):
    def inject_passes(self, builder: RenderGraphBuilder, context):
        # 获取 Volume 参数
        bloom_vol = context.get_volume_component(MyBloomVolume)
        if not bloom_vol or not bloom_vol.is_active:
            return

        # 创建纹理
        color = builder.create_texture("Color", 1920, 1080, "RGBA16F")
        bloom = builder.create_texture("Bloom", 960, 540, "RGBA16F")

        # 添加 Pass 并声明依赖
        pass_builder = builder.add_pass("BloomPass")
        pass_builder.read(color)
        pass_builder.write(bloom)

# Step 3: 创建管线并使用
pipeline = Pipeline()
pipeline.add_volume(MyBloomVolume(intensity=1.5))
pipeline.add_feature(MyBloomFeature())

# 渲染循环中
camera = RenderCamera(...)
cmd_buffer = MyCommandBuffer()
context = pipeline.begin_frame(camera, cmd_buffer)
pipeline.execute(context)
pipeline.end_frame(context)
```

## 架构详解

### Layer 1: Volume (数据与配置层)

负责定义和混合渲染参数,支持空间混合。

```python
class BloomVolume(VolumeComponent):
    def __init__(self, intensity=1.0, threshold=0.8):
        super().__init__(
            bounds=VolumeBounds(center=(0,0,0), size=(100,50,100)),  # 空间范围
            blend_distance=10.0,  # 混合距离
        )
        self.intensity = intensity
        self.threshold = threshold

    @property
    def is_active(self) -> bool:
        return self.intensity > 0
```

**特性:**
- ✅ 空间混合 (基于相机位置)
- ✅ 参数级别混合 (支持 Override/Additive/Multiply/Mix)
- ✅ 自动 Pass 剔除 (无活跃参数时不执行依赖 Pass)

### Layer 2: Render Feature (逻辑注入层)

将渲染逻辑注入管线,每个 Feature 是一个可插拔的模块。

```python
class BloomFeature(RenderFeature):
    def inject_passes(self, builder, context):
        # 从 Volume 拉取参数
        bloom_vol = context.get_volume_component(BloomVolume)
        if not bloom_vol or not bloom_vol.is_active:
            return

        # 创建并注入 Pass
        pass_builder = builder.add_pass("BloomPass")
        pass_builder.read(scene_color)
        pass_builder.write(bloom_texture)
```

**特性:**
- ✅ 依赖注入 (通过 context 获取 Volume 参数)
- ✅ 智能跳过 (参数无效时跳过 Pass)
- ✅ 可扩展 (轻松添加新 Feature)

### Layer 3: Render Graph (执行与优化层)

声明式 API 定义 Pass 和资源依赖,自动优化执行。

```python
builder = RenderGraphBuilder()

# 声明资源
color = builder.create_texture("Color", 1920, 1080, "RGBA16F")
depth = builder.create_texture("Depth", 1920, 1080, "DEPTH24")
bloom = builder.create_texture("Bloom", 960, 540, "RGBA16F")

# 添加 Pass
opaque_pass = builder.add_pass("OpaquePass")
opaque_pass.write(color, ResourceUsage.COLOR_TARGET)
opaque_pass.write(depth, ResourceUsage.DEPTH_TARGET)

bloom_pass = builder.add_pass("BloomPass")
bloom_pass.read(color)
bloom_pass.write(bloom)

# 编译并执行
graph = builder.build()
executor.execute(graph, context)
```

**特性:**
- ✅ 自动 Pass 剔除 (无读者时剔除)
- ✅ 资源复用 (临时资源别名)
- ✅ 依赖分析 (拓扑排序)
- ✅ 状态转换 (自动 Barrier)
- ✅ 可视化调试

## 完整示例

查看 examples 目录:

- `examples/bloom_example.py` - Bloom 后处理完整实现
- `examples/engine_integration.py` - 引擎集成示例

## 引擎集成

### 1. 实现 CommandBuffer

```python
class MyEngineCommandBuffer(CommandBuffer):
    def blit(self, source, destination, material=None):
        # 实现 GPU blit
        glBlitNamedFramebuffer(...)

    def set_shader_texture(self, name, texture):
        # 实现 uniform 设置
        glActiveTexture(GL_TEXTURE0)
        glBindTexture(...)
        glUniform1i(glGetUniformLocation(shader, name), 0)
```

### 2. 实现 Resource Creator

```python
class ResourceManager:
    def create_texture(self, handle: TextureHandle):
        # 创建 GPU texture
        tex_id = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, tex_id)
        glTexImage2D(...)
        return tex_id
```

### 3. 集成到渲染循环

```python
pipeline = Pipeline()
pipeline.add_volume(BloomVolume(intensity=1.5))
pipeline.add_feature(BloomFeature())

renderer = EngineRenderer(pipeline)

# 每帧
ctx = renderer.begin_frame(camera, cmd_buffer)
ctx.set_resource("SceneColor", backbuffer)  # 导入引擎资源
pipeline.execute(ctx)
renderer.end_frame(ctx)
```

## 性能特性

### 自动优化

1. **Pass 剔除**: 检测无读者的 Pass 并剔除
2. **资源复用**: 临时 RT 按需复用,减少内存分配
3. **依赖分析**: 自动计算 Pass 执行顺序
4. **智能跳过**: 无活跃参数时不注入 Pass

### 性能分析

```python
pipeline.config.enable_profiling = True
ctx = pipeline.begin_frame(...)
pipeline.execute(ctx)

# 获取性能数据
print(ctx.timings)  # {
#   "Pass_BloomPass": 2.3,
#   "Pass_Final": 1.1,
#   "Pipeline_Execute": 3.5
# }
```

## 与 Unity URP 对比

| 特性 | Unity URP | 本框架 |
|------|-----------|--------|
| Volume | ✅ | ✅ |
| Render Feature | ✅ | ✅ |
| Render Graph | ✅ (13+) | ✅ (纯 Python) |
| 引擎绑定 | C#/Unity | 可选适配 |
| 学习曲线 | 中等 | 低 (Python) |
| 跨引擎 | ❌ | ✅ |

## 目录结构

```
render-pipeline-framework/
├── render_pipeline/
│   ├── core/                 # 核心层
│   │   ├── base.py          # BaseComponent, BasePass
│   │   ├── context.py       # RenderContext
│   │   └── pipeline.py      # Pipeline 主类
│   ├── volume/               # Volume 层
│   │   ├── base.py          # VolumeComponent, VolumeStack
│   │   └── manager.py       # VolumeManager
│   ├── feature/              # Feature 层
│   │   ├── base.py          # RenderFeature, ScriptableRenderPass
│   │   └── passes.py        # Pass 实现
│   └── graph/                # Graph 层
│       ├── resources.py     # ResourceHandle, TextureHandle
│       ├── builder.py       # RenderGraphBuilder
│       └── executor.py      # RenderGraphExecutor
├── examples/                 # 示例
│   ├── bloom_example.py     # Bloom 后处理
│   └── engine_integration.py
├── tests/                    # 测试
├── pyproject.toml
└── README.md
```

## 迁移到你的引擎

### 迁移步骤

1. **实现 CommandBuffer**: 包装你的图形 API
2. **实现 Resource Creator**: 创建 GPU 资源
3. **导入引擎资源**: 使用 `import_texture` 标记外部资源
4. **按帧调用**: begin_frame → execute → end_frame

### 迁移示例

```python
# C++ 引擎集成 (伪代码)
class EngineRenderPipeline {
    PythonPipeline python_pipeline;
    
    void RenderFrame(RenderCamera* camera) {
        PythonCommandBuffer cmd_buffer;
        
        // 准备上下文
        auto ctx = python_pipeline.BeginFrame(camera, &cmd_buffer);
        ctx->SetResource("Backbuffer", backbuffer_texture);
        
        // 执行
        python_pipeline.Execute(ctx);
        
        python_pipeline.EndFrame(ctx);
    }
};
```

## 最佳实践

### Volume 驱动 Feature

```python
class MyFeature(RenderFeature):
    def inject_passes(self, builder, context):
        vol = context.get_volume_component(MyVolume)
        if not vol or not vol.is_active:  # 智能跳过
            return
        # 使用 vol 参数配置 Pass
```

### 资源声明式管理

```python
builder = RenderGraphBuilder()
color = builder.create_texture("Color", w, h, "RGBA16F")

# Pass A
pass_a = builder.add_pass("A")
pass_a.read(color)

# Pass B
pass_b = builder.add_pass("B")
pass_b.read(color)  # 自动依赖 A

# 编译时自动优化
graph = builder.build()  # Pass B 自动排在 A 之后
```

### 架构解耦

- 美术 → 专注于 Volume 调参
- 技术 → 专注于 Feature 开发
- 编译时 → 自动优化,无需手动管理 RT

## 许可证

MIT License

## 贡献

欢迎提交 Issue 和 Pull Request!

## 致谢

灵感来源于 Unity URP 的现代渲染架构设计。
