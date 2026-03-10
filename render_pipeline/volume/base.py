"""
Volume base classes: Data containers for rendering parameters.

The Volume system is the "What to render" layer - it defines
parameters that can be blended spatially based on camera position.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Dict, Generic, TypeVar, Optional, ClassVar, List
import uuid


class BlendMode(Enum):
    """Volume blending modes."""
    OVERRIDE = auto()  # Direct override, no blending
    ADDITIVE = auto()  # Add to previous value
    MULTIPLY = auto()  # Multiply with previous value
    MIX = auto()       # Linear interpolation based on weight


@dataclass
class VolumeBounds:
    """Spatial bounds for a volume."""
    center: tuple = (0.0, 0.0, 0.0)
    size: tuple = (10.0, 10.0, 10.0)
    
    def contains(self, point: tuple) -> bool:
        """Check if a point is inside this volume."""
        cx, cy, cz = self.center
        sx, sy, sz = self.size
        
        return (
            abs(point[0] - cx) <= sx / 2 and
            abs(point[1] - cy) <= sy / 2 and
            abs(point[2] - cz) <= sz / 2
        )
    
    def distance(self, point: tuple) -> float:
        """Calculate distance from point to volume center."""
        import math
        dx = point[0] - self.center[0]
        dy = point[1] - self.center[1]
        dz = point[2] - self.center[2]
        return math.sqrt(dx*dx + dy*dy + dz*dz)
    
    def blend_weight(self, point: tuple, blend_distance: float) -> float:
        """
        Calculate blend weight based on distance from volume center.
        
        This is the standard Unity-like behavior where:
        - At center: weight = 1.0
        - At blend_distance: weight = 0.0
        - Linearly interpolates between
        
        Args:
            point: Camera position
            blend_distance: Distance from center over which to blend (0 = full weight everywhere)
            
        Returns:
            Weight in range [0, 1]
        """
        if blend_distance <= 0:
            return 1.0
        
        # Calculate distance from volume center
        dist = self.distance(point)
        
        # Normalize distance (0 at center, >1 beyond blend_distance)
        normalized_dist = dist / blend_distance
        
        # Clamp to [0, 1]
        return max(0.0, min(1.0, 1.0 - normalized_dist))


T = TypeVar("T")


@dataclass
class VolumeParameter(Generic[T]):
    """
    A single parameter within a volume component.
    
    Supports value override and blend mode for parameter-level control.
    """
    value: T
    override: bool = True
    blend_mode: BlendMode = BlendMode.MIX
    
    def __post_init__(self):
        # Track if this parameter was explicitly set
        self._has_value = True
    
    @classmethod
    def with_default(cls, default: T) -> "VolumeParameter[T]":
        """Create a parameter with a default value that can be overridden."""
        return cls(value=default, override=False)
    
    def blend(self, other: "VolumeParameter[T]", weight: float) -> T:
        """
        Blend this parameter with another based on weight.
        
        Args:
            other: The parameter to blend with
            weight: Blend weight (0 = this, 1 = other)
            
        Returns:
            The blended value
        """
        if not other.override:
            return self.value
        
        if not self.override:
            return other.value
        
        if self.blend_mode == BlendMode.OVERRIDE:
            return other.value
        
        if self.blend_mode == BlendMode.ADDITIVE:
            return self.value + other.value * weight
        
        if self.blend_mode == BlendMode.MULTIPLY:
            return self.value * (other.value ** weight)
        
        # MIX (default linear interpolation)
        if isinstance(self.value, (int, float)):
            return self.value * (1 - weight) + other.value * weight
        
        if isinstance(self.value, tuple):
            return tuple(
                a * (1 - weight) + b * weight 
                for a, b in zip(self.value, other.value)
            )
        
        # Non-numeric types: just return other if weight > 0.5
        return other.value if weight > 0.5 else self.value


class VolumeComponent(ABC):
    """
    Base class for volume components containing render parameters.
    
    Each component defines a set of parameters that can be blended
    spatially. Examples: BloomVolume, TonemappingVolume, FogVolume.
    
    Attributes:
        bounds: Spatial bounds of this volume
        priority: Higher priority volumes override lower ones
        weight: Base weight for blending
        blend_distance: Distance over which to blend at edges
    """
    
    # Class-level registry for component types
    _component_types: ClassVar[Dict[str, type]] = {}
    
    def __init__(
        self,
        bounds: Optional[VolumeBounds] = None,
        priority: int = 0,
        weight: float = 1.0,
        blend_distance: float = 1.0,
    ):
        self._id = str(uuid.uuid4())
        self._name = self.__class__.__name__
        self.bounds = bounds or VolumeBounds()
        self.priority = priority
        self.weight = weight
        self.blend_distance = blend_distance
        self._enabled = True
    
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
    
    @classmethod
    @abstractmethod
    def component_id(cls) -> str:
        """Unique identifier for this component type."""
        pass
    
    @property
    @abstractmethod
    def is_active(self) -> bool:
        """
        Whether this component has any active effect.
        
        Used for pass culling - if inactive, dependent passes can be skipped.
        """
        pass
    
    def get_blend_weight(self, point: tuple) -> float:
        """Calculate blend weight at a given point."""
        if not self._enabled:
            return 0.0
        return self.bounds.blend_weight(point, self.blend_distance) * self.weight
    
    @abstractmethod
    def blend_with(self, other: "VolumeComponent", weight: float) -> "VolumeComponent":
        """
        Blend this component with another.
        
        Args:
            other: Component to blend with
            weight: Weight for other (0 = this, 1 = other)
            
        Returns:
            A new blended component
        """
        pass
    
    def __init_subclass__(cls, **kwargs):
        """Register component types automatically."""
        super().__init_subclass__(**kwargs)
        # Will be registered when component_id is implemented
        VolumeComponent._component_types[cls.__name__] = cls


class VolumeStack:
    """
    A stack of blended volume components for a single camera.
    
    This is the primary interface for render passes to query
    the current blended parameter values.
    """
    
    def __init__(self):
        self._components: Dict[str, VolumeComponent] = {}
    
    def add_component(self, component: VolumeComponent) -> None:
        """Add or blend a component into the stack."""
        comp_id = component.component_id()
        
        if comp_id in self._components:
            existing = self._components[comp_id]
            self._components[comp_id] = existing.blend_with(component, component.weight)
        else:
            self._components[comp_id] = component
    
    def get_component(self, component_type: type) -> Optional[VolumeComponent]:
        """
        Get a blended component by type.
        
        Args:
            component_type: The VolumeComponent subclass to retrieve
            
        Returns:
            The blended component, or None if not present
        """
        if isinstance(component_type, str):
            return self._components.get(component_type)
        
        comp_id = getattr(component_type, 'component_id', lambda: None)()
        if comp_id is None:
            # Fallback to class name
            comp_id = component_type.__name__
        
        return self._components.get(comp_id)
    
    def has_component(self, component_type: type) -> bool:
        """Check if a component type is present and active."""
        comp = self.get_component(component_type)
        return comp is not None and comp.is_active
    
    def clear(self) -> None:
        """Clear all components."""
        self._components.clear()
    
    def __contains__(self, component_type: type) -> bool:
        return self.has_component(component_type)
