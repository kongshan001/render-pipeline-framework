"""
Tests for Render Feature and Pass management.
"""

import pytest
from render_pipeline.feature import (
    RenderFeature,
    ScriptableRenderPass,
    PassEvent,
    FeatureRegistry,
)
from render_pipeline.core.base import Priority
from render_pipeline.volume import VolumeComponent
from dataclasses import dataclass
from typing import Any, Optional


class TestPassEvent:
    """Tests for PassEvent enum."""

    def test_event_order(self):
        assert PassEvent.BEFORE_RENDERING.value < PassEvent.OPAQUE.value
        assert PassEvent.OPAQUE.value < PassEvent.TRANSPARENT.value
        assert PassEvent.TRANSPARENT.value < PassEvent.AFTER_TRANSPARENTS.value


class TestScriptableRenderPass:
    """Tests for ScriptableRenderPass."""

    class TestPass(ScriptableRenderPass):
        def execute(self, context):
            pass

    def test_pass_creation(self):
        pass_obj = self.TestPass(name="TestPass")
        assert pass_obj.name == "TestPass"
        assert pass_obj.enabled is True
        assert pass_obj.priority == Priority.NORMAL

    def test_pass_priority(self):
        high_pass = self.TestPass(priority=Priority.HIGHEST)
        low_pass = self.TestPass(priority=Priority.LOWEST)

        assert high_pass.priority.value > low_pass.priority.value

    def test_pass_sorting(self):
        pass1 = self.TestPass(name="Pass1", priority=Priority.NORMAL)
        pass2 = self.TestPass(name="Pass2", priority=Priority.HIGHEST)

        passes = sorted([pass1, pass2])
        assert passes[0].name == "Pass2"
        assert passes[1].name == "Pass1"


class TestRenderFeature:
    """Tests for RenderFeature."""

    class TestFeature(RenderFeature):
        def inject_passes(self, builder, context):
            pass

    def test_feature_creation(self):
        feature = self.TestFeature(name="TestFeature")
        assert feature.name == "TestFeature"
        assert feature.enabled is True

    def test_pass_collection(self):
        feature = self.TestFeature()

        # Create concrete pass implementation
        class ConcretePass(ScriptableRenderPass):
            def execute(self, context):
                pass

        pass1 = ConcretePass(name="Pass1")
        pass2 = ConcretePass(name="Pass2")

        feature.add_pass(pass1)
        feature.add_pass(pass2)

        assert len(feature.get_passes()) == 2

    def test_feature_disable(self):
        feature = self.TestFeature()
        feature.enabled = False
        assert feature.enabled is False


class TestFeatureRegistry:
    """Tests for FeatureRegistry."""

    class TestFeature(RenderFeature):
        def inject_passes(self, builder, context):
            pass

    def test_register_feature(self):
        FeatureRegistry.register(self.TestFeature)
        assert "TestFeature" in FeatureRegistry._features

    def test_get_feature_class(self):
        FeatureRegistry.register(self.TestFeature)
        feature_class = FeatureRegistry.get("TestFeature")

        assert feature_class is self.TestFeature

    def test_create_feature(self):
        FeatureRegistry.register(self.TestFeature)
        feature = FeatureRegistry.create("TestFeature", name="CustomName")

        assert feature.name == "CustomName"
        assert isinstance(feature, self.TestFeature)

        # Test with keyword args
        feature2 = FeatureRegistry.create("TestFeature", name="CustomName2")
        assert feature2.name == "CustomName2"

    def test_list_features(self):
        FeatureRegistry.register(self.TestFeature)

        features = FeatureRegistry.list_features()
        assert "TestFeature" in features


class TestVolumeDependency:
    """Tests for volume-based feature dependencies."""

    class TestVolume(VolumeComponent):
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
            return self.TestVolume

        def inject_passes(self, builder, context):
            vol = context.get_volume_component(self.TestVolume)
            if vol and vol.is_active:
                self._checked_volume = True

    def test_feature_checks_volume(self):
        feature = self.TestFeatureWithVolume()

        # Create mock context with concrete CommandBuffer
        from render_pipeline.core.context import RenderContext
        from render_pipeline.volume.manager import VolumeManager
        from render_pipeline.core.base import CommandBuffer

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
        manager.add_volume(self.TestVolume())
        stack = manager.get_stack((0, 0, 0))

        cmd_buf = MockCommandBuffer()
        context = RenderContext(camera=object(), command_buffer=cmd_buf, volume_manager=manager)

        feature.inject_passes(None, context)

        assert feature._checked_volume is True
