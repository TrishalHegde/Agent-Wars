import React, { useEffect, useState } from "react";
import { api, getAuthToken, setAuthToken } from "./services/api";
import { LandingPage } from "./pages/LandingPage";
import { AgentStudio } from "./studio/AgentStudio";
import { AuthModal } from "./components/AuthModal";
import { AstraAllotmentModal } from "./components/AstraAllotmentModal";
import { PvPMatchModal } from "./components/PvPMatchModal";
import { AstraAllotmentResult, MapDefinition, MatchState, PvPRoomInfo, UserProfile } from "./types/game";

export const App: React.FC = () => {
  const [view, setView] = useState<"landing" | "studio">("landing");
  const [studioMapId, setStudioMapId] = useState<string | undefined>(undefined);

  // User Authentication State
  const [user, setUser] = useState<UserProfile | null>(null);
  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");

  // Astra Allotment State
  const [isAstraModalOpen, setIsAstraModalOpen] = useState(false);

  // PvP State
  const [isPvPModalOpen, setIsPvPModalOpen] = useState(false);
  const [maps, setMaps] = useState<MapDefinition[]>([]);
  const [pvpMatchState, setPvpMatchState] = useState<MatchState | null>(null);
  const [pvpRoom, setPvpRoom] = useState<PvPRoomInfo | null>(null);

  // Check existing session on mount
  useEffect(() => {
    const token = getAuthToken();
    if (token) {
      api.getMe()
        .then((profile) => setUser(profile))
        .catch(() => {
          setAuthToken(null);
          setUser(null);
        });
    }
    api.listMaps().then(setMaps).catch(() => {});
  }, []);

  const handleOpenStudio = (mapId?: string) => {
    setStudioMapId(mapId);
    setPvpMatchState(null);
    setPvpRoom(null);
    setView("studio");
  };

  const handleOpenAuth = (mode: "login" | "register" = "login") => {
    setAuthMode(mode);
    setIsAuthModalOpen(true);
  };

  const handleLogout = () => {
    api.logout().finally(() => {
      setUser(null);
    });
  };

  const handleAstraAllotted = (res: AstraAllotmentResult) => {
    if (user) {
      setUser({
        ...user,
        allotted_astra: res.astra,
        title: res.affinity_title,
      });
    }
  };

  const handleStartPvPMatch = (state: MatchState, room: PvPRoomInfo) => {
    setPvpMatchState(state);
    setPvpRoom(room);
    setStudioMapId(room.map_id);
    setView("studio");
  };

  return (
    <>
      {view === "studio" ? (
        <AgentStudio
          initialMapId={studioMapId}
          onNavigateHome={() => setView("landing")}
          user={user}
          initialMatchState={pvpMatchState}
          initialRoom={pvpRoom}
          onOpenAuth={() => handleOpenAuth("login")}
          onOpenAstraAllotment={() => setIsAstraModalOpen(true)}
          onOpenPvP={() => setIsPvPModalOpen(true)}
        />
      ) : (
        <LandingPage
          onOpenStudio={handleOpenStudio}
          user={user}
          onOpenAuth={handleOpenAuth}
          onLogout={handleLogout}
          onOpenAstraAllotment={() => setIsAstraModalOpen(true)}
          onOpenPvP={() => setIsPvPModalOpen(true)}
        />
      )}

      {/* Auth Modal */}
      <AuthModal
        isOpen={isAuthModalOpen}
        initialMode={authMode}
        onClose={() => setIsAuthModalOpen(false)}
        onAuthenticated={(u) => setUser(u)}
      />

      {/* Astra Allotment Modal (Quiz & Wheel) */}
      <AstraAllotmentModal
        isOpen={isAstraModalOpen}
        onClose={() => setIsAstraModalOpen(false)}
        onAllotted={handleAstraAllotted}
      />

      {/* PvP Matchmaking & Lobby Modal */}
      <PvPMatchModal
        isOpen={isPvPModalOpen}
        onClose={() => setIsPvPModalOpen(false)}
        user={user}
        maps={maps}
        onStartPvPMatch={handleStartPvPMatch}
        onOpenAuth={() => handleOpenAuth("login")}
      />
    </>
  );
};

export default App;
