/**
 * SHADER VALIDATION SCRIPT (Node.js + headless-gl)
 * Validates GLSL shaders compile correctly in WebGL 1.0
 * 
 * Run: npm install gl && node validate_shaders.js
 * Or use the browser tests for full validation
 */

const fs = require('fs');
const path = require('path');

// Try to load headless-gl (optional)
let gl;
try {
    const createContext = require('gl');
    gl = createContext(1920, 1080, { preserveDrawingBuffer: true });
    console.log('Using headless-gl for validation');
} catch (e) {
    console.log('headless-gl not available, performing static analysis only');
    gl = null;
}

const SHADER_DIR = path.join(__dirname, '..', 'shaders');

const SHADERS = {
    vertex: 'cinematic_bg.vert',
    full: 'cinematic_bg.frag',
    present: 'cinematic_bg_present.frag', 
    atlas: 'noise_atlas.frag'
};

// WebGL 1.0 / GLSL ES 2.0 validation rules
const VALIDATION_RULES = [
    {
        name: 'No #pragma directives',
        pattern: /#pragma/g,
        severity: 'error',
        message: '#pragma is not standard GLSL ES 2.0'
    },
    {
        name: 'No texture() function',
        pattern: /\btexture\s*\(/g,
        severity: 'error',
        message: 'Use texture2D() instead of texture() for WebGL 1.0'
    },
    {
        name: 'No in/out qualifiers',
        pattern: /^\s*(in|out)\s+(highp|mediump|lowp)?\s*(vec|mat|float|int)/gm,
        severity: 'error',
        message: 'Use attribute/varying instead of in/out for WebGL 1.0'
    },
    {
        name: 'Has precision declaration',
        pattern: /precision\s+(highp|mediump|lowp)\s+float/,
        severity: 'warn',
        message: 'Fragment shaders should declare float precision',
        invert: true,
        applyTo: 'fragment'
    },
    {
        name: 'No switch statements',
        pattern: /\bswitch\s*\(/g,
        severity: 'warn',
        message: 'switch statements may not be supported on all WebGL 1.0 implementations'
    },
    {
        name: 'Potential unsafe pow()',
        pattern: /pow\s*\(\s*[a-z_]+[^,]*,/gi,
        severity: 'warn',
        message: 'pow() with potentially negative base is undefined - use sign()*pow(abs())'
    }
];

function readShader(filename) {
    const filepath = path.join(SHADER_DIR, filename);
    if (!fs.existsSync(filepath)) {
        return null;
    }
    return fs.readFileSync(filepath, 'utf8');
}

function validateShaderSource(source, filename, type) {
    const issues = [];
    
    for (const rule of VALIDATION_RULES) {
        // Skip rules that don't apply to this shader type
        if (rule.applyTo === 'fragment' && type === 'vertex') continue;
        if (rule.applyTo === 'vertex' && type === 'fragment') continue;
        
        const matches = source.match(rule.pattern);
        
        if (rule.invert) {
            // Rule expects pattern to be present
            if (!matches) {
                issues.push({
                    severity: rule.severity,
                    rule: rule.name,
                    message: rule.message
                });
            }
        } else {
            // Rule expects pattern to NOT be present
            if (matches) {
                issues.push({
                    severity: rule.severity,
                    rule: rule.name,
                    message: `${rule.message} (found ${matches.length} occurrences)`,
                    matches: matches.slice(0, 3)
                });
            }
        }
    }
    
    return issues;
}

function compileShaderGL(type, source, name) {
    if (!gl) return { success: null, log: 'headless-gl not available' };
    
    const shaderType = type === 'vertex' ? gl.VERTEX_SHADER : gl.FRAGMENT_SHADER;
    const shader = gl.createShader(shaderType);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    
    const success = gl.getShaderParameter(shader, gl.COMPILE_STATUS);
    const log = gl.getShaderInfoLog(shader) || '';
    
    gl.deleteShader(shader);
    
    return { success, log: log.trim() };
}

function linkProgram(vertexSource, fragmentSource) {
    if (!gl) return { success: null, log: 'headless-gl not available' };
    
    const vs = gl.createShader(gl.VERTEX_SHADER);
    gl.shaderSource(vs, vertexSource);
    gl.compileShader(vs);
    if (!gl.getShaderParameter(vs, gl.COMPILE_STATUS)) {
        return { success: false, log: 'Vertex shader compile failed' };
    }
    
    const fs = gl.createShader(gl.FRAGMENT_SHADER);
    gl.shaderSource(fs, fragmentSource);
    gl.compileShader(fs);
    if (!gl.getShaderParameter(fs, gl.COMPILE_STATUS)) {
        return { success: false, log: 'Fragment shader compile failed' };
    }
    
    const program = gl.createProgram();
    gl.attachShader(program, vs);
    gl.attachShader(program, fs);
    gl.linkProgram(program);
    
    const success = gl.getProgramParameter(program, gl.LINK_STATUS);
    const log = gl.getProgramInfoLog(program) || '';
    
    gl.deleteShader(vs);
    gl.deleteShader(fs);
    gl.deleteProgram(program);
    
    return { success, log: log.trim() };
}

function main() {
    console.log('='.repeat(60));
    console.log('CINEMATIC SHADER VALIDATION REPORT');
    console.log('='.repeat(60));
    console.log();
    
    let allPassed = true;
    const results = {};
    
    // Load vertex shader first (shared by all)
    const vertexSource = readShader(SHADERS.vertex);
    if (!vertexSource) {
        console.log(`ERROR: Could not load vertex shader: ${SHADERS.vertex}`);
        process.exit(1);
    }
    
    console.log(`Vertex Shader: ${SHADERS.vertex}`);
    console.log(`  Size: ${vertexSource.length} bytes`);
    
    const vertexIssues = validateShaderSource(vertexSource, SHADERS.vertex, 'vertex');
    if (vertexIssues.length > 0) {
        vertexIssues.forEach(i => console.log(`  [${i.severity.toUpperCase()}] ${i.message}`));
    } else {
        console.log('  Static analysis: OK');
    }
    
    if (gl) {
        const compile = compileShaderGL('vertex', vertexSource, SHADERS.vertex);
        console.log(`  Compile: ${compile.success ? 'OK' : 'FAILED'}`);
        if (compile.log) console.log(`    ${compile.log}`);
    }
    console.log();
    
    // Validate each fragment shader
    for (const [name, filename] of Object.entries(SHADERS)) {
        if (name === 'vertex') continue;
        
        console.log(`Fragment Shader: ${filename} (${name})`);
        
        const source = readShader(filename);
        if (!source) {
            console.log(`  ERROR: File not found`);
            allPassed = false;
            continue;
        }
        
        console.log(`  Size: ${source.length} bytes`);
        
        // Static analysis
        const issues = validateShaderSource(source, filename, 'fragment');
        const errors = issues.filter(i => i.severity === 'error');
        const warns = issues.filter(i => i.severity === 'warn');
        
        if (errors.length > 0) {
            allPassed = false;
            errors.forEach(i => console.log(`  [ERROR] ${i.message}`));
        }
        if (warns.length > 0) {
            warns.forEach(i => console.log(`  [WARN] ${i.message}`));
        }
        if (issues.length === 0) {
            console.log('  Static analysis: OK');
        }
        
        // WebGL compilation (if headless-gl available)
        if (gl) {
            const compile = compileShaderGL('fragment', source, filename);
            console.log(`  Compile: ${compile.success ? 'OK' : 'FAILED'}`);
            if (compile.log) console.log(`    ${compile.log}`);
            
            if (compile.success) {
                const link = linkProgram(vertexSource, source);
                console.log(`  Link: ${link.success ? 'OK' : 'FAILED'}`);
                if (link.log) console.log(`    ${link.log}`);
            }
            
            if (!compile.success) allPassed = false;
        }
        
        console.log();
    }
    
    // Summary
    console.log('='.repeat(60));
    console.log(`RESULT: ${allPassed ? 'ALL SHADERS VALID' : 'ISSUES FOUND'}`);
    console.log('='.repeat(60));
    
    if (!gl) {
        console.log('\nNote: For full WebGL validation, run in browser or install headless-gl:');
        console.log('  npm install gl');
    }
    
    console.log('\nBrowser Test URLs (start server with serve_and_test.py):');
    console.log('  http://localhost:8765/tests/browser_test.html');
    console.log('  file:///path/to/standalone_shader_test.html (no server needed)');
    
    process.exit(allPassed ? 0 : 1);
}

main();
