"""
Tests for Volume component and blending logic.
"""

import pytest
from dataclasses import dataclass
from typing import Any, Optional

from render_pipeline.volume import (
    VolumeComponent,
    VolumeParameter,
    VolumeBounds,
    BlendMode,
    VolumeStack,
)


class TestVolumeBounds:
    """Tests for VolumeBounds spatial calculations."""

    def test_contains_point_inside(self):
        bounds = VolumeBounds(center=(0, 0, 0), size=(10, 10, 10))
        assert bounds.contains((0, 0, 0))
        assert bounds.contains((5, 5, 5))
        assert bounds.contains((0, 0, 0))

    def test_contains_point_outside(self):
        bounds = VolumeBounds(center=(0, 0, 0), size=(10, 10, 10))
        assert not bounds.contains((6, 0, 0))
        assert not bounds.contains((-6, 0, 0))
        assert not bounds.contains((0, 6, 0))

    def test_distance_to_center(self):
        bounds = VolumeBounds(center=(0, 0, 0), size=(10, 10, 10))
        assert bounds.distance((0, 0, 0)) == 0.0
        assert bounds.distance((5, 0, 0)) == 5.0
        assert bounds.distance((7, 0, 0)) == 7.0

    def test_blend_weight_inside(self):
        bounds = VolumeBounds(center=(0, 0, 0), size=(10, 10, 10))
        # Center point should have full weight regardless of blend_distance
        assert bounds.blend_weight((0, 0, 0), blend_distance=10.0) == 1.0
        # Midpoint (5, 0) should have partial weight
        assert bounds.blend_weight((5, 0, 0), blend_distance=10.0) == pytest.approx(0.5)

    def test_blend_weight_outside(self):
        bounds = VolumeBounds(center=(0, 0, 0), size=(10, 10, 10))
        assert bounds.blend_weight((100, 0, 0), blend_distance=1.0) == 0.0


class TestVolumeParameter:
    """Tests for VolumeParameter blending."""

    def test_mixin_blend(self):
        param1 = VolumeParameter(value=0.5, blend_mode=BlendMode.MIX)
        param2 = VolumeParameter(value=0.8, blend_mode=BlendMode.MIX)

        blended = param1.blend(param2, weight=0.3)

        assert blended == pytest.approx(0.59)

    def test_override_blend(self):
        param1 = VolumeParameter(value=0.5, blend_mode=BlendMode.OVERRIDE)
        param2 = VolumeParameter(value=0.8, blend_mode=BlendMode.OVERRIDE)

        blended = param1.blend(param2, weight=0.3)

        assert blended == 0.8

    def test_additive_blend(self):
        param1 = VolumeParameter(value=0.5, blend_mode=BlendMode.ADDITIVE)
        param2 = VolumeParameter(value=0.8, blend_mode=BlendMode.ADDITIVE)

        blended = param1.blend(param2, weight=0.5)

        assert blended == pytest.approx(0.9)  # 0.5 + 0.8 * 0.5

    def test_multiply_blend(self):
        param1 = VolumeParameter(value=0.5, blend_mode=BlendMode.MULTIPLY)
        param2 = VolumeParameter(value=0.8, blend_mode=BlendMode.MULTIPLY)

        blended = param1.blend(param2, weight=0.5)

        # Weighted geometric mean: (0.5^0.5 * 0.8^0.5) ≈ 0.632
        # But the implementation uses a different formula: value1 * (value2 ^ weight)
        # So: 0.5 * (0.8 ^ 0.5) ≈ 0.447
        assert blended == pytest.approx(0.447, rel=0.01)

    def test_color_tuple_blend(self):
        color1 = VolumeParameter(value=(1.0, 0.0, 0.0), blend_mode=BlendMode.MIX)
        color2 = VolumeParameter(value=(0.0, 1.0, 0.0), blend_mode=BlendMode.MIX)

        blended = color1.blend(color2, weight=0.5)

        assert blended == pytest.approx((0.5, 0.5, 0.0))


class TestVolumeComponent:
    """Tests for VolumeComponent base class."""

    class TestVolume(VolumeComponent):
        def component_id(cls) -> str:
            return "TestVolume"

        @property
        def is_active(self) -> bool:
            return True

        def blend_with(self, other: "VolumeComponent", weight: float) -> "VolumeComponent":
            return other

    def test_component_id_registration(self):
        volume = self.TestVolume()
        assert volume.component_id() == "TestVolume"

    def test_enabled_state(self):
        volume = self.TestVolume()
        assert volume.enabled is True

        volume.enabled = False
        assert volume.enabled is False


class TestVolumeStack:
    """Tests for VolumeStack blending."""

    class TestVolume(VolumeComponent):
        def component_id(cls) -> str:
            return "TestVolume"

        @property
        def is_active(self) -> bool:
            return True

        def blend_with(self, other: "VolumeComponent", weight: float) -> "VolumeComponent":
            return other

    def test_add_component(self):
        stack = VolumeStack()
        volume = self.TestVolume()

        stack.add_component(volume)
        assert "TestVolume" in stack._components

    def test_get_component(self):
        stack = VolumeStack()
        volume = self.TestVolume()

        stack.add_component(volume)
        retrieved = stack.get_component("TestVolume")  # Use string ID

        assert retrieved is not None
        assert retrieved is volume

    def test_clear(self):
        stack = VolumeStack()
        volume = self.TestVolume()

        stack.add_component(volume)
        stack.clear()

        assert len(stack._components) == 0
