import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import {
  AnalyticsTopbar,
  BriefingStrip,
  CopilotBanner,
  ViewerIntelligence,
  SlideHeatmap,
  ActivityFeed,
} from "@/components/analytics/AnalyticsPieces";

export const Route = createFileRoute("/analytics/$deckId")({
  head: () => ({
    meta: [
      { title: "Analytics · Barise" },
      { name: "description", content: "Founder's war room — see exactly how investors are engaging with your deck in real time." },
    ],
  }),
  component: AnalyticsPage,
});

function AnalyticsPage() {
  const [hoveredViewer, setHoveredViewer] = useState<string | null>(null);
  const [hoveredSlide, setHoveredSlide] = useState<number | null>(null);

  return (
    <div className="min-h-screen bg-canvas">
      <AnalyticsTopbar />
      <BriefingStrip />
      <CopilotBanner onJump={() => {}} />

      <section className="px-10 mt-8 grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] gap-10">
        <ViewerIntelligence
          highlightedViewer={hoveredViewer}
          onHover={setHoveredViewer}
        />
        <SlideHeatmap
          highlightedSlide={hoveredSlide}
          highlightedViewer={hoveredViewer}
          onHover={setHoveredSlide}
        />
      </section>

      <section className="px-10 mt-16 mb-16 max-w-4xl">
        <ActivityFeed />
      </section>
    </div>
  );
}
