import React, { useEffect, useState } from "react";
import { api, getAuthToken, setAuthToken } from "./services/api";
import { LandingPage } from "./pages/LandingPage";
import { AgentStudio } from "./studio/AgentStudio";
import { AuthModal } from "./components/AuthModal";
import { AstraAllotmentModal } from "./components/AstraAllotmentModal";
import { PvPMatchModal } from "./components/PvPMatchModal";
import { AdminCommandCenterModal } from "./components/AdminCommandCenterModal";
import { TournamentAndSpectatorModal } from "./components/TournamentAndSpectatorModal";
import { ParticipantHubModal } from "./components/ParticipantHubModal";
import { SpectatorArenaModal } from "./components/SpectatorArenaModal";
import {
  AstraAllotmentResult,
  MapDefinition,
  MatchState,
  PvPRoomInfo,
  UserProfile,
} from "./types/game";

export const App: React.FC = () => {
  const [view, setView] = useState<"landing" | "studio">("landing");
  const [studioMapId, setStudioMapId] = useState<string | undefined>(undefined);

  // User Authentication State
  const [user, setUser] = useState<UserProfile | null>(null);
  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");

  // Feature Modals
  const [isAstraModalOpen, setIsAstraModalOpen] = useState(false);
  const [isPvPModalOpen, setIsPvPModalOpen] = useState(false);
  const [isAdminModalOpen, setIsAdminModalOpen] = useState(false);
  const [isTournamentModalOpen, setIsTournamentModalOpen] = useState(false);
  const [tournamentTab, setTournamentTab] = useState<"brackets" | "leaderboard" | "live">("brackets");
  const [isParticipantHubOpen, setIsParticipantHubOpen] = useState(false);
  const [participantTab, setParticipantTab] = useState<"dashboard" | "docs">("dashboard");
  const [spectateMatchId, setSpectateMatchId] = useState<string | null>(null);

  // Maps & PvP Match handoff
  const [maps, setMaps] = useState<MapDefinition[]>([]);
  const [pvpMatchState, setPvpMatchState] = useState<MatchState | null>(null);
  const [pvpRoom, setPvpRoom] = useState<PvPRoomInfo | null>(null);

  useEffect(() => {
    const token = getAuthToken();
    if (token) {
      api
        .getMe()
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
      setIsAdminModalOpen(false);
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

  const handleSpectateMatch = (matchId: string) => {
    setSpectateMatchId(matchId);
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
          onOpenAdmin={() => setIsAdminModalOpen(true)}
          onOpenTournaments={() => {
            setTournamentTab("brackets");
            setIsTournamentModalOpen(true);
          }}
          onOpenParticipantHub={() => {
            setParticipantTab("dashboard");
            setIsParticipantHubOpen(true);
          }}
        />
      ) : (
        <LandingPage
          onOpenStudio={handleOpenStudio}
          user={user}
          onOpenAuth={handleOpenAuth}
          onLogout={handleLogout}
          onOpenAstraAllotment={() => setIsAstraModalOpen(true)}
          onOpenPvP={() => setIsPvPModalOpen(true)}
          onOpenAdmin={() => setIsAdminModalOpen(true)}
          onOpenTournaments={(tab = "brackets") => {
            setTournamentTab(tab);
            setIsTournamentModalOpen(true);
          }}
          onOpenParticipantHub={(tab = "dashboard") => {
            setParticipantTab(tab);
            setIsParticipantHubOpen(true);
          }}
        />
      )}

      {/* Auth Modal */}
      <AuthModal
        isOpen={isAuthModalOpen}
        initialMode={authMode}
        onClose={() => setIsAuthModalOpen(false)}
        onAuthenticated={(u) => setUser(u)}
      />

      {/* Astra Allotment Modal */}
      <AstraAllotmentModal
        isOpen={isAstraModalOpen}
        onClose={() => setIsAstraModalOpen(false)}
        onAllotted={handleAstraAllotted}
      />

      {/* PvP Matchmaking Modal */}
      <PvPMatchModal
        isOpen={isPvPModalOpen}
        onClose={() => setIsPvPModalOpen(false)}
        user={user}
        maps={maps}
        onStartPvPMatch={handleStartPvPMatch}
        onOpenAuth={() => handleOpenAuth("login")}
      />

      {/* Organizer / Admin Command Center */}
      <AdminCommandCenterModal
        isOpen={isAdminModalOpen && user?.role === "admin"}
        onClose={() => setIsAdminModalOpen(false)}
        maps={maps}
        onSpectateMatch={handleSpectateMatch}
      />

      {/* Tournament Brackets, Leaderboard & Spectator Directory */}
      <TournamentAndSpectatorModal
        isOpen={isTournamentModalOpen}
        onClose={() => setIsTournamentModalOpen(false)}
        onSpectateMatch={handleSpectateMatch}
        initialTab={tournamentTab}
      />

      {/* Participant Hub, Notifications, SDK Docs & Event Policies */}
      <ParticipantHubModal
        isOpen={isParticipantHubOpen}
        onClose={() => setIsParticipantHubOpen(false)}
        user={user}
        onSpectateMatch={handleSpectateMatch}
        onOpenAuth={() => handleOpenAuth("login")}
        initialTab={participantTab}
      />

      {/* Full Live Match Spectator Viewer */}
      <SpectatorArenaModal
        matchId={spectateMatchId}
        maps={maps}
        onClose={() => setSpectateMatchId(null)}
      />
    </>
  );
};

export default App;
