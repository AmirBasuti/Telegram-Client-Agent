from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import asyncio
from contextlib import asynccontextmanager

from config.settings import settings
from database.connection import get_db, get_optional_db, db_manager
from database.models import User, Conversation, Message, Ticket, ServerStatus
from telegram.client import telegram_client
from tools.sentinel_tools import server_checker, ticket_manager, subscription_manager
from ai.gemini_client import gemini_client
from utils.persian_processor import persian_processor, persian_datetime
from loguru import logger


# Pydantic models for API
class MessageRequest(BaseModel):
    message: str
    user_id: int


class MessageResponse(BaseModel):
    response: str
    processing_time: float
    tools_used: List[str] = []


class ServerStatusResponse(BaseModel):
    servers: Dict[str, Any]
    last_check: str


class TicketRequest(BaseModel):
    user_id: int
    description: str
    priority: str = "normal"


class TicketResponse(BaseModel):
    ticket_id: str
    status: str
    message: str


class UserStatsResponse(BaseModel):
    total_users: int
    active_users: int
    total_messages: int
    open_tickets: int


# Lifespan manager for startup/shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    
    # Startup
    logger.info("Starting Sentinel API server...")
    
    try:
        # Try to initialize database (optional)
        try:
            db_manager.create_tables()
            logger.info("Database tables initialized")
        except Exception as db_error:
            logger.warning(f"Database initialization failed: {db_error}")
            logger.warning("API server running without database persistence")
        
        # Try to start Telegram client (optional)

        # Start background tasks
        asyncio.create_task(periodic_server_check())
        asyncio.create_task(periodic_cleanup())
        
        logger.info("Sentinel API server started successfully")
        
    except Exception as e:
        logger.error(f"Failed to start server: {e}")
        logger.warning("Server starting in degraded mode")
    
    yield
    
    # Shutdown
    logger.info("Shutting down Sentinel API server...")
    
    try:
        await telegram_client.stop()
        logger.info("Telegram client stopped")
        
    except Exception as e:
        logger.error(f"Error during shutdown: {e}")


# Create FastAPI app
app = FastAPI(
    title="Sentinel VPN Assistant API",
    description="Persian-native VPN support assistant",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with Persian greeting"""
    current_time = datetime.now()
    greeting = persian_datetime.get_persian_greeting(current_time)
    
    return {
        "message": f"{greeting}! سیستم سنتینل آماده خدمات‌رسانی است",
        "system": "Sentinel VPN Assistant",
        "version": "1.0.0",
        "status": "active",
        "current_time": persian_datetime.to_persian_datetime(current_time)
    }


# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    
    health_status = {
        "api": "healthy",
        "database": "unknown",
        "telegram": "unknown",
        "ai": "unknown",
        "timestamp": datetime.now().isoformat()
    }
    
    try:
        # Check database
        if db_manager.is_available:
            db = next(get_optional_db())
            if db:
                db.execute("SELECT 1")
                health_status["database"] = "healthy"
                db.close()
            else:
                health_status["database"] = "unavailable"
        else:
            health_status["database"] = "unavailable"
    except Exception as e:
        health_status["database"] = f"error: {str(e)}"
    
    try:
        # Check Telegram client
        if telegram_client.is_running:
            health_status["telegram"] = "healthy"
        else:
            health_status["telegram"] = "not_running"
    except Exception as e:
        health_status["telegram"] = f"error: {str(e)}"
    
    try:
        # Check AI client (simple test)
        test_response = await gemini_client.generate_response(
            "تست", {}, [], []
        )
        if test_response:
            health_status["ai"] = "healthy"
        else:
            health_status["ai"] = "no_response"
    except Exception as e:
        health_status["ai"] = f"error: {str(e)}"
    
    # Determine overall status
    overall_healthy = all(
        status == "healthy" 
        for key, status in health_status.items() 
        if key != "timestamp"
    )
    
    return JSONResponse(
        content=health_status,
        status_code=200 if overall_healthy else 503
    )


# Message processing endpoint
@app.post("/api/message", response_model=MessageResponse)
async def process_message(request: MessageRequest, db=Depends(get_optional_db)):
    """Process a message and return AI response"""
    
    start_time = datetime.now()
    
    try:
        user_data = {
            "id": request.user_id,
            "telegram_user_id": request.user_id,
            "persian_name": f"کاربر {request.user_id}",
            "subscription_end_date": None,
            "plan_type": "demo",
            "preferred_servers": [],
            "preferred_language_tone": "formal"
        }
        
        # Try to get user data from database if available
        if db:
            try:
                user = db.query(User).filter(User.telegram_user_id == request.user_id).first()
                
                if user:
                    user_data = {
                        "id": user.id,
                        "telegram_user_id": user.telegram_user_id,
                        "persian_name": user.persian_name,
                        "subscription_end_date": user.subscription_end_date,
                        "plan_type": user.plan_type,
                        "preferred_servers": user.preferred_servers,
                        "preferred_language_tone": user.preferred_language_tone
                    }
                else:
                    logger.warning(f"User {request.user_id} not found in database, using demo data")
            except Exception as db_error:
                logger.warning(f"Database error, using demo data: {db_error}")
        
        # Generate AI response
        response = await gemini_client.generate_response(
            user_message=request.message,
            user_context=user_data,
            conversation_history=[],
            available_tools=[]
        )
        
        processing_time = (datetime.now() - start_time).total_seconds()
        
        return MessageResponse(
            response=response.get("text", "خطا در تولید پاسخ"),
            processing_time=processing_time,
            tools_used=[tool["name"] for tool in response.get("tool_calls", [])]
        )
        
    except Exception as e:
        logger.error(f"Error processing message: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Server status endpoint
@app.get("/api/servers/status", response_model=ServerStatusResponse)
async def get_server_status():
    """Get current server status"""
    
    try:
        result = await server_checker.check_server_status()
        
        if result["status"] != "success":
            raise HTTPException(status_code=500, detail=result["message"])
        
        return ServerStatusResponse(
            servers=result["data"],
            last_check=datetime.now().isoformat()
        )
        
    except Exception as e:
        logger.error(f"Error getting server status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Ticket creation endpoint
@app.post("/api/tickets", response_model=TicketResponse)
async def create_ticket(request: TicketRequest):
    """Create a support ticket"""
    
    try:
        result = await ticket_manager.create_ticket(
            user_id=request.user_id,
            issue_description=request.description,
            priority=request.priority
        )
        
        if result["status"] != "success":
            raise HTTPException(status_code=400, detail=result["message"])
        
        return TicketResponse(
            ticket_id=result["ticket_id"],
            status="created",
            message=result["message"]
        )
        
    except Exception as e:
        logger.error(f"Error creating ticket: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# User statistics endpoint
@app.get("/api/stats", response_model=UserStatsResponse)
async def get_stats(db=Depends(get_optional_db)):
    """Get system statistics"""
    
    try:
        if db:
            # Total users
            total_users = db.query(User).count()
            
            # Active users (last 24 hours)
            yesterday = datetime.now() - timedelta(days=1)
            active_users = db.query(User).filter(User.last_activity >= yesterday).count()
            
            # Total messages
            total_messages = db.query(Message).count()
            
            # Open tickets
            open_tickets = db.query(Ticket).filter(Ticket.status == "open").count()
        else:
            # Demo mode - return dummy data
            total_users = 0
            active_users = 0
            total_messages = 0
            open_tickets = 0
        
        return UserStatsResponse(
            total_users=total_users,
            active_users=active_users,
            total_messages=total_messages,
            open_tickets=open_tickets
        )
        
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# User management endpoints
@app.get("/api/users/{user_id}")
async def get_user_info(user_id: int, db=Depends(get_db)):
    """Get user information"""
    
    try:
        user = db.query(User).filter(User.telegram_user_id == user_id).first()
        
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        return {
            "telegram_user_id": user.telegram_user_id,
            "persian_name": user.persian_name,
            "username": user.username,
            "subscription_end_date": user.subscription_end_date.isoformat() if user.subscription_end_date else None,
            "plan_type": user.plan_type,
            "subscription_status": user.subscription_status,
            "total_messages": user.total_messages,
            "last_activity": user.last_activity.isoformat(),
            "registration_date": user.registration_date.isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting user info: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/users/{user_id}/conversations")
async def get_user_conversations(user_id: int, limit: int = 10, db=Depends(get_db)):
    """Get user's recent conversations"""
    
    try:
        user = db.query(User).filter(User.telegram_user_id == user_id).first()
        
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        conversations = db.query(Conversation).filter(
            Conversation.user_id == user.id
        ).order_by(Conversation.conversation_date.desc()).limit(limit).all()
        
        result = []
        for conv in conversations:
            messages = db.query(Message).filter(
                Message.conversation_id == conv.id
            ).order_by(Message.timestamp).all()
            
            result.append({
                "id": conv.id,
                "date": conv.conversation_date.isoformat(),
                "summary_persian": conv.summary_persian,
                "sentiment": conv.sentiment,
                "topics": conv.topics.split(",") if conv.topics else [],
                "message_count": len(messages),
                "messages": [
                    {
                        "content": msg.content,
                        "type": msg.message_type,
                        "timestamp": msg.timestamp.isoformat(),
                        "intent": msg.intent,
                        "sentiment": msg.sentiment_score
                    }
                    for msg in messages
                ]
            })
        
        return result
        
    except Exception as e:
        logger.error(f"Error getting conversations: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Background tasks
async def periodic_server_check():
    """Periodically check server status"""
    
    while True:
        try:
            await asyncio.sleep(300)  # Check every 5 minutes
            
            result = await server_checker.check_server_status()
            
            if result["status"] == "success" and db_manager.is_available:
                # Save to database if available
                try:
                    db = next(get_optional_db())
                    if db:
                        for server_key, server_data in result["data"].items():
                            status = ServerStatus(
                                server_name=server_key,
                                server_location=server_data.get("location", ""),
                                is_online=server_data.get("online", False),
                                response_time=server_data.get("response_time"),
                                last_check=datetime.now()
                            )
                            db.add(status)
                        
                        db.commit()
                        db.close()
                except Exception as db_error:
                    logger.warning(f"Failed to save server status to database: {db_error}")
            
        except Exception as e:
            logger.error(f"Error in periodic server check: {e}")


async def periodic_cleanup():
    """Periodic cleanup of old data"""
    
    while True:
        try:
            await asyncio.sleep(3600)  # Run every hour
            
            if not db_manager.is_available:
                continue
            
            # Clean up old server status records (keep last 7 days)
            cutoff_date = datetime.now() - timedelta(days=7)
            
            try:
                db = next(get_optional_db())
                if db:
                    deleted = db.query(ServerStatus).filter(
                        ServerStatus.last_check < cutoff_date
                    ).delete()
                    
                    db.commit()
                    logger.info(f"Cleaned up {deleted} old server status records")
                    db.close()
            except Exception as db_error:
                logger.error(f"Database cleanup failed: {db_error}")
            
        except Exception as e:
            logger.error(f"Error in periodic cleanup: {e}")


# Error handlers
@app.exception_handler(404)
async def not_found_handler(request, exc):
    return JSONResponse(
        status_code=404,
        content={"message": "درخواست شده یافت نشد", "detail": "Not found"}
    )


@app.exception_handler(500)
async def internal_error_handler(request, exc):
    logger.error(f"Internal server error: {exc}")
    return JSONResponse(
        status_code=500,
        content={"message": "خطای داخلی سرور", "detail": "Internal server error"}
    )


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.api:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        log_level=settings.log_level.lower()
    )
