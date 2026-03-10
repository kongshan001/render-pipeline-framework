"""
Main Pipeline class: Orchestrates the three-layer architecture.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Callable, TYPE_CHECKING
import time

from render_pipeline.core.base import BasePass, Priority
from render_pipeline.core.context import RenderContext, RenderCamera

if TYPE_CHECKING:
    from render_pipeline.volume.base import VolumeComponent
    from render_pipeline.feature.base import RenderFeature
    from render_pipeline.graph.builder import RenderGraphBuilder
    from render_pipeline.graph.executor import RenderGraphExecutor


@dataclass
class PipelineConfig:
    """Configuration for the render pipeline."""
    name: str = "DefaultPipeline"
    enable_profiling: bool = False
    enable_pass_culling: bool = True
    max_volume_blend_distance: float = 10000.0
    default_resolution: tuple = (1920, 1080)


class Pipeline:
    """
    Main render pipeline orchestrating Volume, Feature, and Graph layers.
    
    This is the entry point for rendering. It coordinates:
    1. Volume system for parameter blending
    2. Render features for pass injection
    3. Render graph for optimized execution
    
    Example:
        >>> pipeline = Pipeline()
        >>> pipeline.add_volume(BloomVolume(intensity=1.5))
        >>> pipeline.add_feature(BloomRenderFeature())
        >>> 
        >>> # Per-frame render
        >>> context = pipeline.begin_frame(camera, command_buffer)
        >>> pipeline.execute(context)
        >>> pipeline.end_frame(context)
    """
    
    def __init__(self, config: Optional[PipelineConfig] = None):
        self.config = config or PipelineConfig()
        
        # Volume layer
        from render_pipeline.volume.manager import VolumeManager
        self._volume_manager = VolumeManager()
        
        # Feature layer
        self._features: List["RenderFeature"] = []
        self._passes: List[BasePass] = []
        
        # Graph layer
        from render_pipeline.graph.builder import RenderGraphBuilder
        from render_pipeline.graph.executor import RenderGraphExecutor
        self._graph_builder = RenderGraphBuilder()
        self._graph_executor = RenderGraphExecutor()
        
        # Frame state
        self._frame_index = 0
        self._is_setup = False
    
    @property
    def volume_manager(self) -> "VolumeManager":
        """Access the volume manager for parameter queries."""
        return self._volume_manager
    
    # ==================== Volume Layer ====================
    
    def add_volume(self, volume: "VolumeComponent") -> "Pipeline":
        """
        Add a volume component to the pipeline.
        
        Args:
            volume: A VolumeComponent instance (e.g., BloomVolume)
            
        Returns:
            Self for chaining
        """
        self._volume_manager.add_volume(volume)
        return self
    
    def remove_volume(self, volume_id: str) -> bool:
        """Remove a volume by its ID."""
        return self._volume_manager.remove_volume(volume_id)
    
    # ==================== Feature Layer ====================
    
    def add_feature(self, feature: "RenderFeature") -> "Pipeline":
        """
        Add a render feature to the pipeline.
        
        Render features inject render passes at specific points
        in the pipeline without modifying core rendering logic.
        
        Args:
            feature: A RenderFeature instance
            
        Returns:
            Self for chaining
        """
        self._features.append(feature)
        return self
    
    def remove_feature(self, feature_name: str) -> bool:
        """Remove a feature by name."""
        for i, f in enumerate(self._features):
            if f.name == feature_name:
                self._features.pop(i)
                return True
        return False
    
    def get_feature(self, feature_type: type) -> Optional["RenderFeature"]:
        """Get a feature by type."""
        for feature in self._features:
            if isinstance(feature, feature_type):
                return feature
        return None
    
    # ==================== Lifecycle ====================
    
    def setup(self) -> None:
        """
        Setup the pipeline. Called once before rendering begins.
        
        This initializes all features and builds the initial pass list.
        """
        if self._is_setup:
            return
        
        # Setup all features
        for feature in self._features:
            feature.setup(self)
        
        # Collect passes from features
        self._rebuild_pass_list()
        
        self._is_setup = True
    
    def _rebuild_pass_list(self) -> None:
        """Rebuild the sorted list of render passes."""
        self._passes.clear()
        
        for feature in self._features:
            if feature.enabled:
                self._passes.extend(feature.get_passes())
        
        # Sort by priority
        self._passes.sort()
    
    def begin_frame(self, camera: RenderCamera, 
                   command_buffer: "CommandBuffer",
                   width: int = 1920, 
                   height: int = 1080) -> RenderContext:
        """
        Begin a new frame and return the render context.
        
        Args:
            camera: The camera to render with
            command_buffer: Engine-specific command buffer
            width: Render target width
            height: Render target height
            
        Returns:
            A RenderContext for this frame
        """
        if not self._is_setup:
            self.setup()
        
        context = RenderContext(
            camera=camera,
            command_buffer=command_buffer,
            volume_manager=self._volume_manager,
            frame_index=self._frame_index,
            frame_time=time.time(),
            width=width,
            height=height,
            profiling_enabled=self.config.enable_profiling,
        )
        
        # Update volume blending based on camera position
        self._volume_manager.update(context)
        
        return context
    
    def execute(self, context: RenderContext) -> None:
        """
        Execute the render pipeline for this frame.
        
        This uses the render graph to optimize and execute all passes.
        """
        context.start_timer("Pipeline_Execute")
        
        # Build render graph for this frame
        self._graph_builder.reset()
        
        # Let features inject their passes into the graph
        for feature in self._features:
            if feature.enabled:
                feature.inject_passes(self._graph_builder, context)
        
        # Execute the optimized graph
        self._graph_executor.execute(self._graph_builder.build(), context)
        
        context.stop_timer("Pipeline_Execute")
    
    def end_frame(self, context: RenderContext) -> None:
        """
        End the current frame and cleanup.
        """
        # Cleanup passes
        for feature in self._features:
            feature.cleanup(context)
        
        # Clear frame data
        context.clear_frame_data()
        
        self._frame_index += 1
    
    # ==================== Convenience ====================
    
    def render(self, camera: RenderCamera, 
              command_buffer: "CommandBuffer",
              width: int = 1920,
              height: int = 1080) -> RenderContext:
        """
        Complete render cycle in one call.
        
        Combines begin_frame, execute, and end_frame.
        """
        context = self.begin_frame(camera, command_buffer, width, height)
        self.execute(context)
        self.end_frame(context)
        return context
