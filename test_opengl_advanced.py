"""
Advanced OpenGL Integration Test - Full Rendering Pipeline
Tests actual rendering with Volume-driven post-processing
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

try:
    import OpenGL.GL as gl
    HAS_OPENGL = True
except ImportError:
    HAS_OPENGL = False

try:
    import pygame
    HAS_PYGAME = True
except ImportError:
    HAS_PYGAME = False


# ============================================================================
# Post-Processing Volume
# ============================================================================

class PostProcessVolume(VolumeComponent):
    """Post-processing effects volume"""

    def __init__(self, bloom_intensity=1.0, color_grading=1.0, vignette=0.5):
        super().__init__()
        self.bloom_intensity = VolumeParameter(value=bloom_intensity)
        self.color_grading = VolumeParameter(value=color_grading)
        self.vignette = VolumeParameter(value=vignette)

    @classmethod
    def component_id(cls) -> str:
        return "PostProcessVolume"

    @property
    def is_active(self) -> bool:
        return self.bloom_intensity.value > 0 or self.color_grading.value > 0

    def blend_with(self, other, weight: float):
        return self


# ============================================================================
# Render Passes
# ============================================================================

class GeometryPass(ScriptableRenderPass):
    """Render scene geometry"""

    def __init__(self):
        super().__init__("GeometryPass", PassEvent.OPAQUE, Priority.HIGHEST)
        self.objects = []

    def execute(self, context):
        cmd = context.command_buffer
        cmd.set_render_target(None)
        cmd.clear_render_target(color=(0.1, 0.1, 0.15, 1.0))

        print(f"    [GeometryPass] Rendering {len(self.objects)} objects")
        for obj in self.objects:
            cmd.draw_mesh(obj, None)
            print(f"      - {obj}")

        # Draw some procedural geometry
        cmd.draw_procedural("triangle", 3)


class BloomPass(ScriptableRenderPass):
    """Bloom post-processing pass"""

    def __init__(self):
        super().__init__("BloomPass", PassEvent.POST_PROCESSING, Priority.NORMAL)
        self.intensity = 1.0

    def execute(self, context):
        vol = context.get_volume_component(PostProcessVolume)
        if vol and vol.is_active:
            self.intensity = vol.bloom_intensity.value
            cmd = context.command_buffer
            cmd.set_shader_float("_BloomIntensity", self.intensity)
            cmd.blit("SceneColor", "BloomOutput")
            print(f"    [BloomPass] Bloom applied (intensity={self.intensity:.2f})")
        else:
            print(f"    [BloomPass] Skipped (no active volume)")


class ColorGradingPass(ScriptableRenderPass):
    """Color grading pass"""

    def __init__(self):
        super().__init__("ColorGradingPass", PassEvent.POST_PROCESSING, Priority.BELOW_NORMAL)
        self.strength = 1.0

    def execute(self, context):
        vol = context.get_volume_component(PostProcessVolume)
        if vol and vol.is_active:
            self.strength = vol.color_grading.value
            cmd = context.command_buffer
            cmd.set_shader_float("_ColorGrade", self.strength)
            print(f"    [ColorGradingPass] Color grading applied (strength={self.strength:.2f})")
        else:
            print(f"    [ColorGradingPass] Skipped (no active volume)")


class VignettePass(ScriptableRenderPass):
    """Vignette effect pass"""

    def __init__(self):
        super().__init__("VignettePass", PassEvent.AFTER_POST_PROCESSING, Priority.ABOVE_NORMAL)
        self.amount = 0.5

    def execute(self, context):
        vol = context.get_volume_component(PostProcessVolume)
        if vol and vol.is_active:
            self.amount = vol.vignette.value
            cmd = context.command_buffer
            cmd.set_shader_float("_Vignette", self.amount)
            print(f"    [VignettePass] Vignette applied (amount={self.amount:.2f})")
        else:
            print(f"    [VignettePass] Skipped (no active volume)")


# ============================================================================
# Post-Processing Feature
# ============================================================================

class PostProcessFeature(RenderFeature):
    """Complete post-processing pipeline"""

    def __init__(self):
        super().__init__("PostProcessFeature")
        self.geometry_pass = GeometryPass()
        self.bloom_pass = BloomPass()
        self.color_grading_pass = ColorGradingPass()
        self.vignette_pass = VignettePass()

        self.add_pass(self.geometry_pass)
        self.add_pass(self.bloom_pass)
        self.add_pass(self.color_grading_pass)
        self.add_pass(self.vignette_pass)

    def inject_passes(self, builder, context):
        """Inject all post-processing passes"""
        vol = context.get_volume_component(PostProcessVolume)

        if vol and vol.is_active:
            print(f"    [PostProcessFeature] Active Volume detected!")
            print(f"      Bloom: {vol.bloom_intensity.value:.2f}")
            print(f"      Color Grading: {vol.color_grading.value:.2f}")
            print(f"      Vignette: {vol.vignette.value:.2f}")
        else:
            print(f"    [PostProcessFeature] No active volume, using defaults")


# ============================================================================
# Test Multiple Volumes with Blending
# ============================================================================

def test_volume_blending(pipeline, cmd_buffer, width, height):
    """Test volume blending with multiple volumes"""

    print("\n" + "=" * 70)
    print("Testing Volume Blending")
    print("=" * 70)

    # Create multiple volumes with different settings
    volumes = [
        PostProcessVolume(
            bloom_intensity=1.5,
            color_grading=1.2,
            vignette=0.3,
        ),
        PostProcessVolume(
            bloom_intensity=0.8,
            color_grading=0.9,
            vignette=0.7,
        ),
        PostProcessVolume(
            bloom_intensity=0.5,
            color_grading=1.5,
            vignette=0.5,
        ),
    ]

    # Set up spatial positions
    positions = [
        (0, 0, 0),
        (20, 0, 0),
        (40, 0, 0),
    ]

    for i, (vol, pos) in enumerate(zip(volumes, positions)):
        vol.bounds = VolumeBounds(center=pos, size=(30, 30, 30))
        vol.blend_distance = 15.0
        pipeline.volume_manager.add_volume(vol)

    # Test at various camera positions
    test_positions = [
        (0, 0, 0),       # Near volume 1
        (20, 0, 0),      # Near volume 2
        (40, 0, 0),      # Near volume 3
        (10, 0, 0),      # Between volume 1 and 2
        (30, 0, 0),      # Between volume 2 and 3
    ]

    camera = RenderCamera(
        position=(0.0, 5.0, 10.0),
        rotation=(0.0, 0.0, 0.0, 1.0),
        fov=60.0,
    )

    for test_pos in test_positions:
        camera.position = test_pos

        context = pipeline.begin_frame(
            camera=camera,
            command_buffer=cmd_buffer,
            width=width,
            height=height,
        )

        # Get blended volume stack
        stack = pipeline.volume_manager.get_stack(test_pos)
        vol = stack.get_component("PostProcessVolume")

        print(f"\n  Camera at {test_pos}:")
        if vol:
            print(f"    Blended Volume:")
            print(f"      Bloom: {vol.bloom_intensity.value:.2f}")
            print(f"      Color Grading: {vol.color_grading.value:.2f}")
            print(f"      Vignette: {vol.vignette.value:.2f}")
        else:
            print(f"    No volume detected")

        pipeline.execute(context)
        pipeline.end_frame(context)


# ============================================================================
# Main Test
# ============================================================================

def test_advanced_opengl():
    """Advanced OpenGL integration test"""

    print("=" * 70)
    print("Render Pipeline Framework - Advanced OpenGL Test")
    print("=" * 70)

    width, height = 800, 600

    # Initialize OpenGL
    if HAS_PYGAME:
        pygame.init()
        pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
        pygame.display.set_caption("Advanced Pipeline Test")
        surface = pygame.display.get_surface()

        if HAS_OPENGL:
            gl.glViewport(0, 0, width, height)
            gl.glEnable(gl.GL_DEPTH_TEST)
            print(f"[OK] OpenGL {gl.glGetString(gl.GL_VERSION).decode()}")
            print(f"[OK] GPU: {gl.glGetString(gl.GL_RENDERER).decode()}")
    else:
        surface = None
        print("[WARN] Headless mode")

    # Create pipeline
    print("\n[Step 1] Creating render pipeline...")
    pipeline = Pipeline()

    # Add post-processing volume
    print("[Step 2] Adding post-processing volume...")
    pp_volume = PostProcessVolume(
        bloom_intensity=1.5,
        color_grading=1.2,
        vignette=0.5,
    )
    pp_volume.bounds = VolumeBounds(center=(0, 0, 0), size=(50, 50, 50))
    pp_volume.blend_distance = 20.0
    pipeline.add_volume(pp_volume)

    # Add feature
    print("[Step 3] Adding post-processing feature...")
    feature = PostProcessFeature()
    pipeline.add_feature(feature)

    # Setup
    print("[Step 4] Setting up pipeline...")
    pipeline.setup()

    # Create camera
    print("[Step 5] Creating camera...")
    camera = RenderCamera(
        position=(0.0, 5.0, 10.0),
        rotation=(0.0, 0.0, 0.0, 1.0),
        fov=60.0,
        near_plane=0.1,
        far_plane=100.0,
    )

    # Create command buffer
    print("[Step 6] Creating OpenGL command buffer...")
    cmd_buffer = OpenGLCommandBuffer()

    # Render test frame
    print("\n" + "=" * 70)
    print("Rendering Test Frame")
    print("=" * 70)

    context = pipeline.begin_frame(
        camera=camera,
        command_buffer=cmd_buffer,
        width=width,
        height=height,
    )

    pipeline.execute(context)
    pipeline.end_frame(context)

    # Test volume blending
    test_volume_blending(pipeline, cmd_buffer, width, height)

    print("\n" + "=" * 70)
    print("[SUCCESS] Advanced OpenGL Test Complete!")
    print("=" * 70)

    # Keep window open briefly
    if HAS_PYGAME and surface:
        print("\n[INFO] Displaying results for 2 seconds...")
        import time
        start_time = time.time()
        while time.time() - start_time < 2.0:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    break
            pygame.display.flip()
            pygame.time.wait(10)
        pygame.quit()


class OpenGLCommandBuffer(CommandBuffer):
    """OpenGL command buffer"""

    def __init__(self):
        self.commands = []

    def draw_mesh(self, mesh, material, **kwargs):
        self.commands.append(("draw_mesh", mesh, material))

    def draw_procedural(self, topology, vertex_count, **kwargs):
        self.commands.append(("draw_procedural", topology, vertex_count))
        if HAS_OPENGL:
            if topology == "triangle":
                gl.glDrawArrays(gl.GL_TRIANGLES, 0, vertex_count)

    def set_render_target(self, target, depth=None):
        self.commands.append(("set_render_target", target, depth))
        if HAS_OPENGL and target is None:
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

    def clear_render_target(self, clear_color=True, clear_depth=True, color=(0,0,0,1), depth=1.0):
        self.commands.append(("clear", clear_color, clear_depth, color, depth))
        if HAS_OPENGL:
            flags = 0
            if clear_color:
                flags |= gl.GL_COLOR_BUFFER_BIT
                gl.glClearColor(*color)
            if clear_depth:
                flags |= gl.GL_DEPTH_BUFFER_BIT
            if flags:
                gl.glClear(flags)

    def blit(self, source, destination, material=None):
        self.commands.append(("blit", source, destination, material))

    def set_view_projection(self, view, projection):
        self.commands.append(("set_vp", view, projection))

    def set_shader_float(self, name, value):
        self.commands.append(("uniform_float", name, value))

    def set_shader_texture(self, name, texture):
        self.commands.append(("uniform_texture", name, texture))


if __name__ == "__main__":
    test_advanced_opengl()
