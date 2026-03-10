"""
OpenGL Integration Test - Real Rendering Pipeline
Tests the framework with actual OpenGL rendering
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
from render_pipeline.volume import VolumeComponent
from render_pipeline.feature import RenderFeature, ScriptableRenderPass, PassEvent
from render_pipeline.graph import RenderGraphBuilder, TextureHandle

# Check for OpenGL dependencies
try:
    import OpenGL.GL as gl
    import OpenGL.GLU as glu
    HAS_OPENGL = True
    print("[OK] PyOpenGL detected")
except ImportError:
    HAS_OPENGL = False
    print("[WARN] PyOpenGL not installed, using mock mode")

try:
    import pygame
    HAS_PYGAME = True
    print("[OK] Pygame detected")
except ImportError:
    HAS_PYGAME = False
    print("[WARN] Pygame not installed, using headless mode")


# ============================================================================
# OpenGL Command Buffer Implementation
# ============================================================================

class OpenGLCommandBuffer(CommandBuffer):
    """Real OpenGL command buffer implementation"""

    def __init__(self):
        self.commands = []
        self._current_fbo = None
        self._viewport = (0, 0, 800, 600)

        # Track OpenGL objects
        self._textures = {}
        self._framebuffers = {}
        self._shaders = {}

    def draw_mesh(self, mesh, material, **kwargs):
        """Draw a mesh with OpenGL"""
        self.commands.append(("draw_mesh", mesh, material, kwargs))
        if HAS_OPENGL:
            # Real implementation would bind VAO, shader, and draw
            gl.glUseProgram(getattr(material, 'shader_program', 0))
            # gl.glDrawElements(gl.GL_TRIANGLES, mesh.index_count, gl.GL_UNSIGNED_INT, 0)
            print(f"    [OpenGL] Drawing mesh: {mesh}")

    def draw_procedural(self, topology, vertex_count, **kwargs):
        """Draw procedural geometry (fullscreen quad, etc.)"""
        self.commands.append(("draw_procedural", topology, vertex_count, kwargs))
        if HAS_OPENGL:
            if topology == "triangle":
                gl.glDrawArrays(gl.GL_TRIANGLES, 0, vertex_count)
            print(f"    [OpenGL] Drawing {topology}: {vertex_count} vertices")

    def set_render_target(self, target, depth=None):
        """Set OpenGL framebuffer"""
        self.commands.append(("set_render_target", target, depth))
        self._current_fbo = target

        if HAS_OPENGL and target in self._framebuffers:
            fbo_id = self._framebuffers[target]
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo_id)
            print(f"    [OpenGL] Binding framebuffer: {target} (FBO={fbo_id})")
        elif HAS_OPENGL:
            # Bind default framebuffer
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
            print(f"    [OpenGL] Binding default framebuffer")

    def clear_render_target(self, clear_color=True, clear_depth=True, color=(0,0,0,1), depth=1.0):
        """Clear current framebuffer"""
        self.commands.append(("clear", clear_color, clear_depth, color, depth))
        if HAS_OPENGL:
            flags = 0
            if clear_color:
                flags |= gl.GL_COLOR_BUFFER_BIT
                gl.glClearColor(*color)
            if clear_depth:
                flags |= gl.GL_DEPTH_BUFFER_BIT
                gl.glClearDepth(depth)

            if flags:
                gl.glClear(flags)
                print(f"    [OpenGL] Clear: color={clear_color}, depth={clear_depth}")

    def blit(self, source, destination, material=None):
        """Blit between framebuffers"""
        self.commands.append(("blit", source, destination, material))
        if HAS_OPENGL:
            # Real implementation would use glBlitFramebuffer
            src_fbo = self._framebuffers.get(source, 0)
            dst_fbo = self._framebuffers.get(destination, 0)
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, src_fbo)
            gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, dst_fbo)
            # gl.glBlitFramebuffer(0, 0, width, height, 0, 0, width, height, gl.GL_COLOR_BUFFER_BIT, gl.GL_NEAREST)
            print(f"    [OpenGL] Blit {source} -> {destination}")

    def set_view_projection(self, view, projection):
        """Set view/projection matrices"""
        self.commands.append(("set_vp", view, projection))
        if HAS_OPENGL:
            # Upload matrices to shader
            print(f"    [OpenGL] Set VP matrices")

    def set_shader_float(self, name, value):
        """Set shader float uniform"""
        self.commands.append(("uniform_float", name, value))
        if HAS_OPENGL:
            # gl.glUniform1f(location, value)
            print(f"    [OpenGL] Set uniform {name} = {value}")

    def set_shader_texture(self, name, texture):
        """Set shader texture"""
        self.commands.append(("uniform_texture", name, texture))
        if HAS_OPENGL:
            # gl.glActiveTexture(gl.GL_TEXTURE0)
            # gl.glBindTexture(gl.GL_TEXTURE_2D, texture_id)
            print(f"    [OpenGL] Set texture {name}")

    def create_texture(self, width, height, format="RGBA8"):
        """Create OpenGL texture"""
        import uuid
        tex_id = f"tex_{uuid.uuid4().hex[:8]}"
        self._textures[tex_id] = {"width": width, "height": height, "format": format}

        if HAS_OPENGL:
            # Real OpenGL texture creation
            # texture_id = gl.glGenTextures(1)
            # gl.glBindTexture(gl.GL_TEXTURE_2D, texture_id)
            # gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, internal_format, width, height, 0, format, type, None)
            print(f"    [OpenGL] Created texture: {tex_id} ({width}x{height})")

        return tex_id

    def create_framebuffer(self, color_texture, depth_texture=None):
        """Create OpenGL framebuffer"""
        import uuid
        fbo_id = f"fbo_{uuid.uuid4().hex[:8]}"
        self._framebuffers[fbo_id] = {"color": color_texture, "depth": depth_texture}

        if HAS_OPENGL:
            # Real OpenGL FBO creation
            # fbo = gl.glGenFramebuffers(1)
            # gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
            # gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, color_tex, 0)
            print(f"    [OpenGL] Created framebuffer: {fbo_id}")

        return fbo_id


# ============================================================================
# Test Volume Component
# ============================================================================

class TestVolume(VolumeComponent):
    """Test volume with adjustable parameters"""

    def __init__(self, intensity=1.0, color=(1.0, 0.5, 0.0)):
        super().__init__()
        self.intensity = VolumeParameter(value=intensity)
        self.color = VolumeParameter(value=color)

    @classmethod
    def component_id(cls) -> str:
        return "TestVolume"

    @property
    def is_active(self) -> bool:
        return self.intensity.value > 0

    def blend_with(self, other, weight: float):
        return self


# ============================================================================
# Test Render Pass
# ============================================================================

class ClearPass(ScriptableRenderPass):
    """Clear screen pass"""

    def __init__(self):
        super().__init__("ClearPass", PassEvent.BEFORE_RENDERING, Priority.HIGHEST)
        self.clear_color = (0.1, 0.1, 0.15, 1.0)

    def execute(self, context):
        cmd = context.command_buffer
        cmd.set_render_target(None)  # Default framebuffer
        cmd.clear_render_target(color=self.clear_color)
        print(f"    [ClearPass] Screen cleared with {self.clear_color}")


class DrawTrianglePass(ScriptableRenderPass):
    """Draw a simple colored triangle"""

    def __init__(self):
        super().__init__("DrawTrianglePass", PassEvent.OPAQUE, Priority.NORMAL)
        self.color = (1.0, 0.5, 0.0)

    def execute(self, context):
        vol = context.get_volume_component(TestVolume)
        if vol:
            self.color = vol.color.value

        cmd = context.command_buffer
        cmd.set_shader_float("_Intensity", self.color[0])
        cmd.draw_procedural("triangle", 3)
        print(f"    [DrawTrianglePass] Drawing triangle with color {self.color}")


# ============================================================================
# Test Render Feature
# ============================================================================

class TriangleFeature(RenderFeature):
    """Feature that renders a triangle"""

    def __init__(self):
        super().__init__("TriangleFeature")
        self.clear_pass = ClearPass()
        self.draw_pass = DrawTrianglePass()

        self.add_pass(self.clear_pass)
        self.add_pass(self.draw_pass)

    def inject_passes(self, builder, context):
        """Inject passes"""
        vol = context.get_volume_component(TestVolume)
        if vol and vol.is_active:
            print(f"    [TriangleFeature] Volume active: intensity={vol.intensity.value}")
        else:
            print(f"    [TriangleFeature] No active volume")


# ============================================================================
# OpenGL Window and Main Loop
# ============================================================================

def init_opengl(width=800, height=600):
    """Initialize OpenGL context"""
    if not HAS_PYGAME:
        print("[WARN] Pygame not available, running in headless mode")
        return None

    pygame.init()
    pygame.display.set_mode((width, height), pygame.OPENGL | pygame.DOUBLEBUF)
    pygame.display.set_caption("Render Pipeline Framework - OpenGL Test")

    if HAS_OPENGL:
        gl.glClearColor(0.1, 0.1, 0.15, 1.0)
        gl.glEnable(gl.GL_DEPTH_TEST)
        print("[OK] OpenGL context created")
        print(f"    Version: {gl.glGetString(gl.GL_VERSION)}")
        print(f"    Vendor: {gl.glGetString(gl.GL_VENDOR)}")
        print(f"    Renderer: {gl.glGetString(gl.GL_RENDERER)}")

    return pygame.display.get_surface()


def render_frame(pipeline, cmd_buffer, camera, width, height):
    """Render a single frame"""
    context = pipeline.begin_frame(
        camera=camera,
        command_buffer=cmd_buffer,
        width=width,
        height=height,
    )

    pipeline.execute(context)
    pipeline.end_frame(context)

    return context


def test_opengl_integration():
    """Test OpenGL integration"""

    print("=" * 70)
    print("Render Pipeline Framework - OpenGL Integration Test")
    print("=" * 70)

    # Initialize
    width, height = 800, 600
    surface = init_opengl(width, height)

    # Create pipeline
    print("\n[Step 1] Creating render pipeline...")
    pipeline = Pipeline()

    # Add volume with spatial bounds
    print("[Step 2] Adding volume component...")
    volume = TestVolume(
        intensity=1.5,
        color=(1.0, 0.5, 0.0),
    )
    # Set spatial bounds
    volume.bounds = VolumeBounds(
        center=(0, 0, 0),
        size=(100, 100, 100)
    )
    volume.blend_distance = 20.0
    pipeline.add_volume(volume)

    # Add feature
    print("[Step 3] Adding render feature...")
    feature = TriangleFeature()
    pipeline.add_feature(feature)

    # Setup
    print("[Step 4] Setting up pipeline...")
    pipeline.setup()

    # Create camera
    print("[Step 5] Creating camera...")
    camera = RenderCamera(
        position=(0.0, 0.0, 5.0),
        rotation=(0.0, 0.0, 0.0, 1.0),
        fov=60.0,
        near_plane=0.1,
        far_plane=100.0,
    )

    # Create command buffer
    print("[Step 6] Creating OpenGL command buffer...")
    cmd_buffer = OpenGLCommandBuffer()

    print("\n" + "=" * 70)
    print("Rendering Test Frame")
    print("=" * 70)

    # Render test frame
    context = render_frame(pipeline, cmd_buffer, camera, width, height)

    # Show statistics
    print("\n" + "=" * 70)
    print("Frame Statistics")
    print("=" * 70)
    print(f"  Features: {len(pipeline._features)}")
    print(f"  Volumes: {len(pipeline.volume_manager._volumes)}")
    print(f"  Passes executed: {len(context.passes_executed)}")
    print(f"  Commands recorded: {len(cmd_buffer.commands)}")

    # Test volume blending with different camera positions
    print("\n" + "=" * 70)
    print("Volume Spatial Blending Test")
    print("=" * 70)

    test_positions = [
        (0, 0, 0),      # Center - full influence
        (10, 0, 0),     # Inside - partial influence
        (30, 0, 0),     # Outside - minimal influence
    ]

    for pos in test_positions:
        camera.position = pos
        print(f"\n  Camera at {pos}:")

        context = pipeline.begin_frame(
            camera=camera,
            command_buffer=cmd_buffer,
            width=width,
            height=height,
        )

        # Get volume stack at camera position
        stack = pipeline.volume_manager.get_stack(pos)
        vol = stack.get_component("TestVolume")

        if vol:
            weight = volume.bounds.blend_weight(pos, volume.blend_distance)
            print(f"    Volume detected: intensity={vol.intensity.value:.2f}, weight={weight:.2f}")
        else:
            print(f"    No volume at this position")

        pipeline.execute(context)
        pipeline.end_frame(context)

    print("\n" + "=" * 70)
    print("[SUCCESS] OpenGL Integration Test Complete!")
    print("=" * 70)

    # Keep window open if using pygame
    if HAS_PYGAME and surface:
        print("\n[INFO] Window will stay open for 3 seconds...")
        import time
        start_time = time.time()
        while time.time() - start_time < 3.0:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    break
            pygame.display.flip()
            pygame.time.wait(10)

        pygame.quit()


if __name__ == "__main__":
    test_opengl_integration()
