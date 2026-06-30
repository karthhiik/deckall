/**
 * Cognitive Load Indicator Component
 * Phase 1.1 Integration - Displays backend cognitive load metrics
 * 
 * Backend signal: layout_params.cognitive_load
 * Shows: complexity, density, visual_weight (0-1 scale)
 */

interface CognitiveLoadIndicatorProps {
  complexity: number;
  density: number;
  visualWeight: number;
}

export function CognitiveLoadIndicator({ complexity, density, visualWeight }: CognitiveLoadIndicatorProps) {
  const getLoadColor = (value: number) => {
    if (value >= 0.7) return '#ef4444'; // Red - high load
    if (value >= 0.5) return '#f59e0b'; // Amber - medium load
    return '#10b981'; // Green - low load
  };
  
  const avgLoad = (complexity + density + visualWeight) / 3;
  
  return (
    <div className="absolute top-4 left-4 z-50 bg-black/90 backdrop-blur-sm px-4 py-3 rounded-lg text-white font-mono text-[10px] border border-white/10 min-w-[140px]">
      <div className="font-bold mb-2 text-[11px] opacity-60">COGNITIVE LOAD</div>
      
      <div className="space-y-1.5">
        <div className="flex justify-between items-center">
          <span className="opacity-70">Complexity:</span>
          <span 
            className="font-bold"
            style={{ color: getLoadColor(complexity) }}
          >
            {(complexity * 100).toFixed(0)}%
          </span>
        </div>
        
        <div className="flex justify-between items-center">
          <span className="opacity-70">Density:</span>
          <span 
            className="font-bold"
            style={{ color: getLoadColor(density) }}
          >
            {(density * 100).toFixed(0)}%
          </span>
        </div>
        
        <div className="flex justify-between items-center">
          <span className="opacity-70">Visual:</span>
          <span 
            className="font-bold"
            style={{ color: getLoadColor(visualWeight) }}
          >
            {(visualWeight * 100).toFixed(0)}%
          </span>
        </div>
      </div>
      
      {/* Average Load Bar */}
      <div className="mt-3 pt-2 border-t border-white/10">
        <div className="flex justify-between items-center mb-1">
          <span className="opacity-70">Total:</span>
          <span 
            className="font-bold"
            style={{ color: getLoadColor(avgLoad) }}
          >
            {(avgLoad * 100).toFixed(0)}%
          </span>
        </div>
        <div className="h-1.5 bg-white/10 rounded-full overflow-hidden">
          <div 
            className="h-full transition-all duration-500"
            style={{ 
              width: `${avgLoad * 100}%`,
              backgroundColor: getLoadColor(avgLoad) 
            }}
          />
        </div>
      </div>
    </div>
  );
}
