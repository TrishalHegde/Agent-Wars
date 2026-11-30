"""WebSocket endpoint for live match state streaming."""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

ws_router = APIRouter()


@ws_router.websocket("/ws/matches/{match_id}")
async def match_websocket(websocket: WebSocket, match_id: str):
    await websocket.accept()
    gm = websocket.app.state.game_manager
    await gm.subscribe(match_id, websocket)
    try:
        while True:
            # Keep connection open; client can optionally send ping
            await websocket.receive_text()
    except WebSocketDisconnect:
        gm.unsubscribe(match_id, websocket)
    except Exception:
        gm.unsubscribe(match_id, websocket)

