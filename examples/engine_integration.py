"""
Example: Custom Engine Integration

This shows how to integrate the render pipeline framework
with a custom engine by implementing the required adapters.
"""

from typing import Any, Optional
import numpy as np

from render_pipeline import (
    Pipeline,
    RenderContext,
    RenderCamera,
)
from render_pipeline.core.base import CommandBuffer
from render_pipeline.volume.base import VolumeBounds
from render_pipeline.graph import TextureHandle, BufferHandle


# ============================================================================
# ENGINE ADAPTER: Command Buffer Implementation
# ============================================================================

class OpenGLCommandBuffer(CommandBuffer):
    """
    Example OpenGL command buffer implementation.
    
    In a real engine, this would wrap the actual graphics API.
    """
    
    def __init__(self):
        self._commands = []
        self._current_fbo = None
    
    def draw_mesh(self, mesh: Any, material: Any, **kwargs) -> None:
        """Draw a mesh with material."""
        # Real implementation:
        # glBindVertexArray(mesh.vao)
        # glUseProgram(material.shader)
        # glDrawElements(GL_TRIANGLES, mesh.index_count, GL_UNSIGNED_INT, 0)
        self._commands.append(("draw_mesh", mesh, material, kwargs))
    
    def draw_procedural(self, topology: str, vertex_count: int, **kwargs) -> None:
        """Draw procedural geometry."""
        self._commands.append(("draw_procedural", topology, vertex_count, kwargs))
    
    def set_render_target(self, target: Any, depth: Optional[Any] = None) -> None:
        """Set render target."""
        self._current_fbo = target
        self._commands.append(("set_render_target", target, depth))
    
    def clear_render_target(
        self, 
        clear_color: bool = True,
        clear_depth: bool = True,
        color: tuple = (0, 0, 0, 1),
        depth: float = 1.0
    ) -> None:
        """Clear render target."""
        self._commands.append(("clear", clear_color, clear_depth, color, depth))
    
    def blit(self, source: Any, destination: Any, material: Optional[Any] = None) -> None:
        """Blit from source to destination."""
        self._commands.append(("blit", source, destination, material))
    
    def set_view_projection(self, view: Any, projection: Any) -> None:
        """Set view/projection matrices."""
        self._commands.append(("set_vp", view, projection))
    
    def set_shader_float(self, name: str, value: float) -> None:
        """Set shader float uniform."""
        self._commands.append(("uniform_float", name, value))
    
    def set_shader_texture(self, name: str, texture: Any) -> None:
        """Set shader texture."""
        self._commands.append(("uniform_texture", name, texture))
    
    def execute(self) -> None:
        """Execute all recorded commands (for debugging)."""
        for cmd in self._commands:
            print(f"  Executing: {cmd[0]}")
        self._commands.clear()


# ============================================================================
# ENGINE ADAPTER: Resource Manager
# ============================================================================

class EngineResourceManager:
    """
    Manages GPU resources for the render graph.
    
    Implements the resource creation callbacks used by the graph executor.
    """
    
    def __init__(self):
        self._textures = {}
        self._buffers = {}
    
    def create_texture(self, handle: TextureHandle) -> Any:
        """Create a GPU texture from a texture handle."""
        # Real implementation:
        # glTexImage2D(GL_TEXTURE_2D, 0, internal_format, 
        #              width, height, 0, format, type, None)
        
        texture_id = f"tex_{handle.name}_{handle.id[:8]}"
        self._textures[handle.id] = {
            "id": texture_id,
            "width": handle.width,
            "height": handle.height,
            "format": handle.format,
        }
        
        print(f"Created texture: {texture_id} ({handle.width}x{handle.height})")
        return texture_id
    
    def create_buffer(self, handle: BufferHandle) -> Any:
        """Create a GPU buffer from a buffer handle."""
        buffer_id = f"buf_{handle.name}_{handle.id[:8]}"
        self._buffers[handle.id] = {
            "id": buffer_id,
            "size": handle.size,
        }
        
        print(f"Created buffer: {buffer_id} ({handle.size} bytes)")
        return buffer_id
    
    def get_texture(self, handle_id: str) -> Optional[Any]:
        """Get an existing texture."""
        tex = self._textures.get(handle_id)
        return tex["id"] if tex else None
    
    def destroy_texture(self, handle_id: str) -> None:
        """Destroy a texture."""
        if handle_id in self._textures:
            print(f"Destroyed texture: {self._textures[handle_id]['id']}")
            del self._textures[handle_id]
    
    def destroy_buffer(self, handle_id: str) -> None:
        """Destroy a buffer."""
        if handle_id in self._buffers:
            print(f"Destroyed buffer: {self._buffers[handle_id]['id']}")
            del self._buffers[handle_id]


# ============================================================================
# ENGINE INTEGRATION: Complete Pipeline Setup
# ============================================================================

class MyEngineRenderer:
    """
    Complete engine integration example.
    
    This shows how a game engine would integrate the render pipeline framework.
    """
    
    def __init__(self, width: int = 1920, height: int = 1080):
        self.width = width
        self.height = height
        
        # Create pipeline
        self.pipeline = Pipeline()
        
        # Create engine adapters
        self.command_buffer = OpenGLCommandBuffer()
        self.resource_manager = EngineResourceManager()
        
        # Register resource creators with the graph executor
        self._setup_resource_creators()
        
        # Add built-in features
        self._setup_features()
    
    def _setup_resource_creators(self) -> None:
        """Configure the render graph to use our resource manager."""
        from render_pipeline.graph import RenderGraphExecutor
        
        # Monkey-patch the executor's resource creator
        # (In production, this would be a proper injection mechanism)
        def create_texture(handle):
            return self.resource_manager.create_texture(handle)
        
        def create_buffer(handle):
            return self.resource_manager.create_buffer(handle)
        
        self._texture_creator = create_texture
        self._buffer_creator = create_buffer
    
    def _setup_features(self) -> None:
        """Add default render features."""
        from examples.bloom_example import BloomFeature, BloomVolume, VolumeBounds
        
        # Add bloom feature
        self.pipeline.add_feature(BloomFeature(mip_count=4))
        
        # Add a global bloom volume
        self.pipeline.add_volume(BloomVolume(
            intensity=1.0,
            threshold=0.8,
            bounds=VolumeBounds(
                center=(0, 0, 0),
                size=(10000, 10000, 10000),  # Global volume
            ),
        ))
    
    def render_frame(self, camera: RenderCamera) -> RenderContext:
        """
        Render a single frame.
        
        This is called by the engine each frame.
        """
        context = self.pipeline.begin_frame(
            camera=camera,
            command_buffer=self.command_buffer,
            width=self.width,
            height=self.height,
        )
        
        # Import the backbuffer (engine's render target)
        backbuffer = self.pipeline._graph_builder.import_texture(
            "Backbuffer",
            "backbuffer_handle",  # Engine's actual backbuffer
            self.width,
            self.height,
            "RGBA8"
        )
        context.set_resource("Backbuffer", backbuffer)
        
        # Import scene color from previous passes
        scene_color = self.pipeline._graph_builder.import_texture(
            "SceneColor",
            "scene_color_handle",
            self.width,
            self.height,
            "RGBA16F"
        )
        context.set_resource("SceneColor", scene_color)
        
        # Execute the pipeline
        self.pipeline.execute(context)
        
        # End frame
        self.pipeline.end_frame(context)
        
        return context
    
    def get_profiling_data(self, context: RenderContext) -> dict:
        """Get profiling data from the last frame."""
        return {
            "passes_executed": context.passes_executed,
            "timings_ms": context.timings,
        }


# ============================================================================
# USAGE EXAMPLE
# ============================================================================

def example_engine_integration():
    """Demonstrate engine integration."""
    
    # Create renderer
    renderer = MyEngineRenderer(width=1920, height=1080)
    
    # Create camera
    camera = RenderCamera(
        position=(0.0, 5.0, 10.0),
        rotation=(0.0, 0.0, 0.0, 1.0),
        fov=60.0,
        near_plane=0.1,
        far_plane=1000.0,
    )
    
    # Render a frame
    context = renderer.render_frame(camera)
    
    # Get profiling data
    profiling = renderer.get_profiling_data(context)
    
    print("\n=== Frame Profiling ===")
    print(f"Passes executed: {profiling['passes_executed']}")
    for name, time_ms in profiling['timings_ms'].items():
        print(f"  {name}: {time_ms:.2f}ms")


if __name__ == "__main__":
    example_engine_integration()
