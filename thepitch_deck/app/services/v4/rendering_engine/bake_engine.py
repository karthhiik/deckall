"""
Bake Engine — Playwright-based WebGL shader baking for static exports.

Uses headless Chromium to render shader backgrounds at export quality:
  - Full Tier 3 shader at target resolution (up to 4K)
  - 3 seconds per slide (allows full quality without real-time constraints)
  - Outputs PNG or WebP for embedding in PPTX/PDF

This is the export-time renderer. Real-time presentation uses the
culled shaders directly in the browser.

Architecture:
  1. Launch headless browser with WebGL
  2. Load minimal HTML with shader canvas
  3. Set all uniforms via JavaScript injection
  4. Capture canvas to image
  5. Return bytes for embedding
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import List, Tuple, Optional, Dict, Any
from pathlib import Path
import base64
import asyncio
import json


@dataclass
class BakeConfig:
    """Configuration for a single shader bake."""
    width: int = 1920
    height: int = 1080
    # Palette colors (hex)
    color0: str = "#1a3a5c"
    color1: str = "#0d2847"
    color2: str = "#4da8c9"
    color3: str = "#0a1628"
    # Mesh configuration
    mesh_points: List[Tuple[float, float]] = None
    mesh_colors: List[str] = None
    # Shader parameters
    noise_scale: float = 1.5
    anim_speed: float = 0.25
    contrast: float = 0.7
    grain_opacity: float = 0.02
    vignette_strength: float = 0.15
    intent_temperature: float = 0.0
    film_stock_profile: int = 0  # 0=kodak, 1=fuji, 2=ilford, 3=custom
    # Temporal
    deck_progress: float = 0.0
    slide_index: int = 0
    # Saliency map (base64 PNG or None)
    saliency_map_b64: Optional[str] = None
    
    def __post_init__(self):
        if self.mesh_points is None:
            self.mesh_points = [
                (0.2, 0.3), (0.8, 0.3), (0.5, 0.7),
                (0.3, 0.8), (0.7, 0.2), (0.5, 0.5),
            ]
        if self.mesh_colors is None:
            self.mesh_colors = [
                self.color0, self.color1, self.color3,
                self.color0, self.color2, self.color1,
            ]


# Path to shader files
SHADER_DIR = Path(__file__).parent / "shaders"


def _read_shader(filename: str) -> str:
    """Read shader source from file."""
    shader_path = SHADER_DIR / filename
    if shader_path.exists():
        return shader_path.read_text(encoding="utf-8")
    raise FileNotFoundError(f"Shader not found: {shader_path}")


def _hex_to_rgb_tuple(hex_color: str) -> Tuple[float, float, float]:
    """Convert hex to normalized RGB tuple."""
    h = hex_color.lstrip('#')
    return tuple(int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4))


def generate_bake_html(config: BakeConfig) -> str:
    """Generate HTML page for shader baking.
    
    This HTML is loaded in headless Chromium to render the shader.
    """
    vertex_shader = _read_shader("cinematic_bg.vert")
    fragment_shader = _read_shader("cinematic_bg.frag")
    
    # Convert colors to RGB
    c0 = _hex_to_rgb_tuple(config.color0)
    c1 = _hex_to_rgb_tuple(config.color1)
    c2 = _hex_to_rgb_tuple(config.color2)
    c3 = _hex_to_rgb_tuple(config.color3)
    
    mesh_colors_rgb = [_hex_to_rgb_tuple(c) for c in config.mesh_colors]
    
    # Build uniforms JSON
    uniforms = {
        "u_resolution": [config.width, config.height],
        "u_time": 0.5,  # Fixed time for static render
        "u_deckProgress": config.deck_progress,
        "u_slideIndex": config.slide_index,
        "u_morphProgress": 1.0,  # Fully on current slide
        "u_color0": c0,
        "u_color1": c1,
        "u_color2": c2,
        "u_color3": c3,
        "u_meshPoints": config.mesh_points,
        "u_meshColors": mesh_colors_rgb,
        "u_prevMeshPoints": config.mesh_points,  # Same as current (no transition)
        "u_prevMeshColors": mesh_colors_rgb,
        "u_noiseScale": config.noise_scale,
        "u_animSpeed": config.anim_speed,
        "u_contrast": config.contrast,
        "u_grainOpacity": config.grain_opacity,
        "u_vignetteStrength": config.vignette_strength,
        "u_intentTemperature": config.intent_temperature,
        "u_filmStockProfile": config.film_stock_profile,
        "u_lightShaftIntensity": 0.0,  # Disabled for static
        "u_saliencyStrength": 0.5 if config.saliency_map_b64 else 0.0,
        "u_splitToneShadow": [0.0, 0.0, 0.0],
        "u_splitToneHighlight": [0.0, 0.0, 0.0],
        "u_splitToneBalance": 0.0,
    }

    
    shadow_casters = [[0,0,0,0], [0,0,0,0], [0,0,0,0], [0,0,0,0]]
    
    html = f'''<!DOCTYPE html>
<html>
<head>
<style>
body {{ margin: 0; overflow: hidden; background: #000; }}
canvas {{ display: block; width: {config.width}px; height: {config.height}px; }}
</style>
</head>
<body>
<canvas id="c" width="{config.width}" height="{config.height}"></canvas>
<script>
const VERT = `{vertex_shader}`;
const FRAG = `{fragment_shader}`;
const UNIFORMS = {json.dumps(uniforms)};
const SHADOW_CASTERS = {json.dumps(shadow_casters)};
const SALIENCY_B64 = {json.dumps(config.saliency_map_b64)};

(function() {{
    const canvas = document.getElementById('c');
    const gl = canvas.getContext('webgl', {{antialias: false, preserveDrawingBuffer: true}});
    if (!gl) {{ console.error('No WebGL'); return; }}
    
    // Compile shaders
    function compileShader(type, src) {{
        const sh = gl.createShader(type);
        gl.shaderSource(sh, src);
        gl.compileShader(sh);
        if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {{
            console.error('Shader error:', gl.getShaderInfoLog(sh));
        }}
        return sh;
    }}
    
    const prog = gl.createProgram();
    gl.attachShader(prog, compileShader(gl.VERTEX_SHADER, VERT));
    gl.attachShader(prog, compileShader(gl.FRAGMENT_SHADER, FRAG));
    gl.linkProgram(prog);
    gl.useProgram(prog);
    
    // Full-screen quad
    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 1,-1, -1,1, 1,1]), gl.STATIC_DRAW);
    const aPos = gl.getAttribLocation(prog, 'a_position');
    gl.enableVertexAttribArray(aPos);
    gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);
    
    // Set uniforms
    function setUniform(name, value) {{
        const loc = gl.getUniformLocation(prog, name);
        if (!loc) return;
        
        if (Array.isArray(value)) {{
            if (value.length === 2) gl.uniform2fv(loc, value);
            else if (value.length === 3) gl.uniform3fv(loc, value);
            else if (value.length === 4) gl.uniform4fv(loc, value);
        }} else if (typeof value === 'number') {{
            if (Number.isInteger(value)) gl.uniform1i(loc, value);
            else gl.uniform1f(loc, value);
        }}
    }}
    
    // Set scalar/vector uniforms
    for (const [name, value] of Object.entries(UNIFORMS)) {{
        if (!name.includes('mesh') && !name.includes('Mesh')) {{
            setUniform(name, value);
        }}
    }}
'''

    html += '''
    // Set mesh point arrays
    const meshPoints = UNIFORMS.u_meshPoints;
    const meshColors = UNIFORMS.u_meshColors;
    for (let i = 0; i < 6; i++) {
        const pLoc = gl.getUniformLocation(prog, `u_meshPoints[${i}]`);
        const cLoc = gl.getUniformLocation(prog, `u_meshColors[${i}]`);
        const ppLoc = gl.getUniformLocation(prog, `u_prevMeshPoints[${i}]`);
        const pcLoc = gl.getUniformLocation(prog, `u_prevMeshColors[${i}]`);
        if (pLoc && meshPoints[i]) gl.uniform2fv(pLoc, meshPoints[i]);
        if (cLoc && meshColors[i]) gl.uniform3fv(cLoc, meshColors[i]);
        if (ppLoc && meshPoints[i]) gl.uniform2fv(ppLoc, meshPoints[i]);
        if (pcLoc && meshColors[i]) gl.uniform3fv(pcLoc, meshColors[i]);
    }
    
    // Set shadow casters
    for (let i = 0; i < 4; i++) {
        const loc = gl.getUniformLocation(prog, `u_shadowCasters[${i}]`);
        if (loc) gl.uniform4fv(loc, SHADOW_CASTERS[i]);
    }
    
    // Create saliency texture (1x1 white if not provided)
    const saliencyTex = gl.createTexture();
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, saliencyTex);
    
    if (SALIENCY_B64) {
        const img = new Image();
        img.onload = function() {
            gl.bindTexture(gl.TEXTURE_2D, saliencyTex);
            gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
            render();
        };
        img.src = 'data:image/png;base64,' + SALIENCY_B64;
    } else {
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, 
                      new Uint8Array([255,255,255,255]));
        render();
    }
    
    const saliencyLoc = gl.getUniformLocation(prog, 'u_saliencyMap');
    gl.uniform1i(saliencyLoc, 0);
    
    function render() {
        gl.viewport(0, 0, canvas.width, canvas.height);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        window.shaderRendered = true;
    }
})();
</script>
</body>
</html>'''
    
    return html


async def bake_shader_async(
    config: BakeConfig,
    output_format: str = "png",
    timeout_ms: int = 3000,
) -> bytes:
    """Bake shader to image using Playwright.
    
    Args:
        config: Bake configuration
        output_format: "png" or "webp"
        timeout_ms: Render timeout in milliseconds
        
    Returns:
        Image bytes
    """
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        raise ImportError("Playwright required for shader baking. Install with: pip install playwright")
    
    html = generate_bake_html(config)
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                '--use-gl=angle',  # Force ANGLE for consistent WebGL
                '--enable-webgl',
                '--ignore-gpu-blocklist',
            ]
        )
        
        page = await browser.new_page(
            viewport={'width': config.width, 'height': config.height}
        )
        
        # Load HTML
        await page.set_content(html)
        
        # Wait for shader to render
        await page.wait_for_function(
            'window.shaderRendered === true',
            timeout=timeout_ms
        )
        
        # Small delay to ensure all drawing is complete
        await asyncio.sleep(0.1)
        
        # Capture canvas
        canvas = await page.query_selector('#c')
        screenshot = await canvas.screenshot(type=output_format)
        
        await browser.close()
        
    return screenshot


def bake_shader(config: BakeConfig, output_format: str = "png") -> bytes:
    """Synchronous wrapper for shader baking."""
    return asyncio.run(bake_shader_async(config, output_format))


async def bake_deck_backgrounds_async(
    slides: List[Dict[str, Any]],
    palette: Dict[str, str],
    mesh_configs: List[Any],
    width: int = 1920,
    height: int = 1080,
    output_format: str = "png",
) -> List[bytes]:
    """Bake backgrounds for an entire deck.
    
    Args:
        slides: List of slide dicts with intent info
        palette: Brand palette dict
        mesh_configs: List of MeshConfig objects from mesh_generator
        width: Output width
        height: Output height
        output_format: "png" or "webp"
        
    Returns:
        List of image bytes, one per slide
    """
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        raise ImportError("Playwright required for shader baking")
    
    n_slides = len(slides)
    results = []
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=['--use-gl=angle', '--enable-webgl', '--ignore-gpu-blocklist']
        )
        
        page = await browser.new_page(
            viewport={'width': width, 'height': height}
        )
        
        for i, (slide, mesh) in enumerate(zip(slides, mesh_configs)):
            deck_progress = i / max(1, n_slides - 1)
            
            config = BakeConfig(
                width=width,
                height=height,
                color0=palette.get("primary", "#3b82f6"),
                color1=palette.get("secondary", "#1e40af"),
                color2=palette.get("accent", "#22d3ee"),
                color3=palette.get("base", "#0a0a0f"),
                mesh_points=mesh.points,
                mesh_colors=mesh.colors,
                deck_progress=deck_progress,
                slide_index=i,
            )
            
            html = generate_bake_html(config)
            await page.set_content(html)
            await page.wait_for_function('window.shaderRendered === true', timeout=3000)
            await asyncio.sleep(0.05)
            
            canvas = await page.query_selector('#c')
            screenshot = await canvas.screenshot(type=output_format)
            results.append(screenshot)
        
        await browser.close()
    
    return results


def bake_deck_backgrounds(
    slides: List[Dict[str, Any]],
    palette: Dict[str, str],
    mesh_configs: List[Any],
    **kwargs
) -> List[bytes]:
    """Synchronous wrapper for deck background baking."""
    return asyncio.run(bake_deck_backgrounds_async(
        slides, palette, mesh_configs, **kwargs
    ))
