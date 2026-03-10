# 快速开始指南

## 1. 安装

```bash
cd render-pipeline-framework
pip install -e .
```

## 2. 运行示例

```bash
# 运行 Bloom 示例
python3 examples/bloom_example.py

# 运行引擎集成示例
python3 examples/engine_integration.py
```

## 3. 运行测试

```bash
# 运行所有测试
python3 -m pytest -v

# 运行特定测试文件
python3 -m pytest tests/test_volume.py -v

# 生成覆盖率报告
python3 -m pytest --cov=render_pipeline --cov-report=html
```

## 4. 基础使用示例

```python
from render_pipeline import Pipeline, VolumeComponent, RenderFeature, RenderGraphBuilder
from dataclasses import dataclass
from enum import auto
from typing import Optional

# Step 1: 定义 Volume
class MyVolume(VolumeComponent):
    def __init__(self, intensity: float = 1.0):
        super().__init__()
        self.intensity = intensity

    @classmethod
    def component_id(cls) -> str:
        return "MyVolume"

    @property
    def is_active(self) -> bool:
        return self.intensity > 0

# Step 2: 定义 Feature
class MyFeature(RenderFeature):
    def inject_passes(self, builder, context):
        vol = context.get_volume_component(MyVolume)
        if not vol or not vol.is_active:
            return

        # 创建纹理
        texture = builder.create_texture("Output", 1920, 1080, "RGBA16F")

        # 添加 Pass
        pass_builder = builder.add_pass("MyPass")
        pass_builder.write(texture)

# Step 3: 创建管线
pipeline = Pipeline()
pipeline.add_volume(MyVolume(intensity=1.5))
pipeline.add_feature(MyFeature())

# Step 4: 渲染
pipeline.setup()
camera = object()  # 替换为实际相机
cmd_buffer = object()  # 替换为实际 CommandBuffer
context = pipeline.begin_frame(camera, cmd_buffer)
pipeline.execute(context)
pipeline.end_frame(context)
```

## 5. 引擎集成

参见 `examples/engine_integration.py` 了解如何：
- 实现 CommandBuffer
- 实现 Resource Manager
- 集成到渲染循环

## 6. 下一步

- 查看 `README.md` 了解完整文档
- 阅读 `examples/bloom_example.py` 学习完整实现
- 运行测试确保安装正确
