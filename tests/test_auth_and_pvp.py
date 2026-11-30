"""Unit tests for User Auth, Astra Allotment, and PvP Matchmaking."""

import sys
from pathlib import Path
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.auth.security import hash_password, verify_password, generate_token
from app.astras.allotment import (
    ASTRA_LORE,
    QUIZ_QUESTIONS,
    allot_random_astra,
    evaluate_quiz,
    get_astra_allotment_details,
)
from app.storage.sqlite_repo import SQLiteRepository


def test_password_security_hashing():
    pwd = "secret_tactical_key_123"
    hashed = hash_password(pwd)
    assert verify_password(pwd, hashed) is True
    assert verify_password("wrong_password", hashed) is False


def test_all_ten_astras_have_complete_lore():
    expected_astras = {
        "agneyastra",
        "varunastra",
        "mohanastra",
        "vayavyastra",
        "nagapasha",
        "brahmadanda",
        "manavastra",
        "bhaumastra",
        "praswapastra",
        "brahmastra",
    }
    assert set(ASTRA_LORE.keys()) == expected_astras
    for k, v in ASTRA_LORE.items():
        assert len(v["name"]) > 0
        assert len(v["sanskrit_name"]) > 0
        assert len(v["element"]) > 0
        assert len(v["affinity_title"]) > 0
        assert v["color"].startswith("#")


def test_quiz_evaluation_and_random_wheel():
    assert len(QUIZ_QUESTIONS) == 5
    # Aggressive / fire answers
    answers_fire = {"q1": "a", "q2": "a", "q3": "d", "q4": "a", "q5": "d"}
    allotted = evaluate_quiz(answers_fire)
    assert allotted in ASTRA_LORE

    # Random spin
    for _ in range(10):
        spun = allot_random_astra()
        assert spun in ASTRA_LORE

    details = get_astra_allotment_details(allotted, method="quiz")
    assert details["astra"] == allotted
    assert details["method"] == "quiz"


def test_user_registration_login_and_pvp_room(tmp_path):
    # Use temporary sqlite database
    test_db = tmp_path / "test_agent_wars.db"
    repo = SQLiteRepository(db_path=test_db)

    # 1. Register Commander
    pwd_hash = hash_password("arjuna_pass")
    user = repo.create_user(
        username="arjuna",
        password_hash=pwd_hash,
        team_name="Gandiva Cyber",
        callsign="ARCHER-1",
    )
    assert user["username"] == "arjuna"
    assert user["team_name"] == "Gandiva Cyber"

    # 2. Session Token
    token = generate_token()
    repo.create_session(user["user_id"], token)
    user_by_token = repo.get_user_by_token(token)
    assert user_by_token is not None
    assert user_by_token["user_id"] == user["user_id"]

    # 3. Allot Astra
    updated = repo.update_user_astra(user["user_id"], "brahmastra", "quiz")
    assert updated["allotted_astra"] == "brahmastra"
    assert updated["allotment_method"] == "quiz"

    # 4. Create Host PvP Room
    room = repo.create_pvp_room(
        room_code="WAR-999",
        host_user_id=user["user_id"],
        host_username=user["username"],
        host_team_name=user["team_name"],
        host_astra="brahmastra",
        map_id="open_arena",
    )
    assert room["room_code"] == "WAR-999"
    assert room["status"] == "waiting"

    # 5. Register Guest Commander and Join
    guest_pwd = hash_password("karna_pass")
    guest = repo.create_user(
        username="karna",
        password_hash=guest_pwd,
        team_name="Anga Tech",
        callsign="SUN-1",
    )
    joined = repo.join_pvp_room(
        room_code="WAR-999",
        guest_user_id=guest["user_id"],
        guest_username=guest["username"],
        guest_team_name=guest["team_name"],
        guest_astra="agneyastra",
    )
    assert joined["status"] == "ready"
    assert joined["guest_username"] == "karna"
    assert joined["host_username"] == "arjuna"
