"""
Core module: Base classes and pipeline orchestration.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Optional, Protocol, TypeVar, Generic
import uuid


class Priority(Enum):
    """Priority levels for ordering components."""
    LOWEST = 0
    LOW = 25
    BELOW_NORMAL = 50
    NORMAL = 75
    ABOVE_NORMAL = 100
    HIGH = 125
    HIGHEST = 150


T = TypeVar("T")


class BaseComponent(ABC):
    """Base class for all pipeline components."""
    
    def __init__(self, name: Optional[str] = None):
        self._id = str(uuid.uuid4())
        self._name = name or self.__class__.__name__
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


class BasePass(ABC):
    """
    Base class for render passes.
    
    Similar to Unity's ScriptableRenderPass, this defines a single
    unit of rendering work within the pipeline.
    """
    
    def __init__(self, name: Optional[str] = None):
        self._id = str(uuid.uuid4())
        self._name = name or self.__class__.__name__
        self._enabled = True
        self._priority = Priority.NORMAL
    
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
    
    @property
    def priority(self) -> Priority:
        return self._priority
    
    @priority.setter
    def priority(self, value: Priority) -> None:
        self._priority = value
    
    @abstractmethod
    def execute(self, context: "RenderContext") -> None:
        """
        Execute this render pass.
        
        Args:
            context: The current render context containing camera, 
                    volume data, and command buffer.
        """
        pass
    
    def on_camera_setup(self, context: "RenderContext") -> None:
        """Called before rendering each camera. Override for setup logic."""
        pass
    
    def on_camera_cleanup(self, context: "RenderContext") -> None:
        """Called after rendering each camera. Override for cleanup logic."""
        pass
    
    def __lt__(self, other: "BasePass") -> bool:
        return self._priority.value < other._priority.value
    
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name={self._name} priority={self._priority.name}>"


class CommandBuffer(ABC):
    """
    Abstract command buffer for recording rendering commands.
    
    Engine-specific implementations should inherit from this class
    and implement the abstract methods using their native APIs.
    """
    
    @abstractmethod
    def draw_mesh(self, mesh: Any, material: Any, **kwargs) -> None:
        """Draw a mesh with the given material."""
        pass
    
    @abstractmethod
    def draw_procedural(self, topology: str, vertex_count: int, **kwargs) -> None:
        """Draw procedural geometry."""
        pass
    
    @abstractmethod
    def set_render_target(self, target: Any, depth: Optional[Any] = None) -> None:
        """Set the current render target."""
        pass
    
    @abstractmethod
    def clear_render_target(self, clear_color: bool = True, 
                           clear_depth: bool = True,
                           color: tuple = (0, 0, 0, 1),
                           depth: float = 1.0) -> None:
        """Clear the current render target."""
        pass
    
    @abstractmethod
    def blit(self, source: Any, destination: Any, material: Optional[Any] = None) -> None:
        """Copy/blit from source to destination, optionally using a material."""
        pass
    
    @abstractmethod
    def set_view_projection(self, view: Any, projection: Any) -> None:
        """Set view and projection matrices."""
        pass
    
    @abstractmethod
    def set_shader_float(self, name: str, value: float) -> None:
        """Set a float shader parameter."""
        pass
    
    @abstractmethod
    def set_shader_texture(self, name: str, texture: Any) -> None:
        """Set a texture shader parameter."""
        pass
