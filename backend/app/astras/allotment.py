"""Vedic-Cyberpunk Astra lore, personality quiz questions, and allotment evaluator."""

import random
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

ASTRA_LORE = {
    "agneyastra": {
        "id": "agneyastra",
        "name": "Agneyastra",
        "sanskrit_name": "आग्नेयास्त्र",
        "element": "Primordial Fire",
        "color": "#FF4500",
        "affinity_title": "Incinerator of Frontlines",
        "mantra": "ॐ अग्नये नमः",
        "description": "Forged in cosmic plasma vents, Agneyastra invokes blazing celestial flames that envelop a 3x3 quadrant in persistent fire, scorching adversaries over time.",
        "tactical_role": "Area Denial & Damage Over Time",
        "cooldown": 4,
        "energy_cost": 35,
    },
    "varunastra": {
        "id": "varunastra",
        "name": "Varunastra",
        "sanskrit_name": "वरुणास्त्र",
        "element": "Oceanic Tides",
        "color": "#00D2FF",
        "affinity_title": "Tide Lord of Equilibrium",
        "mantra": "ॐ वरुणाय नमः",
        "description": "Summons crushing hydro-kinetic torrents that instantly quench flame storms, dousing battlefield fires and slowing trapped mechanical units.",
        "tactical_role": "Fire Suppression & Speed Control",
        "cooldown": 4,
        "energy_cost": 30,
    },
    "mohanastra": {
        "id": "mohanastra",
        "name": "Mohanastra",
        "sanskrit_name": "मोहनास्त्र",
        "element": "Chrono-Illusion",
        "color": "#D946EF",
        "affinity_title": "Master of Phantom Mirages",
        "mantra": "ॐ मोहनाय नमः",
        "description": "Bends optic sensor arrays and AI decision subroutines, creating two holographic decoys that confuse enemy targeting and draw hostile fire away from allies.",
        "tactical_role": "Target Deception & Threat Dispersion",
        "cooldown": 5,
        "energy_cost": 40,
    },
    "vayavyastra": {
        "id": "vayavyastra",
        "name": "Vayavyastra",
        "sanskrit_name": "वायव्यास्त्र",
        "element": "Gale Kinetics",
        "color": "#10B981",
        "affinity_title": "Storm Vanguard",
        "mantra": "ॐ वायवे नमः",
        "description": "Generates violent localized microbursts that hurl enemy bots backward 3 tiles into obstacles, breaking their defensive coordination.",
        "tactical_role": "Displacement & Formation Disruption",
        "cooldown": 4,
        "energy_cost": 35,
    },
    "nagapasha": {
        "id": "nagapasha",
        "name": "Nagapasha",
        "sanskrit_name": "नागपाश",
        "element": "Plasma Constriction",
        "color": "#8B5CF6",
        "affinity_title": "Serpent Sovereign",
        "mantra": "ॐ सर्पाय नमः",
        "description": "Launches coiled electromagnetic constrictors that paralyze enemy locomotion drives, freezing targets in place for 3 ticks.",
        "tactical_role": "Lockdown & Kinetic Immobilization",
        "cooldown": 5,
        "energy_cost": 45,
    },
    "brahmadanda": {
        "id": "brahmadanda",
        "name": "Brahmadanda",
        "sanskrit_name": "ब्रह्मदण्ड",
        "element": "Aegis Divinity",
        "color": "#EAB308",
        "affinity_title": "Bastion of Celestial Harmony",
        "mantra": "ॐ ब्रह्मणे नमः",
        "description": "Projects an impenetrable resonant photon barrier around the caster, neutralizing up to 60 incoming projectile and explosive damage.",
        "tactical_role": "Supreme Personal Defense & Absorptive Shield",
        "cooldown": 6,
        "energy_cost": 40,
    },
    "manavastra": {
        "id": "manavastra",
        "name": "Manavastra",
        "sanskrit_name": "मानवास्त्र",
        "element": "Quantum Slipstream",
        "color": "#EC4899",
        "affinity_title": "Quantum Wayfarer",
        "mantra": "ॐ मानवाय नमः",
        "description": "Opens a localized quantum warp tunnel, instantly relocating an ally or enemy unit across obstacles to a tactical grid coordinate.",
        "tactical_role": "Long-Range Tactical Repositioning",
        "cooldown": 5,
        "energy_cost": 40,
    },
    "bhaumastra": {
        "id": "bhaumastra",
        "name": "Bhaumastra",
        "sanskrit_name": "भौमास्त्र",
        "element": "Tectonic Bulwark",
        "color": "#B45309",
        "affinity_title": "Terra Shaper",
        "mantra": "ॐ पृथिव्यै नमः",
        "description": "Excavates dense stone and earthen barriers from the arena bedrock, instantly forging impassable and line-of-sight blocking fortifications.",
        "tactical_role": "Cover Construction & Chokepoint Creation",
        "cooldown": 5,
        "energy_cost": 35,
    },
    "praswapastra": {
        "id": "praswapastra",
        "name": "Praswapastra",
        "sanskrit_name": "प्रस्वापास्त्र",
        "element": "Somnolent Resonance",
        "color": "#6366F1",
        "affinity_title": "Weaver of Slumber",
        "mantra": "ॐ प्रस्वापाय नमः",
        "description": "Emits hypnotic neuro-digital frequencies that put hostile processing cores into deep sleep mode for 3 ticks or until awakened by kinetic damage.",
        "tactical_role": "Combat Disablement & Stun",
        "cooldown": 6,
        "energy_cost": 40,
    },
    "brahmastra": {
        "id": "brahmastra",
        "name": "Brahmastra",
        "sanskrit_name": "ब्रह्मास्त्र",
        "element": "Cosmic Annihilation",
        "color": "#EF4444",
        "affinity_title": "Harbinger of Final Judgment",
        "mantra": "ॐ विष्णवे नमः",
        "description": "The ultimate forbidden Vedic warhead. Paints a 3x3 coordinate grid with a glowing orbital warning reticle before vaporizing the quadrant with catastrophic AoE damage.",
        "tactical_role": "High-Risk High-Reward Quadrant Obliteration",
        "cooldown": 8,
        "energy_cost": 70,
    },
}

QUIZ_QUESTIONS = [
    {
        "id": "q1",
        "prompt": "When ambushed in a narrow defile by two advancing assault chassis, what is your initial directive?",
        "options": [
            {"id": "a", "text": "Unleash scorching fire across their retreat route to trap them in flames.", "affinity": "agneyastra"},
            {"id": "b", "text": "Erect immediate stone bastions to seal the canyon and take cover.", "affinity": "bhaumastra"},
            {"id": "c", "text": "Discharge an overwhelming kinetic storm to blast them back into the canyon walls.", "affinity": "vayavyastra"},
            {"id": "d", "text": "Cast holographic decoys to make them waste their heavy rounds on empty air.", "affinity": "mohanastra"},
        ],
    },
    {
        "id": "q2",
        "prompt": "What philosophy defines your squad's approach to battlefield supremacy?",
        "options": [
            {"id": "a", "text": "Total decisive annihilation; when we strike, nothing in that quadrant survives.", "affinity": "brahmastra"},
            {"id": "b", "text": "Absolute defense and resilience; outlasting the storm while our shields absorb all harm.", "affinity": "brahmadanda"},
            {"id": "c", "text": "Patience and disabling control; paralyzing their mobility until we dictate the terms.", "affinity": "nagapasha"},
            {"id": "d", "text": "Fluid adaptability; manipulating terrain, elements, and water to counter any hazard.", "affinity": "varunastra"},
        ],
    },
    {
        "id": "q3",
        "prompt": "An enemy operative is fleeing to their extraction zone with high-value telemetry. How do you intercept?",
        "options": [
            {"id": "a", "text": "Transmit hypnotic sleep frequencies to shut down their motor cortex mid-stride.", "affinity": "praswapastra"},
            {"id": "b", "text": "Warp the fabric of space to instantly relocate behind them across the arena.", "affinity": "manavastra"},
            {"id": "c", "text": "Fire electromagnetic binding coils that anchor them rigidly to the soil.", "affinity": "nagapasha"},
            {"id": "d", "text": "Call down an orbital beam strike directly on their escape pathway.", "affinity": "brahmastra"},
        ],
    },
    {
        "id": "q4",
        "prompt": "Which sacred natural element resonates most with your tactical consciousness?",
        "options": [
            {"id": "a", "text": "The roaring flame (Agni) — relentless, consuming, and purifying.", "affinity": "agneyastra"},
            {"id": "b", "text": "The ocean depths (Varuna) — cleansing, calming, and unstoppable in volume.", "affinity": "varunastra"},
            {"id": "c", "text": "The wind gale (Vayu) — unseen until impact, shifting direction in milliseconds.", "affinity": "vayavyastra"},
            {"id": "d", "text": "The ancient earth (Prithvi) — unyielding, enduring, and grounded in solid stone.", "affinity": "bhaumastra"},
        ],
    },
    {
        "id": "q5",
        "prompt": "In the face of seemingly insurmountable odds, what is your crowning virtue?",
        "options": [
            {"id": "a", "text": "An impenetrable heart and unshakeable fortitude that no attack can breach.", "affinity": "brahmadanda"},
            {"id": "b", "text": "Cunning intellect and illusion, turning the adversary's sight against them.", "affinity": "mohanastra"},
            {"id": "c", "text": "Serenity that lulls chaos into tranquility and disables hostile malice.", "affinity": "praswapastra"},
            {"id": "d", "text": "Audacious boldness; willing to unleash cosmic fury to turn the tide of destiny.", "affinity": "brahmastra"},
        ],
    },
]


def evaluate_quiz(answers: Dict[str, str]) -> str:
    """Evaluate quiz answers and return the allotted Astra ID."""
    scores: Dict[str, int] = {k: 0 for k in ASTRA_LORE}
    
    # Map question option affinities
    affinity_map = {}
    for q in QUIZ_QUESTIONS:
        for opt in q["options"]:
            affinity_map[(q["id"], opt["id"])] = opt["affinity"]

    for qid, opt_id in answers.items():
        aff = affinity_map.get((qid, opt_id))
        if aff and aff in scores:
            scores[aff] += 3

    # Add minor deterministic tie-breaking based on answer contents
    max_score = -1
    best_astras = []
    for astra_id, score in scores.items():
        if score > max_score:
            max_score = score
            best_astras = [astra_id]
        elif score == max_score:
            best_astras.append(astra_id)

    return random.choice(best_astras) if best_astras else "agneyastra"


def allot_random_astra() -> str:
    """Randomly allot one of the 10 legendary Astras."""
    return random.choice(list(ASTRA_LORE.keys()))


def get_astra_allotment_details(astra_id: str, method: str = "quiz") -> Dict[str, Any]:
    """Return formatted allotment payload with lore details."""
    lore = ASTRA_LORE.get(astra_id.lower(), ASTRA_LORE["agneyastra"])
    now = datetime.now(timezone.utc).isoformat()
    return {
        "astra": lore["id"],
        "name": lore["name"],
        "sanskrit_name": lore["sanskrit_name"],
        "element": lore["element"],
        "affinity_title": lore["affinity_title"],
        "description": lore["description"],
        "tactical_role": lore["tactical_role"],
        "color": lore["color"],
        "mantra": lore["mantra"],
        "method": method,
        "allotted_at": now,
    }
