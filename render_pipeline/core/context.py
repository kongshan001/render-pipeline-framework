"""
Render context: Holds all state for a single render operation.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, TYPE_CHECKING
import time

if TYPE_CHECKING:
    from render_pipeline.core.base import CommandBuffer
    from render_pipeline.volume.manager import VolumeManager


@dataclass
class RenderCamera:
    """
    Represents a camera being rendered.
    
    Attributes:
        position: World-space position (x, y, z)
        rotation: Rotation as quaternion (x, y, z, w) or euler angles
        view_matrix: View transformation matrix
        projection_matrix: Projection matrix
        fov: Field of view in degrees
        near_plane: Near clipping plane distance
        far_plane: Far clipping plane distance
        aspect_ratio: Width / Height
        is_orthographic: Whether using orthographic projection
        ortho_size: Orthographic size (half-height)
        layer_mask: Culling mask for render layers
    """
    position: tuple = (0.0, 0.0, 0.0)
    rotation: tuple = (0.0, 0.0, 0.0, 1.0)
    view_matrix: Any = None
    projection_matrix: Any = None
    fov: float = 60.0
    near_plane: float = 0.1
    far_plane: float = 1000.0
    aspect_ratio: float = 16.0 / 9.0
    is_orthographic: bool = False
    ortho_size: float = 5.0
    layer_mask: int = 0xFFFFFFFF
    
    # Additional metadata
    name: str = "MainCamera"
    render_target: Any = None
    depth_texture: Any = None
    color_texture: Any = None


@dataclass
class RenderContext:
    """
    Complete render context for a single frame/camera.
    
    This is the central object passed through all pipeline stages,
    containing camera data, volume parameters, command buffer,
    and frame-specific state.
    """
    camera: RenderCamera
    command_buffer: "CommandBuffer"
    volume_manager: "VolumeManager"
    
    # Frame data
    frame_index: int = 0
    frame_time: float = 0.0
    delta_time: float = 0.0
    
    # Resolution
    width: int = 1920
    height: int = 1080
    
    # Per-frame storage (cleared each frame)
    resources: Dict[str, Any] = field(default_factory=dict)
    passes_executed: List[str] = field(default_factory=list)
    
    # Profiling data
    profiling_enabled: bool = False
    timings: Dict[str, float] = field(default_factory=dict)
    
    def get_volume_component(self, component_type: type) -> Optional[Any]:
        """
        Get the current blended volume component of the specified type.
        
        This is the primary way for render passes to access volume parameters.
        
        Args:
            component_type: The VolumeComponent subclass to retrieve
            
        Returns:
            The blended volume component, or None if not active
        """
        stack = self.volume_manager.get_stack(self.camera.position)
        return stack.get_component(component_type)
    
    def mark_pass_executed(self, pass_name: str) -> None:
        """Record that a pass was executed this frame."""
        self.passes_executed.append(pass_name)
    
    def start_timer(self, name: str) -> None:
        """Start a profiling timer."""
        if self.profiling_enabled:
            self.timings[f"{name}_start"] = time.perf_counter()
    
    def stop_timer(self, name: str) -> float:
        """Stop a profiling timer and return elapsed time in ms."""
        if not self.profiling_enabled:
            return 0.0
        start = self.timings.pop(f"{name}_start", None)
        if start is None:
            return 0.0
        elapsed = (time.perf_counter() - start) * 1000.0
        self.timings[name] = elapsed
        return elapsed
    
    def set_resource(self, name: str, resource: Any) -> None:
        """Store a resource for this frame."""
        self.resources[name] = resource
    
    def get_resource(self, name: str) -> Optional[Any]:
        """Retrieve a resource stored this frame."""
        return self.resources.get(name)
    
    def clear_frame_data(self) -> None:
        """Clear per-frame data. Called at the start of each frame."""
        self.resources.clear()
        self.passes_executed.clear()
        self.timings.clear()
