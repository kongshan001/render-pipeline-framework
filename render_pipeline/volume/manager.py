"""
Volume Manager: Manages volume blending based on camera position.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Type
import math

from render_pipeline.volume.base import VolumeComponent, VolumeStack, VolumeBounds


@dataclass
class VolumeInstance:
    """Internal representation of a registered volume."""
    component: VolumeComponent
    bounds: VolumeBounds
    priority: int
    weight: float
    enabled: bool = True


class VolumeManager:
    """
    Manages spatial volumes and provides blended parameter stacks.
    
    This is the core of the Volume layer. It tracks all volumes,
    computes blend weights based on camera position, and produces
    VolumeStack instances with blended parameters.
    
    Example:
        >>> manager = VolumeManager()
        >>> manager.add_volume(BloomVolume(intensity=1.5))
        >>> 
        >>> # Get blended stack for camera position
        >>> stack = manager.get_stack((10, 5, 10))
        >>> bloom = stack.get_component(BloomVolume)
    """
    
    def __init__(self, global_blend_distance: float = 1.0):
        self._volumes: Dict[str, VolumeInstance] = {}
        self._cached_stack: Optional[VolumeStack] = None
        self._cached_position: Optional[Tuple[float, float, float]] = None
        self._global_blend_distance = global_blend_distance
    
    def add_volume(self, component: VolumeComponent) -> str:
        """
        Add a volume component to the manager.
        
        Args:
            component: The VolumeComponent to add
            
        Returns:
            The volume ID for later removal
        """
        instance = VolumeInstance(
            component=component,
            bounds=component.bounds,
            priority=component.priority,
            weight=component.weight,
            enabled=component.enabled,
        )
        self._volumes[component.id] = instance
        self._invalidate_cache()
        return component.id
    
    def remove_volume(self, volume_id: str) -> bool:
        """Remove a volume by its ID."""
        if volume_id in self._volumes:
            del self._volumes[volume_id]
            self._invalidate_cache()
            return True
        return False
    
    def update_volume(self, volume_id: str, **kwargs) -> bool:
        """Update volume properties."""
        instance = self._volumes.get(volume_id)
        if not instance:
            return False
        
        for key, value in kwargs.items():
            if hasattr(instance, key):
                setattr(instance, key, value)
        
        self._invalidate_cache()
        return True
    
    def _invalidate_cache(self) -> None:
        """Invalidate the cached stack."""
        self._cached_stack = None
        self._cached_position = None
    
    def get_stack(self, position: Tuple[float, float, float]) -> VolumeStack:
        """
        Get the blended volume stack for a given position.
        
        This method is called each frame to get the current
        blended parameters based on camera position.
        
        Args:
            position: Camera world position (x, y, z)
            
        Returns:
            A VolumeStack with blended components
        """
        # Check cache
        if self._cached_stack and self._cached_position == position:
            return self._cached_stack
        
        stack = VolumeStack()
        
        # Group volumes by component type
        type_groups: Dict[str, List[VolumeInstance]] = {}
        
        for instance in self._volumes.values():
            if not instance.enabled:
                continue
            
            # Check if position is within influence
            weight = self._calculate_weight(instance, position)
            if weight <= 0:
                continue
            
            comp_id = instance.component.component_id()
            if comp_id not in type_groups:
                type_groups[comp_id] = []
            type_groups[comp_id].append(instance)
        
        # Blend each component type
        for comp_id, instances in type_groups.items():
            # Sort by priority (lower first, so higher priority overrides)
            instances.sort(key=lambda i: i.priority)
            
            # Blend all instances
            blended = None
            for instance in instances:
                weight = self._calculate_weight(instance, position)
                if weight <= 0:
                    continue
                
                if blended is None:
                    blended = instance.component
                else:
                    blended = blended.blend_with(instance.component, weight)
            
            if blended is not None:
                stack.add_component(blended)
        
        # Cache result
        self._cached_stack = stack
        self._cached_position = position
        
        return stack
    
    def _calculate_weight(self, instance: VolumeInstance, 
                         position: Tuple[float, float, float]) -> float:
        """Calculate the influence weight of a volume at a position."""
        bounds = instance.bounds
        
        # Check if inside bounds
        if not bounds.contains(position):
            return 0.0
        
        # Calculate blend weight
        blend_dist = self._global_blend_distance
        weight = bounds.blend_weight(position, blend_dist)
        
        return weight * instance.weight
    
    def update(self, context) -> None:
        """
        Update the volume system for a new frame.
        
        Called automatically by the pipeline at frame start.
        """
        # Pre-compute stack for camera position
        position = context.camera.position
        self.get_stack(position)
    
    def get_all_volumes(self) -> List[VolumeComponent]:
        """Get all registered volume components."""
        return [inst.component for inst in self._volumes.values()]
    
    def clear(self) -> None:
        """Remove all volumes."""
        self._volumes.clear()
        self._invalidate_cache()
