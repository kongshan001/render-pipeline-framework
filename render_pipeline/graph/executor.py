"""
Render Graph Executor: Executes compiled render graphs.
"""

from typing import Any, Callable, Dict, List, Optional, TYPE_CHECKING
import time

from render_pipeline.graph.builder import CompiledGraph, PassNode
from render_pipeline.graph.resources import ResourcePool, ResourceRef

if TYPE_CHECKING:
    from render_pipeline.core.context import RenderContext


class RenderGraphExecutor:
    """
    Executes compiled render graphs with resource management.
    
    The executor handles:
    1. Resource allocation and deallocation
    2. Resource state transitions (barriers)
    3. Pass execution in optimized order
    4. Profiling and debugging support
    """
    
    def __init__(self):
        self._resource_pool = ResourcePool()
        self._current_resources: Dict[str, Any] = {}
        self._debug_mode = False
        self._pass_timings: Dict[str, float] = {}
    
    def set_debug_mode(self, enabled: bool) -> None:
        """Enable debug mode for verbose logging."""
        self._debug_mode = enabled
    
    def execute(self, graph: CompiledGraph, context: "RenderContext") -> None:
        """
        Execute the render graph.
        
        Args:
            graph: The compiled render graph
            context: The render context for this frame
        """
        if self._debug_mode:
            self._log_graph_info(graph)
        
        # Allocate resources
        self._allocate_resources(graph, context)
        
        # Execute passes in order
        for node in graph.passes:
            if node.is_culled:
                if self._debug_mode:
                    print(f"[RenderGraph] Culled pass: {node.name}")
                continue
            
            self._execute_pass(node, context)
        
        # Record timings to context
        for name, timing in self._pass_timings.items():
            context.timings[f"Pass_{name}"] = timing
        
        # Cleanup transient resources
        self._cleanup_resources()
    
    def _allocate_resources(self, graph: CompiledGraph, context: "RenderContext") -> None:
        """Allocate all resources needed by the graph."""
        for res_id, handle in graph.resources.items():
            if handle.is_imported:
                # Use the provided creator for imported resources
                if res_id in graph.resource_creators:
                    self._current_resources[res_id] = graph.resource_creators[res_id](handle)
            else:
                # Allocate transient resources via engine callback
                creator = self._get_resource_creator(handle, context)
                self._current_resources[res_id] = self._resource_pool.allocate(handle, creator)
    
    def _get_resource_creator(self, handle: ResourceRef, context: "RenderContext") -> Callable:
        """Get or create a resource creation function."""
        # This should be overridden by engine integration
        # Default implementation returns a placeholder
        def default_creator(h: ResourceRef) -> Any:
            if self._debug_mode:
                print(f"[RenderGraph] Creating resource: {h.name}")
            return {"handle": h, "data": None}  # Placeholder
        
        return default_creator
    
    def _execute_pass(self, node: PassNode, context: "RenderContext") -> None:
        """Execute a single render pass."""
        start_time = time.perf_counter()
        
        if self._debug_mode:
            print(f"[RenderGraph] Executing pass: {node.name}")
            for access in node.reads:
                print(f"  - Read: {access.handle.name} ({access.usage.name})")
            for access in node.writes:
                print(f"  - Write: {access.handle.name} ({access.usage.name})")
        
        # Bind resources to context
        for access in node.reads:
            res = self._current_resources.get(access.handle.id)
            if res:
                context.set_resource(access.handle.name, res)
        
        for access in node.writes:
            res = self._current_resources.get(access.handle.id)
            if res:
                context.set_resource(access.handle.name, res)
        
        # Execute the pass
        try:
            if node.execute_func:
                node.execute_func(context)
            elif node.render_pass:
                node.render_pass.execute(context)
            else:
                if self._debug_mode:
                    print(f"  [Warning] No execute function for pass: {node.name}")
        except Exception as e:
            print(f"[RenderGraph] Error in pass {node.name}: {e}")
            raise
        
        # Record timing
        elapsed = (time.perf_counter() - start_time) * 1000.0
        self._pass_timings[node.name] = elapsed
        context.mark_pass_executed(node.name)
        
        # Release resources that are no longer needed
        self._release_unused_resources(node, context)
    
    def _release_unused_resources(self, node: PassNode, context: "RenderContext") -> None:
        """Release resources whose lifetime has ended."""
        # This would compare against the graph's lifetime analysis
        # Simplified implementation for now
        pass
    
    def _cleanup_resources(self) -> None:
        """Cleanup resources after frame execution."""
        self._current_resources.clear()
    
    def _log_graph_info(self, graph: CompiledGraph) -> None:
        """Log debug information about the graph."""
        print(f"[RenderGraph] Compiled graph:")
        print(f"  - Total passes: {len(graph.passes)}")
        print(f"  - Culled passes: {sum(1 for p in graph.passes if p.is_culled)}")
        print(f"  - Resources: {len(graph.resources)}")
        
        print(f"\n[RenderGraph] Execution order:")
        for i, node in enumerate(graph.passes):
            status = " (CULLED)" if node.is_culled else ""
            print(f"  {i+1}. {node.name}{status}")
            if node.dependencies:
                print(f"     Depends on: {node.dependencies}")
    
    def get_timings(self) -> Dict[str, float]:
        """Get timing information for the last executed graph."""
        return self._pass_timings.copy()
    
    def get_resource_pool(self) -> ResourcePool:
        """Access the resource pool for engine integration."""
        return self._resource_pool
