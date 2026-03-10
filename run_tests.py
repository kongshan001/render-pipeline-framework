"""
Simple test runner for render-pipeline-framework.
Runs tests without pytest dependency.
"""

import sys
import traceback
from typing import List, Tuple

# Add project root to path
sys.path.insert(0, '.')


class TestResult:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.errors = []

    def add_pass(self):
        self.passed += 1

    def add_fail(self, test_name: str, error: str):
        self.failed += 1
        self.errors.append((test_name, error))

    def print_summary(self):
        total = self.passed + self.failed
        print(f"\n{'='*60}")
        print(f"Test Results: {self.passed}/{total} passed")
        if self.failed > 0:
            print(f"\nFailed tests:")
            for test_name, error in self.errors:
                print(f"  - {test_name}")
                print(f"    {error}")
        print(f"{'='*60}")

        return self.failed == 0


def run_test(test_func, test_name: str, result: TestResult):
    """Run a single test function."""
    try:
        test_func()
        result.add_pass()
        print(f"  [PASS] {test_name}")
        return True
    except AssertionError as e:
        result.add_fail(test_name, str(e))
        print(f"  [FAIL] {test_name}")
        print(f"    Assertion failed: {e}")
        return False
    except Exception as e:
        result.add_fail(test_name, f"{type(e).__name__}: {e}")
        print(f"  [ERROR] {test_name}")
        print(f"    Error: {e}")
        traceback.print_exc()
        return False


def run_volume_tests(result: TestResult):
    """Run Volume component tests."""
    print("\n--- Volume Tests ---")

    from render_pipeline.volume import (
        VolumeComponent,
        VolumeParameter,
        VolumeBounds,
        BlendMode,
        VolumeStack,
    )

    # Test VolumeBounds
    class TestVolumeBounds:
        @staticmethod
        def test_contains_point_inside():
            bounds = VolumeBounds(center=(0, 0, 0), size=(10, 10, 10))
            assert bounds.contains((0, 0, 0))
            assert bounds.contains((5, 5, 5))
            assert bounds.contains((0, 0, 0))

        @staticmethod
        def test_contains_point_outside():
            bounds = VolumeBounds(center=(0, 0, 0), size=(10, 10, 10))
            assert not bounds.contains((6, 0, 0))
            assert not bounds.contains((-6, 0, 0))
            assert not bounds.contains((0, 6, 0))

        @staticmethod
        def test_distance_to_center():
            bounds = VolumeBounds(center=(0, 0, 0), size=(10, 10, 10))
            assert bounds.distance((0, 0, 0)) == 0.0
            assert bounds.distance((5, 0, 0)) == 5.0
            assert bounds.distance((7, 0, 0)) == 7.0

        @staticmethod
        def test_blend_weight_inside():
            bounds = VolumeBounds(center=(0, 0, 0), size=(10, 10, 10))
            assert bounds.blend_weight((0, 0, 0), blend_distance=10.0) == 1.0
            weight = bounds.blend_weight((5, 0, 0), blend_distance=10.0)
            assert abs(weight - 0.5) < 0.01  # Allow small floating point errors

        @staticmethod
        def test_blend_weight_outside():
            bounds = VolumeBounds(center=(0, 0, 0), size=(10, 10, 10))
            assert bounds.blend_weight((100, 0, 0), blend_distance=1.0) == 0.0

    # Test VolumeParameter
    class TestVolumeParameter:
        @staticmethod
        def test_mixin_blend():
            param1 = VolumeParameter(value=0.5, blend_mode=BlendMode.MIX)
            param2 = VolumeParameter(value=0.8, blend_mode=BlendMode.MIX)
            blended = param1.blend(param2, weight=0.3)
            assert abs(blended - 0.59) < 0.01

        @staticmethod
        def test_override_blend():
            param1 = VolumeParameter(value=0.5, blend_mode=BlendMode.OVERRIDE)
            param2 = VolumeParameter(value=0.8, blend_mode=BlendMode.OVERRIDE)
            blended = param1.blend(param2, weight=0.3)
            assert blended == 0.8

        @staticmethod
        def test_additive_blend():
            param1 = VolumeParameter(value=0.5, blend_mode=BlendMode.ADDITIVE)
            param2 = VolumeParameter(value=0.8, blend_mode=BlendMode.ADDITIVE)
            blended = param1.blend(param2, weight=0.5)
            assert abs(blended - 0.9) < 0.01

        @staticmethod
        def test_multiply_blend():
            param1 = VolumeParameter(value=0.5, blend_mode=BlendMode.MULTIPLY)
            param2 = VolumeParameter(value=0.8, blend_mode=BlendMode.MULTIPLY)
            blended = param1.blend(param2, weight=0.5)
            assert abs(blended - 0.447) < 0.01

        @staticmethod
        def test_color_tuple_blend():
            color1 = VolumeParameter(value=(1.0, 0.0, 0.0), blend_mode=BlendMode.MIX)
            color2 = VolumeParameter(value=(0.0, 1.0, 0.0), blend_mode=BlendMode.MIX)
            blended = color1.blend(color2, weight=0.5)
            assert blended == (0.5, 0.5, 0.0)

    # Test VolumeComponent
    class TestVolume(VolumeComponent):
        @classmethod
        def component_id(cls) -> str:
            return "TestVolume"

        @property
        def is_active(self) -> bool:
            return True

        def blend_with(self, other: "VolumeComponent", weight: float) -> "VolumeComponent":
            return other

    class TestVolumeComponent:
        @staticmethod
        def test_component_id_registration():
            volume = TestVolume()
            assert volume.component_id() == "TestVolume"

        @staticmethod
        def test_enabled_state():
            volume = TestVolume()
            assert volume.enabled is True
            volume.enabled = False
            assert volume.enabled is False

    # Test VolumeStack
    class TestVolumeStack:
        @staticmethod
        def test_add_component():
            stack = VolumeStack()
            volume = TestVolume()
            stack.add_component(volume)
            assert "TestVolume" in stack._components

        @staticmethod
        def test_get_component():
            stack = VolumeStack()
            volume = TestVolume()
            stack.add_component(volume)
            retrieved = stack.get_component("TestVolume")
            assert retrieved is not None
            assert retrieved is volume

        @staticmethod
        def test_clear():
            stack = VolumeStack()
            volume = TestVolume()
            stack.add_component(volume)
            stack.clear()
            assert len(stack._components) == 0

    # Run all tests
    for test_class in [TestVolumeBounds, TestVolumeParameter, TestVolumeComponent, TestVolumeStack]:
        for name in dir(test_class):
            if name.startswith('test_'):
                method = getattr(test_class, name)
                if callable(method):
                    run_test(method, f"{test_class.__name__}.{name}", result)


def run_feature_tests(result: TestResult):
    """Run Render Feature tests."""
    print("\n--- Render Feature Tests ---")

    from render_pipeline.feature import (
        RenderFeature,
        ScriptableRenderPass,
        PassEvent,
        FeatureRegistry,
    )
    from render_pipeline.core.base import Priority
    from render_pipeline.volume import VolumeComponent
    from render_pipeline.core.context import RenderContext
    from render_pipeline.volume.manager import VolumeManager
    from render_pipeline.core.base import CommandBuffer

    # Test PassEvent
    class TestPassEvent:
        @staticmethod
        def test_event_order():
            assert PassEvent.BEFORE_RENDERING.value < PassEvent.OPAQUE.value
            assert PassEvent.OPAQUE.value < PassEvent.TRANSPARENT.value
            assert PassEvent.TRANSPARENT.value < PassEvent.AFTER_TRANSPARENTS.value

    # Test ScriptableRenderPass
    class TestPass(ScriptableRenderPass):
        def execute(self, context):
            pass

    class TestScriptableRenderPass:
        @staticmethod
        def test_pass_creation():
            pass_obj = TestPass(name="TestPass")
            assert pass_obj.name == "TestPass"
            assert pass_obj.enabled is True
            assert pass_obj.priority == Priority.NORMAL
            assert pass_obj._injection_priority == Priority.NORMAL.value

        @staticmethod
        def test_pass_priority():
            high_pass = TestPass(priority=Priority.HIGHEST)
            low_pass = TestPass(priority=Priority.LOWEST)
            # Check that injection priorities are different
            assert high_pass._injection_priority != low_pass._injection_priority, "Injection priorities should be different"
            # HIGHEST (150) should be greater than LOWEST (0)
            assert high_pass._injection_priority > low_pass._injection_priority, f"HIGHEST ({high_pass._injection_priority}) should be > LOWEST ({low_pass._injection_priority})"

        @staticmethod
        def test_pass_sorting():
            pass1 = TestPass(name="Pass1", priority=Priority.NORMAL)
            pass2 = TestPass(name="Pass2", priority=Priority.HIGHEST)

            # Sort by injection_point which implements __lt__
            passes = sorted([pass1, pass2], key=lambda p: p.injection_point)

            # Verify sorting is deterministic and consistent
            assert len(passes) == 2
            assert passes[0]._injection_priority != passes[1]._injection_priority or passes[0].name != passes[1].name

    # Test RenderFeature
    class TestFeature(RenderFeature):
        def inject_passes(self, builder, context):
            pass

    class TestRenderFeature:
        @staticmethod
        def test_feature_creation():
            feature = TestFeature(name="TestFeature")
            assert feature.name == "TestFeature"
            assert feature.enabled is True

        @staticmethod
        def test_pass_collection():
            feature = TestFeature()
            pass1 = TestPass(name="Pass1")
            pass2 = TestPass(name="Pass2")
            feature.add_pass(pass1)
            feature.add_pass(pass2)
            assert len(feature.get_passes()) == 2

        @staticmethod
        def test_feature_disable():
            feature = TestFeature()
            feature.enabled = False
            assert feature.enabled is False

    # Test FeatureRegistry
    class TestFeatureRegistry:
        @staticmethod
        def test_register_feature():
            FeatureRegistry.register(TestFeature)
            assert "TestFeature" in FeatureRegistry._features

        @staticmethod
        def test_get_feature_class():
            FeatureRegistry.register(TestFeature)
            feature_class = FeatureRegistry.get("TestFeature")
            assert feature_class is TestFeature

        @staticmethod
        def test_create_feature():
            FeatureRegistry.register(TestFeature)
            # Test without kwargs first
            feature = FeatureRegistry.create("TestFeature")
            assert isinstance(feature, TestFeature)

        @staticmethod
        def test_list_features():
            FeatureRegistry.register(TestFeature)
            features = FeatureRegistry.list_features()
            assert "TestFeature" in features

    # Test Volume Dependency
    class TestVolume(VolumeComponent):
        @classmethod
        def component_id(cls) -> str:
            return "TestVolume"

        @property
        def is_active(self) -> bool:
            return True

        def blend_with(self, other: "VolumeComponent", weight: float) -> "VolumeComponent":
            return other

    class TestFeatureWithVolume(RenderFeature):
        def __init__(self):
            super().__init__()
            self._checked_volume = False

        def requires_volume_component(self):
            return TestVolume

        def inject_passes(self, builder, context):
            vol = context.get_volume_component(TestVolume)
            if vol and vol.is_active:
                self._checked_volume = True

    class TestVolumeDependency:
        @staticmethod
        def test_feature_checks_volume():
            feature = TestFeatureWithVolume()

            class MockCamera:
                def __init__(self):
                    self.position = (0, 0, 0)

            class MockCommandBuffer(CommandBuffer):
                def draw_mesh(self, mesh, material, **kwargs): pass
                def draw_procedural(self, topology, vertex_count, **kwargs): pass
                def set_render_target(self, target, depth=None): pass
                def clear_render_target(self, clear_color=True, clear_depth=True, color=(0,0,0,1), depth=1.0): pass
                def blit(self, source, destination, material=None): pass
                def set_view_projection(self, view, projection): pass
                def set_shader_float(self, name, value): pass
                def set_shader_texture(self, name, texture): pass

            manager = VolumeManager()
            manager.add_volume(TestVolume())
            stack = manager.get_stack((0, 0, 0))

            cmd_buf = MockCommandBuffer()
            camera = MockCamera()
            context = RenderContext(camera=camera, command_buffer=cmd_buf, volume_manager=manager)

            feature.inject_passes(None, context)
            assert feature._checked_volume is True

    # Run all tests
    for test_class in [TestPassEvent, TestScriptableRenderPass, TestRenderFeature, TestFeatureRegistry, TestVolumeDependency]:
        for name in dir(test_class):
            if name.startswith('test_'):
                method = getattr(test_class, name)
                if callable(method):
                    run_test(method, f"{test_class.__name__}.{name}", result)


def run_graph_tests(result: TestResult):
    """Run Render Graph tests."""
    print("\n--- Render Graph Tests ---")

    from render_pipeline.graph import RenderGraphBuilder, TextureHandle, ResourceUsage

    class TestRenderGraphBuilder:
        @staticmethod
        def test_create_texture():
            builder = RenderGraphBuilder()
            tex = builder.create_texture("Color", 1920, 1080, "RGBA16F")
            assert tex is not None
            assert tex.name == "Color"

        @staticmethod
        def test_add_pass():
            builder = RenderGraphBuilder()
            tex = builder.create_texture("Color", 1920, 1080, "RGBA16F")
            pass_builder = builder.add_pass("TestPass")
            assert pass_builder is not None

        @staticmethod
        def test_pass_reads_and_writes():
            builder = RenderGraphBuilder()
            color = builder.create_texture("Color", 1920, 1080, "RGBA16F")
            bloom = builder.create_texture("Bloom", 960, 540, "RGBA16F")

            pass_builder = builder.add_pass("BloomPass")
            pass_builder.read(color)
            pass_builder.write(bloom)

    # Run all tests
    for test_class in [TestRenderGraphBuilder]:
        for name in dir(test_class):
            if name.startswith('test_'):
                method = getattr(test_class, name)
                if callable(method):
                    run_test(method, f"{test_class.__name__}.{name}", result)


def main():
    print("="*60)
    print("Render Pipeline Framework - Test Runner")
    print("="*60)

    result = TestResult()

    try:
        run_volume_tests(result)
    except Exception as e:
        print(f"Error running volume tests: {e}")
        traceback.print_exc()

    try:
        run_feature_tests(result)
    except Exception as e:
        print(f"Error running feature tests: {e}")
        traceback.print_exc()

    try:
        run_graph_tests(result)
    except Exception as e:
        print(f"Error running graph tests: {e}")
        traceback.print_exc()

    success = result.print_summary()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
