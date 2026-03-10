"""
Render Pipeline Framework
=========================

A modular render pipeline framework inspired by Unity's modern rendering architecture.

Three-Layer Architecture:
- Volume: Data & Configuration Layer (What to render)
- Render Feature: Logic Injection Layer (Where to inject)
- Render Graph: Execution & Optimization Layer (How to execute)

Example:
    >>> from render_pipeline import Pipeline, Volume, RenderFeature, RenderGraph
    >>> 
    >>> # Create pipeline
    >>> pipeline = Pipeline()
    >>> 
    >>> # Add volume for post-processing settings
    >>> bloom_volume = BloomVolume(intensity=1.5, threshold=0.8)
    >>> pipeline.add_volume(bloom_volume)
    >>> 
    >>> # Add render feature
    >>> bloom_feature = BloomRenderFeature()
    >>> pipeline.add_feature(bloom_feature)
    >>> 
    >>> # Execute with render graph
    >>> pipeline.render(context)
"""

from render_pipeline.core.pipeline import Pipeline
from render_pipeline.core.context import RenderContext, RenderCamera
from render_pipeline.core.base import BasePass, BaseComponent, Priority

from render_pipeline.volume.manager import VolumeManager
from render_pipeline.volume.base import VolumeComponent, VolumeStack, BlendMode

from render_pipeline.feature.base import RenderFeature, FeatureRegistry
from render_pipeline.feature.passes import ScriptableRenderPass, PassEvent

from render_pipeline.graph.builder import RenderGraphBuilder
from render_pipeline.graph.executor import RenderGraphExecutor
from render_pipeline.graph.resources import ResourceType, TextureHandle, BufferHandle, ResourceUsage
from render_pipeline.feature.base import PassInjectionPoint

__version__ = "0.1.0"
__all__ = [
    # Core
    "Pipeline",
    "RenderContext",
    "RenderCamera",
    "BasePass",
    "BaseComponent",
    # Volume
    "VolumeManager",
    "VolumeComponent",
    "VolumeStack",
    "BlendMode",
    # Feature
    "RenderFeature",
    "FeatureRegistry",
    "ScriptableRenderPass",
    "PassEvent",
    "PassInjectionPoint",
    # Graph
    "RenderGraphBuilder",
    "RenderGraphExecutor",
    "ResourceType",
    "TextureHandle",
    "BufferHandle",
    "ResourceUsage",
]
