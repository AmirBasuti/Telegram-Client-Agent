import asyncio
import sys
import signal
from pathlib import Path
from loguru import logger

# Add project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from config.settings import settings
from database.connection import db_manager
from telegram.client import telegram_client
from app.api import app
from utils.memory_cache import memory_cache
import uvicorn


class SentinelApplication:
    """Main Sentinel application orchestrator"""
    
    def __init__(self):
        self.is_running = False
        self.setup_logging()
    
    def setup_logging(self):
        """Configure logging"""
        logger.remove()  # Remove default handler
        
        # Console logging
        logger.add(
            sys.stdout,
            format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
            level=settings.log_level,
            colorize=True
        )
        
        # File logging
        logger.add(
            settings.log_file,
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
            level=settings.log_level,
            rotation="10 MB",
            retention="30 days",
            compression="zip",
            encoding="utf-8"
        )
        
        logger.info("Logging configured")
    
    async def initialize_database(self):
        """Initialize database and create tables"""
        try:
            logger.info("Initializing database...")
            db_manager.create_tables()
            logger.info("Database initialized successfully")
            return True
        except Exception as e:
            logger.warning(f"Database initialization failed: {e}")
            logger.warning("Running without database persistence...")
            return False
    
    async def start_telegram_client(self):
        """Start Telegram userbot client"""
        try:
            logger.info("Starting Telegram client...")
            await telegram_client.start()
            logger.info("Telegram client started successfully")
            return True
        except Exception as e:
            logger.warning(f"Telegram client startup failed: {e}")
            logger.warning("Running without Telegram integration...")
            return False
    
    async def start_api_server(self):
        """Start FastAPI server"""
        try:
            logger.info("Starting API server...")
            
            config = uvicorn.Config(
                app,
                host=settings.host,
                port=settings.port,
                log_level=settings.log_level.lower(),
                access_log=True,
                reload=settings.debug
            )
            
            server = uvicorn.Server(config)
            await server.serve()
            
        except Exception as e:
            logger.error(f"Failed to start API server: {e}")
            raise
    
    async def start(self):
        """Start all application components"""
        try:
            logger.info("🚀 Starting Sentinel VPN Assistant...")
            
            # Try to initialize database (optional)
            db_available = await self.initialize_database()
            
            # Start memory cache
            await memory_cache.start()
            
            # Start Telegram client
            telegram_available = await self.start_telegram_client()
            
            # Start API server
            self.is_running = True
            logger.info("✅ Sentinel VPN Assistant started successfully!")
            logger.info(f"📱 Telegram client: {'Active' if telegram_available else 'Disabled (demo mode)'}")
            logger.info(f"💾 Database: {'Connected' if db_available else 'Running in memory-only mode'}")
            logger.info(f"🌐 API server: http://{settings.host}:{settings.port}")
            logger.info(f"📊 Admin dashboard: http://{settings.host}:{settings.port}/docs")
            
            # Keep the application running
            await self.start_api_server()
            
        except KeyboardInterrupt:
            logger.info("Received shutdown signal...")
            await self.shutdown()
        except Exception as e:
            logger.error(f"Failed to start application: {e}")
            await self.shutdown()
            sys.exit(1)
    
    async def shutdown(self):
        """Gracefully shutdown all components"""
        try:
            logger.info("🛑 Shutting down Sentinel VPN Assistant...")
            
            self.is_running = False
            
            # Stop memory cache
            await memory_cache.stop()
            
            # Stop Telegram client
            if telegram_client.is_running:
                await telegram_client.stop()
                logger.info("Telegram client stopped")
            
            logger.info("✅ Sentinel VPN Assistant shutdown complete")
            
        except Exception as e:
            logger.error(f"Error during shutdown: {e}")


def setup_signal_handlers(app_instance: SentinelApplication):
    """Setup signal handlers for graceful shutdown"""
    
    def signal_handler(sig, frame):
        logger.info(f"Received signal {sig}")
        asyncio.create_task(app_instance.shutdown())
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)


async def main():
    """Main entry point"""
    
    # Create application instance
    app_instance = SentinelApplication()
    
    # Setup signal handlers
    setup_signal_handlers(app_instance)
    
    # Start application
    await app_instance.start()


if __name__ == "__main__":
    try:
        # Run the application
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Application interrupted by user")
    except Exception as e:
        logger.error(f"Application crashed: {e}")
        sys.exit(1)
