"""
Example: Bloom Post-Processing Implementation

This example demonstrates the complete three-layer architecture:
- Volume: BloomVolume defines bloom parameters
- Feature: BloomFeature injects bloom passes
- Graph: Passes use render graph for resource management

This can be adapted to any engine by implementing the engine adapters.
"""

from dataclasses import dataclass
from typing import Any, Optional

from render_pipeline import (
    # Core
    Pipeline,
    RenderContext,
    RenderCamera,
    BasePass,
    Priority,
    # Volume
    VolumeComponent,
    BlendMode,
    # Feature
    RenderFeature,
    ScriptableRenderPass,
    PassEvent,
    FeatureRegistry,
    # Graph
    RenderGraphBuilder,
    TextureHandle,
    ResourceUsage,
)

# Import additional types not in main __init__.py
from render_pipeline.core.base import CommandBuffer
from render_pipeline.volume.base import VolumeParameter, VolumeBounds


# ============================================================================
# VOLUME LAYER: Define bloom parameters
# ============================================================================

class BloomVolume(VolumeComponent):
    """
    Volume component for bloom post-processing settings.
    
    These parameters can be blended spatially based on camera position.
    """
    
    def __init__(
        self,
        intensity: float = 1.0,
        threshold: float = 0.8,
        scatter: float = 0.7,
        clamp: float = 65472.0,
        tint: tuple = (1.0, 1.0, 1.0),
        high_quality_filtering: bool = True,
        # Volume bounds and blending
        bounds: Optional[VolumeBounds] = None,
        priority: int = 0,
        weight: float = 1.0,
        blend_distance: float = 1.0,
    ):
        super().__init__(bounds, priority, weight, blend_distance)
        
        # Bloom parameters
        self.intensity = VolumeParameter(value=intensity)
        self.threshold = VolumeParameter(value=threshold)
        self.scatter = VolumeParameter(value=scatter)
        self.clamp = VolumeParameter(value=clamp)
        self.tint = VolumeParameter(value=tint)
        self.high_quality_filtering = VolumeParameter(value=high_quality_filtering)
    
    @classmethod
    def component_id(cls) -> str:
        return "BloomVolume"
    
    @property
    def is_active(self) -> bool:
        """Bloom is active if intensity > 0."""
        return self.intensity.value > 0.0
    
    def blend_with(self, other: "VolumeComponent", weight: float) -> "BloomVolume":
        """Blend this bloom settings with another."""
        if not isinstance(other, BloomVolume):
            return self
        
        blended = BloomVolume()
        blended.intensity = VolumeParameter(
            value=self.intensity.blend(other.intensity, weight),
            blend_mode=BlendMode.MIX,
        )
        blended.threshold = VolumeParameter(
            value=self.threshold.blend(other.threshold, weight),
            blend_mode=BlendMode.MIX,
        )
        blended.scatter = VolumeParameter(
            value=self.scatter.blend(other.scatter, weight),
            blend_mode=BlendMode.MIX,
        )
        blended.clamp = VolumeParameter(
            value=self.clamp.blend(other.clamp, weight),
            blend_mode=BlendMode.MIX,
        )
        blended.tint = VolumeParameter(
            value=self.tint.blend(other.tint, weight),
            blend_mode=BlendMode.MIX,
        )
        return blended


# ============================================================================
# FEATURE LAYER: Inject bloom render passes
# ============================================================================

class BloomPrefilterPass(ScriptableRenderPass):
    """Extract bright pixels above threshold."""
    
    def __init__(self):
        super().__init__("BloomPrefilter", PassEvent.POST_PROCESSING, Priority.NORMAL)
        self._source_texture: Optional[TextureHandle] = None
        self._bloom_texture: Optional[TextureHandle] = None
        self._material: Any = None
        self._params: Optional[BloomVolume] = None
    
    def set_parameters(self, params: BloomVolume) -> None:
        self._params = params
    
    def set_textures(self, source: TextureHandle, bloom: TextureHandle) -> None:
        self._source_texture = source
        self._bloom_texture = bloom
    
    def execute(self, context: RenderContext) -> None:
        if not self._params or not self._material:
            return
        
        cmd = context.command_buffer
        
        # Set render target to bloom texture (quarter res)
        bloom_res = context.get_resource(self._bloom_texture.name)
        cmd.set_render_target(bloom_res)
        cmd.clear_render_target(clear_color=True, color=(0, 0, 0, 1))
        
        # Set shader parameters
        cmd.set_shader_float("_Threshold", self._params.threshold.value)
        cmd.set_shader_float("_Clamp", self._params.clamp.value)
        
        # Get source texture
        source_res = context.get_resource(self._source_texture.name)
        cmd.set_shader_texture("_MainTex", source_res)
        
        # Draw fullscreen quad
        cmd.blit(source_res, bloom_res, self._material)


class BloomDownsamplePass(ScriptableRenderPass):
    """Downsample bloom texture (iterative)."""
    
    def __init__(self, mip_level: int = 0):
        super().__init__(f"BloomDownsample_{mip_level}", PassEvent.POST_PROCESSING, Priority.NORMAL)
        self._mip_level = mip_level
        self._source: Optional[TextureHandle] = None
        self._dest: Optional[TextureHandle] = None
    
    def set_textures(self, source: TextureHandle, dest: TextureHandle) -> None:
        self._source = source
        self._dest = dest
    
    def execute(self, context: RenderContext) -> None:
        cmd = context.command_buffer
        
        src_res = context.get_resource(self._source.name)
        dst_res = context.get_resource(self._dest.name)
        
        cmd.blit(src_res, dst_res)


class BloomUpsamplePass(ScriptableRenderPass):
    """Upsample and combine bloom mip levels."""
    
    def __init__(self, mip_level: int = 0):
        super().__init__(f"BloomUpsample_{mip_level}", PassEvent.POST_PROCESSING, Priority.ABOVE_NORMAL)
        self._mip_level = mip_level
        self._source: Optional[TextureHandle] = None
        self._dest: Optional[TextureHandle] = None
        self._scatter: float = 0.7
    
    def set_parameters(self, scatter: float) -> None:
        self._scatter = scatter
    
    def set_textures(self, source: TextureHandle, dest: TextureHandle) -> None:
        self._source = source
        self._dest = dest
    
    def execute(self, context: RenderContext) -> None:
        cmd = context.command_buffer
        
        src_res = context.get_resource(self._source.name)
        dst_res = context.get_resource(self._dest.name)
        
        cmd.set_shader_float("_Scatter", self._scatter)
        cmd.blit(src_res, dst_res)


class BloomCombinePass(ScriptableRenderPass):
    """Combine final bloom with scene color."""
    
    def __init__(self):
        super().__init__("BloomCombine", PassEvent.AFTER_POST_PROCESSING, Priority.NORMAL)
        self._scene_texture: Optional[TextureHandle] = None
        self._bloom_texture: Optional[TextureHandle] = None
        self._output_texture: Optional[TextureHandle] = None
        self._params: Optional[BloomVolume] = None
    
    def set_parameters(self, params: BloomVolume) -> None:
        self._params = params
    
    def set_textures(
        self, 
        scene: TextureHandle, 
        bloom: TextureHandle,
        output: TextureHandle
    ) -> None:
        self._scene_texture = scene
        self._bloom_texture = bloom
        self._output_texture = output
    
    def execute(self, context: RenderContext) -> None:
        if not self._params:
            return
        
        cmd = context.command_buffer
        
        scene_res = context.get_resource(self._scene_texture.name)
        bloom_res = context.get_resource(self._bloom_texture.name)
        output_res = context.get_resource(self._output_texture.name)
        
        cmd.set_shader_float("_Intensity", self._params.intensity.value)
        cmd.set_shader_texture("_BloomTex", bloom_res)
        
        # Additive blend bloom onto scene
        cmd.blit(scene_res, output_res)


class BloomFeature(RenderFeature):
    """
    Render feature that implements bloom post-processing.
    
    This feature:
    1. Reads BloomVolume parameters
    2. Creates bloom passes (prefilter, downsample, upsample, combine)
    3. Injects passes into render graph with proper resource dependencies
    """
    
    def __init__(self, mip_count: int = 4):
        super().__init__("BloomFeature")
        self._mip_count = mip_count
        
        # Create passes
        self._prefilter = BloomPrefilterPass()
        self._downsamples = [BloomDownsamplePass(i) for i in range(mip_count)]
        self._upsamples = [BloomUpsamplePass(i) for i in range(mip_count - 1)]
        self._combine = BloomCombinePass()
        
        for p in [self._prefilter, *self._downsamples, *self._upsamples, self._combine]:
            self.add_pass(p)
    
    def setup(self, pipeline: "Pipeline") -> None:
        """Setup the feature - create materials, etc."""
        # In a real engine, this would create GPU materials
        pass
    
    def inject_passes(self, builder: RenderGraphBuilder, context: RenderContext) -> None:
        """Inject bloom passes into the render graph."""
        # Get bloom parameters from volume system
        bloom_vol = context.get_volume_component(BloomVolume)
        
        if bloom_vol is None or not bloom_vol.is_active:
            return  # Skip bloom entirely
        
        # Get scene color texture (imported from previous pass)
        scene_color = context.get_resource("SceneColor")
        if not scene_color:
            return
        
        width, height = context.width, context.height
        
        # Create bloom mip textures
        bloom_mips = []
        mip_w, mip_h = width // 4, height // 4
        for i in range(self._mip_count):
            mip = builder.create_texture(
                f"BloomMip_{i}",
                mip_w, mip_h,
                format="RGBA16F"
            )
            bloom_mips.append(mip)
            mip_w = max(1, mip_w // 2)
            mip_h = max(1, mip_h // 2)
        
        # Create output texture
        output = builder.create_texture(
            "BloomOutput",
            width, height,
            format="RGBA16F"
        )
        
        # Inject prefilter pass
        prefilter_builder = builder.add_pass("BloomPrefilter", self._prefilter)
        prefilter_builder.read(scene_color, ResourceUsage.SHADER_READ)
        prefilter_builder.write(bloom_mips[0], ResourceUsage.COLOR_TARGET)
        
        self._prefilter.set_parameters(bloom_vol)
        self._prefilter.set_textures(scene_color, bloom_mips[0])
        
        # Inject downsample passes
        for i, (pass_obj, src, dst) in enumerate(
            zip(self._downsamples, bloom_mips[:-1], bloom_mips[1:])
        ):
            ds_builder = builder.add_pass(f"BloomDownsample_{i}", pass_obj)
            ds_builder.read(src)
            ds_builder.write(dst)
            pass_obj.set_textures(src, dst)
        
        # Inject upsample passes (reverse order)
        for i in range(len(bloom_mips) - 2, -1, -1):
            src = bloom_mips[i + 1]
            dst = bloom_mips[i]
            pass_obj = self._upsamples[i]
            
            us_builder = builder.add_pass(f"BloomUpsample_{i}", pass_obj)
            us_builder.read(src)
            us_builder.read_write(dst)  # Read-write: combine with existing
            pass_obj.set_parameters(bloom_vol.scatter.value)
            pass_obj.set_textures(src, dst)
        
        # Inject combine pass
        combine_builder = builder.add_pass("BloomCombine", self._combine)
        combine_builder.read(scene_color)
        combine_builder.read(bloom_mips[0])
        combine_builder.write(output)
        
        self._combine.set_parameters(bloom_vol)
        self._combine.set_textures(scene_color, bloom_mips[0], output)
        
        # Store output for next passes
        context.set_resource("SceneColor", output)


# ============================================================================
# USAGE EXAMPLE
# ============================================================================

def example_usage():
    """Demonstrate how to use the bloom implementation."""
    
    # 1. Create pipeline
    pipeline = Pipeline()
    
    # 2. Add volume (e.g., for a specific area in the game world)
    bloom_volume = BloomVolume(
        intensity=1.5,
        threshold=0.6,
        scatter=0.8,
        bounds=VolumeBounds(center=(0, 0, 0), size=(100, 50, 100)),
        weight=1.0,
    )
    pipeline.add_volume(bloom_volume)
    
    # 3. Add feature
    bloom_feature = BloomFeature(mip_count=4)
    pipeline.add_feature(bloom_feature)
    
    # 4. Setup (called once)
    pipeline.setup()
    
    # 5. Per-frame render (in game loop)
    # camera = RenderCamera(position=(10, 5, 10), ...)
    # command_buffer = MyCommandBuffer()  # Engine-specific
    # context = pipeline.render(camera, command_buffer)
    
    print("Bloom feature configured successfully!")
    print(f"Pipeline has {len(pipeline._features)} features")
    print(f"Volume manager has {len(pipeline.volume_manager._volumes)} volumes")


if __name__ == "__main__":
    example_usage()
