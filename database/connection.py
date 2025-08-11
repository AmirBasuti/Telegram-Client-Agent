from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool
import asyncpg
from typing import Generator
from loguru import logger
from fastapi import HTTPException

from config.settings import settings
from database.models import Base


class DatabaseManager:
    """Manages PostgreSQL database connections"""
    
    def __init__(self):
        self.engine = None
        self.SessionLocal = None
        self.is_available = False
        self._setup_database()
    
    def _setup_database(self):
        """Initialize database engine and session factory"""
        try:
            # Create SQLAlchemy engine
            self.engine = create_engine(
                settings.database_url,
                pool_pre_ping=True,
                pool_recycle=300,
                echo=settings.debug,
                # Support for Persian characters
                connect_args={
                    "options": "-c timezone=Asia/Tehran",
                    "client_encoding": "utf8"
                }
            )
            
            # Create session factory
            self.SessionLocal = sessionmaker(
                autocommit=False,
                autoflush=False,
                bind=self.engine
            )
            
            self.is_available = True
            logger.info("PostgreSQL database connection established")
            
        except Exception as e:
            logger.error(f"Failed to connect to PostgreSQL: {e}")
            self.is_available = False
            # Don't raise - allow application to continue without database
    
    def create_tables(self):
        """Create all database tables"""
        if not self.is_available:
            raise Exception("Database is not available")
            
        try:
            Base.metadata.create_all(bind=self.engine)
            logger.info("Database tables created successfully")
        except Exception as e:
            logger.error(f"Failed to create database tables: {e}")
            raise
    
    def get_session(self) -> Generator[Session, None, None]:
        """Get database session"""
        if not self.is_available:
            raise Exception("Database is not available")
            
        session = self.SessionLocal()
        try:
            yield session
        except Exception as e:
            session.rollback()
            logger.error(f"Database session error: {e}")
            raise
        finally:
            session.close()
    
    def get_sync_session(self) -> Session:
        """Get synchronous database session"""
        if not self.is_available:
            raise Exception("Database is not available")
        return self.SessionLocal()


# Initialize database manager
db_manager = DatabaseManager()


# Dependency functions for FastAPI
def get_db():
    """Dependency to get database session"""
    if not db_manager.is_available:
        raise HTTPException(status_code=503, detail="Database service unavailable")
    return next(db_manager.get_session())


def get_optional_db():
    """Optional dependency to get database session - returns None if unavailable"""
    if not db_manager.is_available:
        return None
    return next(db_manager.get_session())
