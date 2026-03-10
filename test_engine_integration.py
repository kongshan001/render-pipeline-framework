"""
Engine Integration Test - Detailed Version
Demonstrates how framework components work together
"""

import sys
sys.path.insert(0, '.')

from render_pipeline import (
    Pipeline,
    RenderContext,
    RenderCamera,
)
from render_pipeline.core.base import CommandBuffer, Priority
from render_pipeline.volume.base import VolumeBounds, VolumeParameter, BlendMode
from render_pipeline.volume import VolumeComponent, VolumeManager
from render_pipeline.feature import RenderFeature, ScriptableRenderPass, PassEvent
from render_pipeline.graph import RenderGraphBuilder, TextureHandle


# ============================================================================
# 1. Create Custom Volume Component
# ============================================================================

class TestPostProcessVolume(VolumeComponent):
    """Test post-processing Volume"""

    def __init__(self, intensity=1.0, blur_amount=0.5):
        super().__init__()
        self.intensity = VolumeParameter(value=intensity)
        self.blur_amount = VolumeParameter(value=blur_amount)

    @classmethod
    def component_id(cls) -> str:
        return "TestPostProcessVolume"

    @property
    def is_active(self) -> bool:
        return self.intensity.value > 0

    def blend_with(self, other, weight: float):
        return self


# ============================================================================
# 2. Create Custom Render Pass
# ============================================================================

class SimpleRenderPass(ScriptableRenderPass):
    """Simple render pass"""

    def __init__(self, name="SimplePass"):
        super().__init__(name, PassEvent.POST_PROCESSING, Priority.NORMAL)
        self.executed = False

    def execute(self, context):
        self.executed = True
        print(f"    [{self.name}] Executing render pass")
        print(f"    [{self.name}] Camera position: {context.camera.position}")


# ============================================================================
# 3. Create Custom Render Feature
# ============================================================================

class SimpleFeature(RenderFeature):
    """Simple render feature"""

    def __init__(self):
        super().__init__("SimpleFeature")
        self.pass1 = SimpleRenderPass("Pass1_Albedo")
        self.pass2 = SimpleRenderPass("Pass2_Lighting")
        self.pass3 = SimpleRenderPass("Pass3_PostProcess")

        self.add_pass(self.pass1)
        self.add_pass(self.pass2)
        self.add_pass(self.pass3)

    def inject_passes(self, builder, context):
        """Inject passes into render graph"""
        vol = context.get_volume_component(TestPostProcessVolume)

        if vol and vol.is_active:
            print(f"\n    [SimpleFeature] Volume detected, intensity={vol.intensity.value}")
        else:
            print(f"\n    [SimpleFeature] No active volume detected")


# ============================================================================
# 4. Create Engine Adapter
# ============================================================================

class MockCommandBuffer(CommandBuffer):
    """Mock engine command buffer"""

    def __init__(self):
        self.commands = []

    def draw_mesh(self, mesh, material, **kwargs):
        self.commands.append(("draw_mesh", mesh, material))

    def draw_procedural(self, topology, vertex_count, **kwargs):
        self.commands.append(("draw_procedural", topology, vertex_count))

    def set_render_target(self, target, depth=None):
        self.commands.append(("set_render_target", target))

    def clear_render_target(self, clear_color=True, clear_depth=True, color=(0,0,0,1), depth=1.0):
        self.commands.append(("clear", clear_color, clear_depth))

    def blit(self, source, destination, material=None):
        self.commands.append(("blit", source, destination))

    def set_view_projection(self, view, projection):
        self.commands.append(("set_vp", view, projection))

    def set_shader_float(self, name, value):
        self.commands.append(("uniform_float", name, value))

    def set_shader_texture(self, name, texture):
        self.commands.append(("uniform_texture", name, texture))


# ============================================================================
# 5. Test Engine Integration
# ============================================================================

def test_engine_integration():
    """Test complete engine integration flow"""

    print("=" * 60)
    print("Engine Integration Test")
    print("=" * 60)

    # Step 1: Create Pipeline
    print("\n[Step 1] Create render pipeline")
    pipeline = Pipeline()
    print("  [OK] Pipeline created successfully")

    # Step 2: Add Volume
    print("\n[Step 2] Add Volume component")
    volume = TestPostProcessVolume(
        intensity=1.5,
        blur_amount=0.8
    )
    pipeline.add_volume(volume)
    print(f"  [OK] Volume added (intensity={volume.intensity.value})")

    # Step 3: Add Feature
    print("\n[Step 3] Add Feature component")
    feature = SimpleFeature()
    pipeline.add_feature(feature)
    print(f"  [OK] Feature added with {len(feature.get_passes())} passes")

    # Step 4: Setup Pipeline
    print("\n[Step 4] Setup pipeline")
    pipeline.setup()
    print("  [OK] Pipeline setup complete")

    # Step 5: Create Camera
    print("\n[Step 5] Create camera")
    camera = RenderCamera(
        position=(10.0, 5.0, 10.0),
        rotation=(0.0, 0.0, 0.0, 1.0),
        fov=60.0,
        near_plane=0.1,
        far_plane=1000.0,
    )
    print(f"  [OK] Camera created (position={camera.position})")

    # Step 6: Create Command Buffer
    print("\n[Step 6] Create command buffer")
    cmd_buffer = MockCommandBuffer()
    print("  [OK] Command buffer created")

    # Step 7: Begin Frame
    print("\n[Step 7] Begin render frame")
    context = pipeline.begin_frame(
        camera=camera,
        command_buffer=cmd_buffer,
        width=1920,
        height=1080,
    )
    print("  [OK] Render context created")

    # Step 8: Execute Pipeline
    print("\n[Step 8] Execute render pipeline")
    pipeline.execute(context)

    # Step 9: End Frame
    print("\n[Step 9] End render frame")
    pipeline.end_frame(context)
    print("  [OK] Render frame complete")

    # Step 10: Display Statistics
    print("\n" + "=" * 60)
    print("Render Statistics")
    print("=" * 60)
    print(f"  Features: {len(pipeline._features)}")
    print(f"  Volumes: {len(pipeline.volume_manager._volumes)}")
    print(f"  Passes Executed: {context.passes_executed}")

    # Test Volume Blending
    print("\n" + "=" * 60)
    print("Volume Blending Test")
    print("=" * 60)

    vol1 = TestPostProcessVolume(intensity=1.0, blur_amount=0.5)
    vol2 = TestPostProcessVolume(intensity=0.5, blur_amount=0.8)

    # Test parameter blending
    blended_intensity = vol1.intensity.blend(vol2.intensity, weight=0.5)
    print(f"  Blended intensity: {vol1.intensity.value} * 0.5 + {vol2.intensity.value} * 0.5 = {blended_intensity:.2f}")

    # Test spatial bounds
    bounds = VolumeBounds(center=(0, 0, 0), size=(10, 10, 10))
    test_points = [
        (0, 0, 0),      # Center
        (5, 0, 0),      # Inside
        (6, 0, 0),      # Outside
    ]
    print(f"\n  Spatial bounds test (size={bounds.size}):")
    for point in test_points:
        inside = bounds.contains(point)
        distance = bounds.distance(point)
        weight = bounds.blend_weight(point, blend_distance=10.0)
        status = "inside" if inside else "outside"
        print(f"    Point {point}: {status:7s} | distance={distance:.1f} | weight={weight:.2f}")

    print("\n" + "=" * 60)
    print("[SUCCESS] All tests completed!")
    print("=" * 60)


if __name__ == "__main__":
    test_engine_integration()
