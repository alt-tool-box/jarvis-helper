#!/usr/bin/env python3
"""
Jarvis AI Assistant - Main Entry Point

Usage:
    python main.py          # Start the server (default)
    python main.py cli      # Run in CLI mode
    python main.py server   # Start the server
"""

import sys
import os

# Add the backend directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def run_cli():
    """Run Jarvis in CLI mode for testing."""
    from app.agent import jarvis_agent
    
    print("\n" + "=" * 50)
    print("🤖 JARVIS - Local AI Assistant (CLI Mode)")
    print("=" * 50)
    print("Commands: 'quit', 'clear'")
    print("=" * 50 + "\n")
    
    while True:
        try:
            user_input = input("You: ").strip()
            
            if not user_input:
                continue
            
            if user_input.lower() in ['quit', 'exit', 'q']:
                print("\nGoodbye! 👋")
                break
            
            if user_input.lower() == 'clear':
                jarvis_agent.clear_history()
                print("✓ History cleared.\n")
                continue
            
            print("\nJarvis: ", end="", flush=True)
            response = jarvis_agent.chat_sync(user_input)
            print(response + "\n")
            
        except KeyboardInterrupt:
            print("\n\nGoodbye! 👋")
            break
        except Exception as e:
            print(f"\nError: {e}\n")


def run_server():
    """Run the WebSocket and HTTP server."""
    # Import server first (this loads all dependencies including numpy)
    from app.server import main as server_main
    from config import PRELOAD_WHISPER, WHISPER_MODEL, get_logger
    
    logger = get_logger("startup")
    
    # Check if Ollama whisper model is available
    if PRELOAD_WHISPER:
        try:
            from app.tools.file_processor import preload_whisper_model
            logger.info(f"🎵 Checking Whisper model: {WHISPER_MODEL}")
            preload_whisper_model()
        except Exception as e:
            logger.warning(f"⚠️  Whisper check failed: {e}")
    
    server_main()


def main():
    """Main entry point."""
    mode = sys.argv[1] if len(sys.argv) > 1 else "server"
    
    if mode == "cli":
        run_cli()
    else:
        run_server()


if __name__ == "__main__":
    main()
