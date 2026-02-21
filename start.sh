#!/bin/bash

# ========================================
# 🤖 JARVIS AI Assistant - Startup Script
# ========================================
# This script starts all required services:
# 1. MongoDB (Docker)
# 2. MinIO (Object Storage)
# 3. Backend (FastAPI + WebSocket)
# 4. Frontend (Electron UI)
# ========================================

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
CYAN='\033[0;36m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo -e "${CYAN}"
echo "╔══════════════════════════════════════════════════════════════╗"
echo "║           🤖 J.A.R.V.I.S. AI Assistant                       ║"
echo "║         Just A Rather Very Intelligent System                ║"
echo "╠══════════════════════════════════════════════════════════════╣"
echo "║  Starting all services...                                    ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo -e "${NC}"

# Function to check if a command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Function to check if a port is in use
port_in_use() {
    lsof -i:"$1" >/dev/null 2>&1
}

# Check prerequisites
echo -e "${YELLOW}[1/5] Checking prerequisites...${NC}"

if ! command_exists docker; then
    echo -e "${RED}❌ Docker is not installed. Please install Docker first.${NC}"
    exit 1
fi

if [ ! -f "$HOME/go/bin/minio" ]; then
    echo -e "${RED}❌ MinIO not found at ~/go/bin/minio${NC}"
    echo -e "${YELLOW}   Install with: go install github.com/minio/minio@latest${NC}"
    exit 1
fi

if ! command_exists python3; then
    echo -e "${RED}❌ Python3 is not installed.${NC}"
    exit 1
fi

if ! command_exists npm; then
    echo -e "${RED}❌ npm is not installed.${NC}"
    exit 1
fi

echo -e "${GREEN}✅ All prerequisites found${NC}"

# Create MinIO data directory if it doesn't exist
mkdir -p ~/minio_data

# Detect OS for terminal commands
OS="$(uname -s)"

open_terminal() {
    local title="$1"
    local cmd="$2"
    
    if [[ "$OS" == "Darwin" ]]; then
        # macOS - use osascript to open Terminal.app
        osascript -e "tell application \"Terminal\"" \
                  -e "activate" \
                  -e "do script \"cd '$SCRIPT_DIR' && $cmd\"" \
                  -e "end tell"
    elif [[ "$OS" == "Linux" ]]; then
        # Linux - try common terminal emulators
        if command_exists gnome-terminal; then
            gnome-terminal --title="$title" -- bash -c "echo '=== $title ===' && cd '$SCRIPT_DIR' && $cmd; exec bash"
        elif command_exists xterm; then
            xterm -title "$title" -e "echo '=== $title ===' && cd '$SCRIPT_DIR' && $cmd; bash" &
        elif command_exists konsole; then
            konsole --new-tab -e bash -c "echo '=== $title ===' && cd '$SCRIPT_DIR' && $cmd; exec bash" &
        else
            echo -e "${RED}No supported terminal emulator found${NC}"
            exit 1
        fi
    else
        echo -e "${RED}Unsupported OS: $OS${NC}"
        exit 1
    fi
}

# Start MongoDB
echo -e "${YELLOW}[2/5] Starting MongoDB...${NC}"
if port_in_use 27017; then
    echo -e "${GREEN}   ✅ MongoDB already running on port 27017${NC}"
else
    open_terminal "MongoDB" "docker run --rm -p 27017:27017 --name jarvis-mongodb mongodb/mongodb-atlas-local"
    echo -e "${GREEN}   ✅ MongoDB starting in new terminal${NC}"
    sleep 3
fi

# Start MinIO
echo -e "${YELLOW}[3/5] Starting MinIO...${NC}"
if port_in_use 9000; then
    echo -e "${GREEN}   ✅ MinIO already running on port 9000${NC}"
else
    open_terminal "MinIO Storage" "export MINIO_ROOT_USER=minioadmin && export MINIO_ROOT_PASSWORD=minioadmin && ~/go/bin/minio server ~/minio_data --console-address ':9001'"
    echo -e "${GREEN}   ✅ MinIO starting in new terminal${NC}"
    echo -e "${CYAN}      Console: http://localhost:9001 (minioadmin/minioadmin)${NC}"
    sleep 2
fi

# Start Backend
echo -e "${YELLOW}[4/5] Starting Backend...${NC}"
if port_in_use 8000; then
    echo -e "${GREEN}   ✅ Backend already running on port 8000${NC}"
else
    open_terminal "Backend Server" "cd backend && source venv/bin/activate 2>/dev/null || python3 -m venv venv && source venv/bin/activate && pip install -q -r requirements.txt && python main.py"
    echo -e "${GREEN}   ✅ Backend starting in new terminal${NC}"
    echo -e "${CYAN}      HTTP API: http://localhost:8000${NC}"
    echo -e "${CYAN}      WebSocket: ws://192.168.1.9:8765${NC}"
    sleep 3
fi

# Start Frontend
echo -e "${YELLOW}[5/5] Starting Frontend...${NC}"
open_terminal "Electron UI" "cd electron-ui && npm install && npm run dev"
echo -e "${GREEN}   ✅ Frontend starting in new terminal${NC}"

# Summary
echo ""
echo -e "${CYAN}"
echo "╔══════════════════════════════════════════════════════════════╗"
echo "║           🚀 All services are starting!                      ║"
echo "╠══════════════════════════════════════════════════════════════╣"
echo "║  MongoDB:    mongodb://localhost:27017                       ║"
echo "║  MinIO:      http://localhost:9000 (API)                     ║"
echo "║              http://localhost:9001 (Console)                 ║"
echo "║  Backend:    http://localhost:8000                           ║"
echo "║  WebSocket:  ws://192.168.1.9:8765                           ║"
echo "║  Frontend:   http://localhost:5173 (Vite dev server)         ║"
echo "╠══════════════════════════════════════════════════════════════╣"
echo "║  Credentials:                                                ║"
echo "║  MinIO: minioadmin / minioadmin                              ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo -e "${NC}"

echo -e "${GREEN}✅ Startup complete! Check the terminal windows for each service.${NC}"
echo -e "${YELLOW}💡 Tip: Wait a few seconds for all services to fully initialize.${NC}"
