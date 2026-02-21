#!/bin/bash

# ========================================
# 🛑 JARVIS AI Assistant - Stop Script
# ========================================
# This script stops all running services
# ========================================

RED='\033[0;31m'
GREEN='\033[0;32m'
CYAN='\033[0;36m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${CYAN}"
echo "╔══════════════════════════════════════════════════════════════╗"
echo "║           🛑 Stopping J.A.R.V.I.S. Services                  ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo -e "${NC}"

# Stop MongoDB Docker container
echo -e "${YELLOW}[1/4] Stopping MongoDB...${NC}"
if docker ps -q -f name=jarvis-mongodb | grep -q .; then
    docker stop jarvis-mongodb
    echo -e "${GREEN}   ✅ MongoDB stopped${NC}"
else
    echo -e "${CYAN}   ℹ️  MongoDB container not running${NC}"
fi

# Stop MinIO (find and kill process on port 9000)
echo -e "${YELLOW}[2/4] Stopping MinIO...${NC}"
MINIO_PID=$(lsof -ti:9000 2>/dev/null)
if [ -n "$MINIO_PID" ]; then
    kill $MINIO_PID 2>/dev/null
    echo -e "${GREEN}   ✅ MinIO stopped (PID: $MINIO_PID)${NC}"
else
    echo -e "${CYAN}   ℹ️  MinIO not running${NC}"
fi

# Stop Backend (find and kill process on port 8000 and 8765)
echo -e "${YELLOW}[3/4] Stopping Backend...${NC}"
BACKEND_PID=$(lsof -ti:8000 2>/dev/null)
WS_PID=$(lsof -ti:8765 2>/dev/null)
if [ -n "$BACKEND_PID" ]; then
    kill $BACKEND_PID 2>/dev/null
    echo -e "${GREEN}   ✅ Backend HTTP stopped (PID: $BACKEND_PID)${NC}"
else
    echo -e "${CYAN}   ℹ️  Backend HTTP not running${NC}"
fi
if [ -n "$WS_PID" ]; then
    kill $WS_PID 2>/dev/null
    echo -e "${GREEN}   ✅ Backend WebSocket stopped (PID: $WS_PID)${NC}"
fi

# Stop Frontend (find and kill process on port 5173)
echo -e "${YELLOW}[4/4] Stopping Frontend...${NC}"
FRONTEND_PID=$(lsof -ti:5173 2>/dev/null)
if [ -n "$FRONTEND_PID" ]; then
    kill $FRONTEND_PID 2>/dev/null
    echo -e "${GREEN}   ✅ Frontend stopped (PID: $FRONTEND_PID)${NC}"
else
    echo -e "${CYAN}   ℹ️  Frontend not running${NC}"
fi

echo ""
echo -e "${GREEN}✅ All services stopped.${NC}"
