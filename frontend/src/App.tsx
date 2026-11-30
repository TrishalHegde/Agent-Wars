import React, { useState } from "react";
import { LandingPage } from "./pages/LandingPage";
import { AgentStudio } from "./studio/AgentStudio";

export const App: React.FC = () => {
  const [view, setView] = useState<"landing" | "studio">("landing");
  const [studioMapId, setStudioMapId] = useState<string | undefined>(undefined);

  const handleOpenStudio = (mapId?: string) => {
    setStudioMapId(mapId);
    setView("studio");
  };

  if (view === "studio") {
    return (
      <AgentStudio
        initialMapId={studioMapId}
        onNavigateHome={() => setView("landing")}
      />
    );
  }

  return <LandingPage onOpenStudio={handleOpenStudio} />;
};

export default App;

