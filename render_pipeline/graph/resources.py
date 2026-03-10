"""
Render Graph resources: Typed handles for GPU resources.

Resources are declared with usage flags, allowing the graph
to automatically manage lifecycles and dependencies.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum, auto, Flag
from typing import Any, Dict, List, Optional, Set, Tuple, Union
import uuid


class ResourceType(Enum):
    """Types of GPU resources."""
    TEXTURE_1D = auto()
    TEXTURE_2D = auto()
    TEXTURE_3D = auto()
    TEXTURE_CUBE = auto()
    BUFFER = auto()
    ACCELERATION_STRUCTURE = auto()  # For ray tracing


class ResourceUsage(Flag):
    """How a resource is used by a pass."""
    NONE = 0
    READ = auto()
    WRITE = auto()
    READ_WRITE = auto()
    SHADER_RESOURCE = auto()
    UNORDERED_ACCESS = auto()
    DEPTH_STENCIL = auto()
    RENDER_TARGET = auto()
    
    # Convenience combinations
    COLOR_TARGET = RENDER_TARGET | WRITE
    DEPTH_TARGET = DEPTH_STENCIL | WRITE
    SHADER_READ = SHADER_RESOURCE | READ


@dataclass
class TextureDesc:
    """Description for creating a texture."""
    name: str
    width: int = 1920
    height: int = 1080
    depth: int = 1
    format: str = "RGBA8"  # Engine-specific format name
    mip_levels: int = 1
    array_size: int = 1
    is_cubemap: bool = False
    enable_random_write: bool = False
    is_transient: bool = True  # Can be aliased/reused
    
    def __hash__(self):
        return hash((self.name, self.width, self.height, self.format))


@dataclass
class BufferDesc:
    """Description for creating a buffer."""
    name: str
    size: int
    format: str = "RAW"  # RAW, STRUCTURED, TYPED
    stride: int = 0  # For structured buffers
    enable_random_write: bool = False
    is_transient: bool = True
    
    def __hash__(self):
        return hash((self.name, self.size, self.format))


class ResourceHandle(ABC):
    """Base class for typed resource handles."""
    
    def __init__(self, name: str, resource_type: ResourceType):
        self._id = str(uuid.uuid4())
        self._name = name
        self._type = resource_type
        self._version = 0
        self._is_imported = False
        self._is_transient = True
    
    @property
    def id(self) -> str:
        return self._id
    
    @property
    def name(self) -> str:
        return self._name
    
    @property
    def resource_type(self) -> ResourceType:
        return self._type
    
    @property
    def version(self) -> int:
        return self._version
    
    @property
    def is_imported(self) -> bool:
        """Whether this is an external resource (not managed by graph)."""
        return self._is_imported
    
    @property
    def is_transient(self) -> bool:
        """Whether this resource can be aliased with others."""
        return self._is_transient
    
    def create_version(self) -> "ResourceHandle":
        """Create a new version of this handle (for write tracking)."""
        new_handle = self._clone()
        new_handle._version = self._version + 1
        new_handle._id = str(uuid.uuid4())
        return new_handle
    
    @abstractmethod
    def _clone(self) -> "ResourceHandle":
        pass
    
    def __hash__(self):
        return hash(self._id)
    
    def __eq__(self, other):
        if not isinstance(other, ResourceHandle):
            return False
        return self._id == other._id


class TextureHandle(ResourceHandle):
    """Handle to a texture resource."""
    
    def __init__(self, name: str, desc: Optional[TextureDesc] = None):
        super().__init__(name, ResourceType.TEXTURE_2D)
        self._desc = desc or TextureDesc(name=name)
        
        # Determine texture dimension type
        if desc:
            if desc.is_cubemap:
                self._type = ResourceType.TEXTURE_CUBE
            elif desc.depth > 1:
                self._type = ResourceType.TEXTURE_3D
    
    @property
    def desc(self) -> TextureDesc:
        return self._desc
    
    @property
    def width(self) -> int:
        return self._desc.width
    
    @property
    def height(self) -> int:
        return self._desc.height
    
    @property
    def format(self) -> str:
        return self._desc.format
    
    def _clone(self) -> "TextureHandle":
        handle = TextureHandle(self._name, self._desc)
        handle._type = self._type
        handle._version = self._version
        handle._is_imported = self._is_imported
        handle._is_transient = self._is_transient
        return handle


class BufferHandle(ResourceHandle):
    """Handle to a buffer resource."""
    
    def __init__(self, name: str, desc: Optional[BufferDesc] = None):
        super().__init__(name, ResourceType.BUFFER)
        self._desc = desc or BufferDesc(name=name, size=0)
    
    @property
    def desc(self) -> BufferDesc:
        return self._desc
    
    @property
    def size(self) -> int:
        return self._desc.size
    
    def _clone(self) -> "BufferHandle":
        handle = BufferHandle(self._name, self._desc)
        handle._version = self._version
        handle._is_imported = self._is_imported
        handle._is_transient = self._is_transient
        return handle


# Type alias for any resource handle
ResourceRef = Union[TextureHandle, BufferHandle]


@dataclass
class ResourceAccess:
    """Describes how a pass accesses a resource."""
    handle: ResourceRef
    usage: ResourceUsage
    stage: str = "GRAPHICS"  # GRAPHICS, COMPUTE, COPY, etc.
    
    @property
    def is_read(self) -> bool:
        return bool(self.usage & (ResourceUsage.READ | ResourceUsage.SHADER_RESOURCE))
    
    @property
    def is_write(self) -> bool:
        return bool(self.usage & (ResourceUsage.WRITE | ResourceUsage.UNORDERED_ACCESS))


class ResourcePool:
    """
    Pool for managing resource allocation and aliasing.
    
    This is where the memory optimization happens - transient resources
    with non-overlapping lifetimes can share the same GPU memory.
    """
    
    def __init__(self):
        self._resources: Dict[str, Any] = {}  # id -> actual GPU resource
        self._aliases: Dict[str, str] = {}  # handle_id -> aliased_resource_id
        self._active: Set[str] = set()
    
    def allocate(
        self, 
        handle: ResourceRef,
        create_func: callable
    ) -> Any:
        """
        Allocate a resource, potentially aliasing with existing ones.
        
        Args:
            handle: The resource handle to allocate
            create_func: Engine-specific function to create the resource
            
        Returns:
            The actual GPU resource
        """
        # Check if we can alias
        if handle.is_transient:
            aliased = self._find_aliasable_resource(handle)
            if aliased:
                self._aliases[handle.id] = aliased
                return self._resources[aliased]
        
        # Create new resource
        resource = create_func(handle)
        self._resources[handle.id] = resource
        self._active.add(handle.id)
        return resource
    
    def _find_aliasable_resource(self, handle: ResourceRef) -> Optional[str]:
        """Find a resource that can be aliased with this one."""
        # Simple implementation: find inactive resource of same size/type
        # Real implementation would track lifetimes properly
        for res_id, resource in self._resources.items():
            if res_id not in self._active:
                # Check compatibility
                # (simplified - real impl checks size, format, etc.)
                return res_id
        return None
    
    def release(self, handle_id: str) -> None:
        """Mark a resource as no longer active (can be aliased)."""
        self._active.discard(handle_id)
    
    def get(self, handle_id: str) -> Optional[Any]:
        """Get an allocated resource by handle ID."""
        # Check alias first
        aliased = self._aliases.get(handle_id)
        if aliased:
            return self._resources.get(aliased)
        return self._resources.get(handle_id)
    
    def clear(self) -> None:
        """Clear all resources."""
        self._resources.clear()
        self._aliases.clear()
        self._active.clear()
