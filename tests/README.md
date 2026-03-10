# 测试套件

## 运行测试

```bash
# 安装开发依赖
pip install pytest pytest-asyncio

# 运行所有测试
pytest

# 运行特定测试文件
pytest tests/test_volume.py

# 生成覆盖率报告
pytest --cov=render_pipeline --cov-report=html
```

## 测试覆盖范围

- ✅ Volume 空间混合逻辑
- ✅ Parameter blending (Override/Additive/Multiply/Mix)
- ✅ Pass 依赖分析
- ✅ Pass culling
- ✅ 资源别名
- ✅ 渲染管线执行流程
- ✅ Feature 注册机制
- ✅ Graph 编译
- ✅ 引擎集成适配器

## 测试用例

### Volume 测试
- test_volume_bounds_contains
- test_volume_blending
- test_parameter_blend_modes

### Feature 测试
- test_feature_registration
- test_pass_injection
- test_volume_dependency

### Graph 测试
- test_graph_compilation
- test_pass_culling
- test_resource_aliasing
- test_dependency_sorting

### 集成测试
- test_bloom_example
- test_engine_integration
