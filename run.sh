#!/bin/bash
# Author: Jaime Alfredo Bonilla Perez — jaimebp@gmail.com
set -e

MODE="${1:-start}"
COMPOSE_FILE="docker-compose.yml"

case "$MODE" in
    start)
        echo "=== Starting services ==="
        docker compose -f "$COMPOSE_FILE" up -d
        echo "Proxy:  http://localhost:8000/v1/models"
        echo "Chroma: http://localhost:8001"
        echo "Ollama: http://localhost:11434"
        ;;
    stop)
        echo "=== Stopping services ==="
        docker compose -f "$COMPOSE_FILE" stop
        echo "Stopped."
        ;;
    restart)
        echo "=== Restarting services ==="
        docker compose -f "$COMPOSE_FILE" restart
        echo "Restarted."
        ;;
    logs)
        docker compose -f "$COMPOSE_FILE" logs -f
        ;;
    status)
        docker compose -f "$COMPOSE_FILE" ps
        ;;
    clean)
        echo "=== Cleaning ALL (data + containers + volumes) ==="
        docker compose -f "$COMPOSE_FILE" down -v
        sudo rm -rf data/chroma
        echo "All data deleted. To start fresh: ./run.sh start"
        ;;
    clean-data)
        echo "=== Cleaning vector database only ==="
        docker compose -f "$COMPOSE_FILE" stop chroma
        sudo rm -rf data/chroma
        docker compose -f "$COMPOSE_FILE" start chroma
        echo "ChromaDB restarted from scratch."
        ;;
    pull-model)
        MODEL="${2:-lfm2:24b}"
        echo "=== Downloading Ollama model: $MODEL ==="
        docker compose -f "$COMPOSE_FILE" run ollama ollama pull "$MODEL"
        echo "Model $MODEL ready."
        ;;
    shell)
        docker compose -f "$COMPOSE_FILE" exec proxy bash
        ;;
    *)
        echo "Usage: ./run.sh <command>"
        echo ""
        echo "Commands:"
        echo "  start         Start services (default)"
        echo "  stop          Stop services"
        echo "  restart       Restart services"
        echo "  status        Show service status"
        echo "  logs          Tail logs in real time"
        echo "  clean         DELETE ALL (data, containers, volumes)"
        echo "  clean-data    Delete only the vector database (ChromaDB)"
        echo "  pull-model [m] Download an Ollama model (default: lfm2:24b)"
        echo "  shell         Open shell inside proxy container"
        ;;
esac
