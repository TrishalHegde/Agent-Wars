# Agent Wars — Playable MVP

A browser-based 2v2 tactical AI combat arena and agent development platform built with **React + Vite + TypeScript + Tailwind CSS + Monaco Editor + Phaser 3** on the frontend, **FastAPI + WebSockets + SQLite** on the backend, and an isolated **Agent Runtime** service for executing participant Python `TeamAgent` code.

## Quick Start (Windows PowerShell)

### 1. Run everything at once
```powershell
.\start.ps1
```
Then open **http://localhost:5173** in your browser.

### 2. Or start each service manually in separate terminals
- **Terminal 1 — Isolated Agent Runtime (`:8001`)**
  ```powershell
  cd c:\Agent-Wars\agent-runtime
  c:\Agent-Wars\.venv\Scripts\python.exe -m uvicorn server:app --host 127.0.0.1 --port 8001
  ```
- **Terminal 2 — Backend Game Engine & API (`:8000`)**
  ```powershell
  cd c:\Agent-Wars\backend
  c:\Agent-Wars\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
  ```
- **Terminal 3 — Frontend (`:5173`)**
  ```powershell
  cd c:\Agent-Wars\frontend
  npm run dev
  ```

## Running Automated Tests
```powershell
c:\Agent-Wars\.venv\Scripts\pytest.exe c:\Agent-Wars\tests -v
```

