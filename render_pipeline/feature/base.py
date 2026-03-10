"""
Render Feature base classes: Logic injection layer.

Render Features are the "Where to inject" layer - they define
modular rendering logic that can be plugged into the pipeline
without modifying core rendering code.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Dict, List, Optional, Type, TYPE_CHECKING
import uuid

from render_pipeline.core.base import BasePass, Priority

if TYPE_CHECKING:
    from render_pipeline.core.pipeline import Pipeline
    from render_pipeline.core.context import RenderContext
    from render_pipeline.graph.builder import RenderGraphBuilder


class PassEvent(Enum):
    """
    Points in the pipeline where passes can be injected.
    
    Similar to Unity's RenderPassEvent, this defines the execution
    order relative to built-in pipeline passes.
    """
    # Before rendering
    BEFORE_RENDERING = auto()
    
    # Main rendering
    OPAQUE = auto()
    AFTER_OPAQUES = auto()
    TRANSPARENT = auto()
    AFTER_TRANSPARENTS = auto()
    
    # Post-processing
    BEFORE_POST_PROCESSING = auto()
    POST_PROCESSING = auto()
    AFTER_POST_PROCESSING = auto()
    
    # Final output
    BEFORE_RENDER_TARGET_BLIT = auto()
    AFTER_RENDER = auto()


@dataclass
class PassInjectionPoint:
    """Defines where a pass should be injected."""
    event: PassEvent
    priority: int = 0  # Within the event, lower = earlier
    
    def __lt__(self, other: "PassInjectionPoint") -> bool:
        if self.event.value != other.event.value:
            return self.event.value < other.event.value
        return self.priority < other.priority


class ScriptableRenderPass(BasePass):
    """
    Base class for custom render passes.
    
    Similar to Unity's ScriptableRenderPass, this is the fundamental
    unit of rendering work that can be injected into the pipeline.
    
    Subclasses should:
    1. Override execute() to perform rendering
    2. Optionally override on_camera_setup/cleanup
    3. Declare resources via RenderGraph when available
    """
    
    def __init__(
        self,
        name: Optional[str] = None,
        event: PassEvent = PassEvent.POST_PROCESSING,
        priority: Priority = Priority.NORMAL,
    ):
        super().__init__(name)
        self._event = event
        self._injection_priority = priority.value
        self._injection_point = PassInjectionPoint(event, self._injection_priority)
    
    @property
    def event(self) -> PassEvent:
        return self._event
    
    @property
    def injection_point(self) -> PassInjectionPoint:
        return self._injection_point
    
    def requires_volume_component(self) -> Optional[Type["VolumeComponent"]]:
        """
        Declare which volume component this pass depends on.
        
        Returns:
            The VolumeComponent subclass, or None if no dependency
        """
        return None
    
    def should_execute(self, context: "RenderContext") -> bool:
        """
        Check if this pass should execute this frame.
        
        Default implementation checks volume component if declared.
        Override for custom culling logic.
        """
        vol_type = self.requires_volume_component()
        if vol_type is not None:
            stack = context.volume_manager.get_stack(context.camera.position)
            component = stack.get_component(vol_type)
            if component is None or not component.is_active:
                return False
        return self._enabled


class RenderFeature(ABC):
    """
    Base class for render features.
    
    Render Features are plugins that inject one or more render passes
    into the pipeline. They serve as the bridge between Volume data
    and Render Graph execution.
    
    A typical feature:
    1. Reads parameters from Volume components
    2. Creates/configures render passes
    3. Injects passes into the render graph
    
    Example:
        >>> class BloomFeature(RenderFeature):
        ...     def setup(self, pipeline):
        ...         self._pass = BloomPass()
        ...     
        ...     def inject_passes(self, builder, context):
        ...         bloom_vol = context.get_volume_component(BloomVolume)
        ...         if bloom_vol and bloom_vol.is_active:
        ...             self._pass.set_parameters(bloom_vol)
        ...             builder.add_pass(self._pass)
    """
    
    def __init__(self, name: Optional[str] = None):
        self._id = str(uuid.uuid4())
        self._name = name or self.__class__.__name__
        self._enabled = True
        self._passes: List[ScriptableRenderPass] = []
    
    @property
    def id(self) -> str:
        return self._id
    
    @property
    def name(self) -> str:
        return self._name
    
    @property
    def enabled(self) -> bool:
        return self._enabled
    
    @enabled.setter
    def enabled(self, value: bool) -> None:
        self._enabled = value
    
    def setup(self, pipeline: "Pipeline") -> None:
        """
        Setup this feature. Called once when added to pipeline.
        
        Override to create passes and register resources.
        """
        pass
    
    @abstractmethod
    def inject_passes(self, builder: "RenderGraphBuilder", 
                     context: "RenderContext") -> None:
        """
        Inject passes into the render graph for this frame.
        
        This is called each frame. Implementations should:
        1. Query volume components for parameters
        2. Configure passes based on parameters
        3. Add passes to the builder
        
        Args:
            builder: The render graph builder
            context: Current render context
        """
        pass
    
    def cleanup(self, context: "RenderContext") -> None:
        """
        Cleanup after frame rendering.
        
        Override to release per-frame resources.
        """
        pass
    
    def get_passes(self) -> List[ScriptableRenderPass]:
        """Get all passes owned by this feature."""
        return self._passes
    
    def add_pass(self, render_pass: ScriptableRenderPass) -> None:
        """Add a pass to this feature."""
        self._passes.append(render_pass)


class FeatureRegistry:
    """
    Registry for render feature types.
    
    Allows dynamic discovery and instantiation of features.
    """
    
    _features: Dict[str, Type[RenderFeature]] = {}
    
    @classmethod
    def register(cls, feature_class: Type[RenderFeature]) -> None:
        """Register a feature class."""
        cls._features[feature_class.__name__] = feature_class
    
    @classmethod
    def get(cls, name: str) -> Optional[Type[RenderFeature]]:
        """Get a feature class by name."""
        return cls._features.get(name)
    
    @classmethod
    def create(cls, name: str, **kwargs) -> Optional[RenderFeature]:
        """Create a feature instance by name."""
        feature_class = cls.get(name)
        if feature_class:
            return feature_class(**kwargs)
        return None
    
    @classmethod
    def list_features(cls) -> List[str]:
        """List all registered feature names."""
        return list(cls._features.keys())
