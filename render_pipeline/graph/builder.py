"""
Render Graph Builder: Declarative API for constructing render graphs.

The builder collects passes and their resource dependencies,
then compiles them into an optimized execution graph.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, TypeVar
from collections import defaultdict
import uuid

from render_pipeline.graph.resources import (
    ResourceHandle,
    TextureHandle,
    BufferHandle,
    TextureDesc,
    BufferDesc,
    ResourceUsage,
    ResourceAccess,
    ResourceRef,
)
from render_pipeline.feature.base import ScriptableRenderPass


@dataclass
class PassNode:
    """Internal representation of a pass in the graph."""
    pass_id: str
    name: str
    render_pass: ScriptableRenderPass
    reads: List[ResourceAccess] = field(default_factory=list)
    writes: List[ResourceAccess] = field(default_factory=list)
    dependencies: Set[str] = field(default_factory=set)
    is_culled: bool = False
    execute_func: Optional[Callable] = None
    
    def add_access(self, access: ResourceAccess) -> None:
        if access.is_write:
            self.writes.append(access)
        else:
            self.reads.append(access)


@dataclass
class CompiledGraph:
    """A compiled, optimized render graph ready for execution."""
    passes: List[PassNode]
    resources: Dict[str, ResourceRef]
    resource_creators: Dict[str, Callable]
    
    def get_execution_order(self) -> List[str]:
        """Get the ordered list of pass IDs to execute."""
        return [p.pass_id for p in self.passes if not p.is_culled]


class RenderGraphBuilder:
    """
    Builder for constructing render graphs.
    
    This provides a declarative API where passes declare their
    resource dependencies, allowing the graph to:
    1. Automatically determine pass ordering
    2. Cull passes whose outputs are never read
    3. Manage resource lifetimes
    4. Enable resource aliasing for memory efficiency
    
    Example:
        >>> builder = RenderGraphBuilder()
        >>> 
        >>> # Declare resources
        >>> color = builder.create_texture("Color", 1920, 1080, "RGBA16F")
        >>> depth = builder.create_texture("Depth", 1920, 1080, "DEPTH24")
        >>> bloom = builder.create_texture("Bloom", 960, 540, "RGBA16F")
        >>> 
        >>> # Add opaque pass - writes to color/depth
        >>> opaque_pass = builder.add_pass("OpaquePass")
        >>> opaque_pass.write(color, ResourceUsage.COLOR_TARGET)
        >>> opaque_pass.write(depth, ResourceUsage.DEPTH_TARGET)
        >>> 
        >>> # Add bloom pass - reads color, writes bloom
        >>> bloom_pass = builder.add_pass("BloomPass")
        >>> bloom_pass.read(color)
        >>> bloom_pass.write(bloom)
        >>> 
        >>> # Add final pass - reads bloom
        >>> final_pass = builder.add_pass("FinalPass")
        >>> final_pass.read(bloom)
        >>> 
        >>> # Build optimized graph
        >>> graph = builder.build()
    """
    
    def __init__(self):
        self._passes: Dict[str, PassNode] = {}
        self._resources: Dict[str, ResourceRef] = {}
        self._resource_creators: Dict[str, Callable] = {}
        self._resource_first_use: Dict[str, str] = {}  # resource_id -> pass_id
        self._resource_last_use: Dict[str, str] = {}   # resource_id -> pass_id
        self._pass_order: List[str] = []
        
        # Imported (external) resources
        self._imported_resources: Set[str] = set()
    
    def reset(self) -> None:
        """Reset the builder for a new frame."""
        self._passes.clear()
        self._resources.clear()
        self._resource_creators.clear()
        self._resource_first_use.clear()
        self._resource_last_use.clear()
        self._pass_order.clear()
        self._imported_resources.clear()
    
    # ==================== Resource Management ====================
    
    def create_texture(
        self,
        name: str,
        width: int,
        height: int,
        format: str = "RGBA8",
        **kwargs
    ) -> TextureHandle:
        """
        Declare a transient texture resource.
        
        Transient textures are managed by the graph and can be
        aliased with other transient textures to save memory.
        """
        desc = TextureDesc(
            name=name,
            width=width,
            height=height,
            format=format,
            is_transient=True,
            **kwargs
        )
        handle = TextureHandle(name, desc)
        self._resources[handle.id] = handle
        return handle
    
    def create_buffer(
        self,
        name: str,
        size: int,
        format: str = "RAW",
        **kwargs
    ) -> BufferHandle:
        """Declare a transient buffer resource."""
        desc = BufferDesc(name=name, size=size, format=format, is_transient=True, **kwargs)
        handle = BufferHandle(name, desc)
        self._resources[handle.id] = handle
        return handle
    
    def import_texture(
        self,
        name: str,
        texture: Any,
        width: int,
        height: int,
        format: str = "RGBA8"
    ) -> TextureHandle:
        """
        Import an external texture (not managed by graph).
        
        Use for backbuffer, camera target, or other pre-existing textures.
        """
        desc = TextureDesc(name=name, width=width, height=height, format=format)
        desc.is_transient = False
        handle = TextureHandle(name, desc)
        handle._is_imported = True
        handle._is_transient = False
        
        # Store the actual resource
        self._resources[handle.id] = handle
        self._resource_creators[handle.id] = lambda h: texture
        self._imported_resources.add(handle.id)
        
        return handle
    
    # ==================== Pass Management ====================
    
    def add_pass(
        self,
        name: str,
        render_pass: Optional[ScriptableRenderPass] = None,
    ) -> "PassBuilder":
        """
        Add a render pass to the graph.
        
        Returns a PassBuilder for declaring resource accesses.
        """
        pass_id = f"{name}_{uuid.uuid4().hex[:8]}"
        
        node = PassNode(
            pass_id=pass_id,
            name=name,
            render_pass=render_pass,
        )
        
        self._passes[pass_id] = node
        self._pass_order.append(pass_id)
        
        return PassBuilder(self, node)
    
    def _record_access(
        self,
        node: PassNode,
        handle: ResourceRef,
        usage: ResourceUsage,
        stage: str = "GRAPHICS"
    ) -> ResourceRef:
        """Record a resource access for dependency tracking."""
        access = ResourceAccess(handle=handle, usage=usage, stage=stage)
        node.add_access(access)
        
        # Track resource lifetime
        if handle.id not in self._resource_first_use:
            self._resource_first_use[handle.id] = node.pass_id
        self._resource_last_use[handle.id] = node.pass_id
        
        # If writing, return new version
        if access.is_write and not handle.is_imported:
            return handle.create_version()
        
        return handle
    
    # ==================== Graph Compilation ====================
    
    def build(self) -> CompiledGraph:
        """
        Build and optimize the render graph.
        
        This performs:
        1. Dependency analysis
        2. Pass culling (remove passes with unused outputs)
        3. Topological sort for execution order
        4. Resource lifetime calculation
        """
        # Build dependency graph
        self._analyze_dependencies()
        
        # Cull unused passes
        self._cull_passes()
        
        # Topological sort
        sorted_passes = self._topological_sort()
        
        return CompiledGraph(
            passes=sorted_passes,
            resources=self._resources,
            resource_creators=self._resource_creators,
        )
    
    def _analyze_dependencies(self) -> None:
        """Analyze pass dependencies based on resource accesses."""
        # Map resource -> last writer
        resource_writer: Dict[str, str] = {}
        
        for pass_id in self._pass_order:
            node = self._passes[pass_id]
            
            # Check reads - depends on last writer
            for access in node.reads:
                res_id = access.handle.id
                if res_id in resource_writer:
                    node.dependencies.add(resource_writer[res_id])
            
            # Check writes - depends on last reader/writer
            for access in node.writes:
                res_id = access.handle.id
                if res_id in resource_writer:
                    node.dependencies.add(resource_writer[res_id])
                resource_writer[res_id] = pass_id
    
    def _cull_passes(self) -> None:
        """Cull passes whose outputs are never consumed."""
        # Find all resources that are actually used as inputs
        used_resources: Set[str] = set()
        for node in self._passes.values():
            for access in node.reads:
                used_resources.add(access.handle.id)
        
        # Mark passes as culled if their outputs aren't used
        # (unless they write to imported resources like backbuffer)
        for node in self._passes.values():
            has_used_output = False
            
            for access in node.writes:
                if access.handle.id in used_resources:
                    has_used_output = True
                    break
                if access.handle.is_imported:
                    has_used_output = True
                    break
            
            node.is_culled = not has_used_output
    
    def _topological_sort(self) -> List[PassNode]:
        """Sort passes in dependency order."""
        # Kahn's algorithm
        in_degree: Dict[str, int] = {pid: 0 for pid in self._passes}
        
        for node in self._passes.values():
            if node.is_culled:
                continue
            for dep in node.dependencies:
                if dep in in_degree and not self._passes[dep].is_culled:
                    in_degree[node.pass_id] += 1
        
        # Start with passes that have no dependencies
        queue = [pid for pid, deg in in_degree.items() if deg == 0]
        result: List[PassNode] = []
        
        while queue:
            # Sort queue to maintain original order for ties
            queue.sort(key=lambda p: self._pass_order.index(p) if p in self._pass_order else 999)
            
            pass_id = queue.pop(0)
            node = self._passes[pass_id]
            
            if not node.is_culled:
                result.append(node)
            
            # Reduce in-degree of dependent passes
            for other_node in self._passes.values():
                if pass_id in other_node.dependencies:
                    in_degree[other_node.pass_id] -= 1
                    if in_degree[other_node.pass_id] == 0:
                        queue.append(other_node.pass_id)
        
        return result


class PassBuilder:
    """
    Builder for declaring a pass's resource accesses.
    
    Returned by RenderGraphBuilder.add_pass() for fluent API.
    """
    
    def __init__(self, graph_builder: RenderGraphBuilder, node: PassNode):
        self._graph = graph_builder
        self._node = node
    
    def read(
        self,
        handle: ResourceRef,
        usage: ResourceUsage = ResourceUsage.SHADER_READ,
        stage: str = "GRAPHICS"
    ) -> "PassBuilder":
        """Declare that this pass reads a resource."""
        self._graph._record_access(self._node, handle, usage, stage)
        return self
    
    def write(
        self,
        handle: ResourceRef,
        usage: ResourceUsage = ResourceUsage.COLOR_TARGET,
        stage: str = "GRAPHICS"
    ) -> "PassBuilder":
        """Declare that this pass writes to a resource."""
        self._graph._record_access(self._node, handle, usage, stage)
        return self
    
    def read_write(
        self,
        handle: ResourceRef,
        usage: ResourceUsage = ResourceUsage.READ_WRITE,
        stage: str = "GRAPHICS"
    ) -> "PassBuilder":
        """Declare that this pass both reads and writes a resource."""
        self._graph._record_access(self._node, handle, usage, stage)
        return self
    
    def set_execute_func(self, func: Callable) -> "PassBuilder":
        """Set a custom execute function for this pass."""
        self._node.execute_func = func
        return self
    
    def depends_on(self, pass_name: str) -> "PassBuilder":
        """Add an explicit dependency on another pass."""
        for pid, node in self._graph._passes.items():
            if node.name == pass_name:
                self._node.dependencies.add(pid)
                break
        return self
