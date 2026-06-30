"""
Transition Orchestrator — Generates JavaScript for slide transitions.

Handles:
  - Morph transitions between mesh configurations
  - Temporal continuity (u_deckProgress, u_slideIndex, u_morphProgress)
  - Easing functions for smooth motion
  - Coordination between shader uniforms and DOM animations

The orchestrator outputs JavaScript that runs in the browser to
synchronize shader transitions with slide navigation.
"""

from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from typing import List, Dict, Any, Optional


class EasingType(Enum):
    """Animation easing functions."""
    LINEAR = "linear"
    EASE_IN = "easeIn"
    EASE_OUT = "easeOut"
    EASE_IN_OUT = "easeInOut"
    EXPO_OUT = "expoOut"
    BACK_OUT = "backOut"
    ELASTIC_OUT = "elasticOut"


@dataclass
class TransitionConfig:
    """Configuration for a slide transition."""
    duration_ms: int = 600
    easing: EasingType = EasingType.EASE_OUT
    stagger_ms: int = 0  # Delay between element animations
    morph_mesh: bool = True  # Whether to morph mesh points
    cross_fade: bool = True  # Whether to cross-fade colors
    

# ═══════════════════════════════════════════════════════════════════
# EASING FUNCTIONS (JavaScript implementations)
# ═══════════════════════════════════════════════════════════════════

EASING_FUNCTIONS_JS = '''
const Easing = {
    linear: t => t,
    easeIn: t => t * t,
    easeOut: t => t * (2 - t),
    easeInOut: t => t < 0.5 ? 2 * t * t : -1 + (4 - 2 * t) * t,
    expoOut: t => t === 1 ? 1 : 1 - Math.pow(2, -10 * t),
    backOut: t => { const c1 = 1.70158; return 1 + (c1 + 1) * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); },
    elasticOut: t => t === 0 ? 0 : t === 1 ? 1 : Math.pow(2, -10 * t) * Math.sin((t - 0.1) * 5 * Math.PI) + 1
};
'''


# ═══════════════════════════════════════════════════════════════════
# SHADER UNIFORM ANIMATION
# ═══════════════════════════════════════════════════════════════════

def generate_uniform_animator_js() -> str:
    """Generate JavaScript class for animating shader uniforms."""
    return '''
class ShaderAnimator {
    constructor(gl, program) {
        this.gl = gl;
        this.program = program;
        this.animations = [];
        this.uniformCache = new Map();
    }
    
    getUniformLocation(name) {
        if (!this.uniformCache.has(name)) {
            this.uniformCache.set(name, this.gl.getUniformLocation(this.program, name));
        }
        return this.uniformCache.get(name);
    }
    
    setUniform(name, value) {
        const loc = this.getUniformLocation(name);
        if (!loc) return;
        
        const gl = this.gl;
        if (Array.isArray(value)) {
            if (value.length === 2) gl.uniform2fv(loc, value);
            else if (value.length === 3) gl.uniform3fv(loc, value);
            else if (value.length === 4) gl.uniform4fv(loc, value);
        } else if (typeof value === 'number') {
            if (Number.isInteger(value)) gl.uniform1i(loc, value);
            else gl.uniform1f(loc, value);
        }
    }
    
    setMeshPoint(index, point, prefix = 'u_meshPoints') {
        this.setUniform(`${prefix}[${index}]`, point);
    }
    
    setMeshColor(index, color, prefix = 'u_meshColors') {
        this.setUniform(`${prefix}[${index}]`, color);
    }
    
    animateUniform(name, from, to, duration, easing = 'easeOut', onUpdate = null) {
        return new Promise(resolve => {
            const start = performance.now();
            const easingFn = Easing[easing] || Easing.easeOut;
            
            const animate = (now) => {
                const elapsed = now - start;
                const t = Math.min(elapsed / duration, 1);
                const easedT = easingFn(t);
                
                let value;
                if (Array.isArray(from)) {
                    value = from.map((v, i) => v + (to[i] - v) * easedT);
                } else {
                    value = from + (to - from) * easedT;
                }
                
                this.setUniform(name, value);
                if (onUpdate) onUpdate(value, t);
                
                if (t < 1) {
                    requestAnimationFrame(animate);
                } else {
                    resolve();
                }
            };
            
            requestAnimationFrame(animate);
        });
    }
}
'''


def generate_transition_controller_js() -> str:
    """Generate JavaScript class for controlling slide transitions."""
    return '''
class TransitionController {
    constructor(animator, meshConfigs) {
        this.animator = animator;
        this.meshConfigs = meshConfigs;
        this.currentSlide = 0;
        this.totalSlides = meshConfigs.length;
        this.isTransitioning = false;
    }
    
    async transitionTo(targetSlide, config = {}) {
        if (this.isTransitioning) return;
        if (targetSlide < 0 || targetSlide >= this.totalSlides) return;
        if (targetSlide === this.currentSlide) return;
        
        this.isTransitioning = true;
        
        const duration = config.duration || 600;
        const easing = config.easing || 'easeOut';
        
        const fromMesh = this.meshConfigs[this.currentSlide];
        const toMesh = this.meshConfigs[targetSlide];
        
        // Store previous mesh for shader morph
        for (let i = 0; i < fromMesh.points.length; i++) {
            this.animator.setMeshPoint(i, fromMesh.points[i], 'u_prevMeshPoints');
            this.animator.setMeshColor(i, fromMesh.colors[i], 'u_prevMeshColors');
        }
        
        // Update current mesh uniforms to target
        for (let i = 0; i < toMesh.points.length; i++) {
            this.animator.setMeshPoint(i, toMesh.points[i], 'u_meshPoints');
            this.animator.setMeshColor(i, toMesh.colors[i], 'u_meshColors');
        }
        
        // Animate morphProgress from 0 to 1
        await this.animator.animateUniform('u_morphProgress', 0, 1, duration, easing);
        
        // Update deck progress
        const deckProgress = targetSlide / Math.max(1, this.totalSlides - 1);
        this.animator.setUniform('u_deckProgress', deckProgress);
        this.animator.setUniform('u_slideIndex', targetSlide);
        
        this.currentSlide = targetSlide;
        this.isTransitioning = false;
    }
    
    next() {
        return this.transitionTo(this.currentSlide + 1);
    }
    
    prev() {
        return this.transitionTo(this.currentSlide - 1);
    }
    
    goTo(index) {
        return this.transitionTo(index);
    }
}
'''


def generate_mesh_config_js(mesh_configs: List[Dict[str, Any]]) -> str:
    """Generate JavaScript array of mesh configurations."""
    import json
    
    configs = []
    for mesh in mesh_configs:
        configs.append({
            "points": mesh.get("points", []),
            "colors": mesh.get("colors", []),
        })
    
    return f"const MESH_CONFIGS = {json.dumps(configs)};"


def generate_full_transition_js(
    mesh_configs: List[Dict[str, Any]],
    transition_config: Optional[TransitionConfig] = None,
) -> str:
    """Generate complete JavaScript for shader transitions.
    
    Args:
        mesh_configs: List of mesh configurations (from mesh_generator)
        transition_config: Optional transition settings
        
    Returns:
        Complete JavaScript code to include in deck HTML
    """
    config = transition_config or TransitionConfig()
    
    parts = [
        "// ═══ CINEMATIC SHADER TRANSITIONS ═══",
        "// Auto-generated by transition_orchestrator.py",
        "",
        EASING_FUNCTIONS_JS,
        "",
        generate_uniform_animator_js(),
        "",
        generate_transition_controller_js(),
        "",
        generate_mesh_config_js([
            {"points": m.points if hasattr(m, 'points') else m.get('points', []),
             "colors": [_hex_to_rgb_js(c) for c in (m.colors if hasattr(m, 'colors') else m.get('colors', []))]}
            for m in mesh_configs
        ]),
        "",
        f"""
// Initialize transition system
let shaderAnimator = null;
let transitionController = null;

function initTransitions(gl, program) {{
    shaderAnimator = new ShaderAnimator(gl, program);
    
    // Convert mesh colors to RGB arrays
    const configs = MESH_CONFIGS.map(m => ({{
        points: m.points,
        colors: m.colors
    }}));
    
    transitionController = new TransitionController(shaderAnimator, configs);
    
    // Set initial state
    const firstMesh = configs[0];
    for (let i = 0; i < firstMesh.points.length; i++) {{
        shaderAnimator.setMeshPoint(i, firstMesh.points[i]);
        shaderAnimator.setMeshColor(i, firstMesh.colors[i]);
        shaderAnimator.setMeshPoint(i, firstMesh.points[i], 'u_prevMeshPoints');
        shaderAnimator.setMeshColor(i, firstMesh.colors[i], 'u_prevMeshColors');
    }}
    
    shaderAnimator.setUniform('u_morphProgress', 1.0);
    shaderAnimator.setUniform('u_deckProgress', 0.0);
    shaderAnimator.setUniform('u_slideIndex', 0);
}}

// Navigation API
function shaderGoTo(index) {{
    if (transitionController) {{
        transitionController.goTo(index, {{
            duration: {config.duration_ms},
            easing: '{config.easing.value}'
        }});
    }}
}}

function shaderNext() {{
    if (transitionController) transitionController.next();
}}

function shaderPrev() {{
    if (transitionController) transitionController.prev();
}}
""",
    ]
    
    return "\n".join(parts)


def _hex_to_rgb_js(hex_color: str) -> List[float]:
    """Convert hex to RGB array for JavaScript."""
    h = hex_color.lstrip('#')
    return [int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4)]


def generate_intent_based_transition_config(
    from_intent: str,
    to_intent: str,
) -> TransitionConfig:
    """Generate transition config based on slide intents.
    
    Different slide transitions deserve different timings:
    - Title → Problem: Dramatic reveal
    - Problem → Solution: Building momentum  
    - Traction → Ask: Climactic emphasis
    """
    
    # Intent-based transition matrix
    transitions = {
        ("title", "problem"): TransitionConfig(duration_ms=800, easing=EasingType.EXPO_OUT),
        ("title", "solution"): TransitionConfig(duration_ms=700, easing=EasingType.EASE_OUT),
        ("problem", "solution"): TransitionConfig(duration_ms=600, easing=EasingType.EASE_IN_OUT),
        ("solution", "market"): TransitionConfig(duration_ms=500, easing=EasingType.EASE_OUT),
        ("market", "product"): TransitionConfig(duration_ms=550, easing=EasingType.EASE_OUT),
        ("product", "traction"): TransitionConfig(duration_ms=600, easing=EasingType.EASE_IN_OUT),
        ("traction", "team"): TransitionConfig(duration_ms=500, easing=EasingType.EASE_OUT),
        ("team", "competition"): TransitionConfig(duration_ms=450, easing=EasingType.EASE_OUT),
        ("competition", "financials"): TransitionConfig(duration_ms=500, easing=EasingType.EASE_OUT),
        ("financials", "ask"): TransitionConfig(duration_ms=700, easing=EasingType.EXPO_OUT),
        ("ask", "closing"): TransitionConfig(duration_ms=600, easing=EasingType.EASE_OUT),
    }
    
    key = (from_intent.lower(), to_intent.lower())
    return transitions.get(key, TransitionConfig())


def generate_deck_transitions(
    slides: List[Dict[str, Any]],
) -> List[TransitionConfig]:
    """Generate transition configs for an entire deck.
    
    Args:
        slides: List of slide dicts with 'intent' key
        
    Returns:
        List of TransitionConfig, one per slide transition
    """
    configs = []
    
    for i in range(len(slides) - 1):
        from_intent = slides[i].get("intent", "default")
        to_intent = slides[i + 1].get("intent", "default")
        config = generate_intent_based_transition_config(from_intent, to_intent)
        configs.append(config)
    
    return configs
