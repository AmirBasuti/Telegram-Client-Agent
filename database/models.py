"""
Database Models for Project Sentinel
مدل‌های پایگاه داده پروژه سنتینل
"""

from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean, JSON, ForeignKey, BigInteger
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime
from typing import Optional, Dict, Any

Base = declarative_base()


class User(Base):
    """User model with Persian language support"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    telegram_user_id = Column(BigInteger, unique=True, index=True, nullable=False)
    username = Column(String(255), nullable=True)
    persian_name = Column(String(255), nullable=True)
    first_name = Column(String(255), nullable=True)
    last_name = Column(String(255), nullable=True)
    
    # Subscription details
    subscription_end_date = Column(DateTime, nullable=True)
    plan_type = Column(String(100), nullable=True)
    subscription_status = Column(String(50), default="active")  # active, expired, suspended
    
    # Preferences
    preferred_language_tone = Column(String(20), default="formal")  # formal, casual, friendly
    preferred_servers = Column(JSON, nullable=True)  # List of preferred server locations
    persian_calendar_pref = Column(Boolean, default=True)
    
    # User behavior tracking
    last_activity = Column(DateTime, default=func.now())
    total_messages = Column(Integer, default=0)
    registration_date = Column(DateTime, default=func.now())
    
    # Relationships
    conversations = relationship("Conversation", back_populates="user", cascade="all, delete-orphan")
    tickets = relationship("Ticket", back_populates="user", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<User(telegram_id={self.telegram_user_id}, name={self.persian_name})>"


class Conversation(Base):
    """Conversation history and summaries"""
    __tablename__ = "conversations"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Conversation content
    summary_persian = Column(Text, nullable=True)
    summary_english = Column(Text, nullable=True)
    topics = Column(String(500), nullable=True)  # Comma-separated keywords
    sentiment = Column(String(20), default="neutral")  # positive, neutral, negative, frustrated
    
    # Technical details
    issues_resolved = Column(JSON, nullable=True)  # List of resolved issues
    servers_discussed = Column(JSON, nullable=True)  # Servers mentioned in conversation
    tools_used = Column(JSON, nullable=True)  # Tools that were called
    
    # Timestamps
    conversation_date = Column(DateTime, default=func.now())
    last_updated = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Conversation(id={self.id}, user_id={self.user_id}, date={self.conversation_date})>"


class Message(Base):
    """Individual messages within conversations"""
    __tablename__ = "messages"
    
    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"), nullable=False)
    
    # Message content
    content = Column(Text, nullable=False)
    message_type = Column(String(20), default="user")  # user, assistant, system
    language_detected = Column(String(10), default="fa")  # fa, en, mixed
    
    # AI processing
    intent = Column(String(100), nullable=True)  # Detected user intent
    entities = Column(JSON, nullable=True)  # Extracted entities
    sentiment_score = Column(String(20), nullable=True)
    
    # Metadata
    telegram_message_id = Column(BigInteger, nullable=True)
    timestamp = Column(DateTime, default=func.now())
    processing_time = Column(Integer, nullable=True)  # milliseconds
    
    # Relationships
    conversation = relationship("Conversation", back_populates="messages")
    
    def __repr__(self):
        return f"<Message(id={self.id}, type={self.message_type}, timestamp={self.timestamp})>"


class Ticket(Base):
    """Human assistance tickets"""
    __tablename__ = "tickets"
    
    id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(String(50), unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Ticket details
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(100), default="general")  # technical, billing, general
    priority = Column(String(20), default="normal")  # low, normal, high, urgent
    status = Column(String(20), default="open")  # open, in_progress, resolved, closed
    
    # User context when ticket was created
    user_context = Column(JSON, nullable=True)  # Conversation history, subscription info
    server_status_snapshot = Column(JSON, nullable=True)  # Server status when ticket created
    
    # Resolution
    resolution = Column(Text, nullable=True)
    resolved_by = Column(String(100), nullable=True)
    resolution_time = Column(Integer, nullable=True)  # minutes
    
    # Timestamps
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    resolved_at = Column(DateTime, nullable=True)
    
    # Relationships
    user = relationship("User", back_populates="tickets")
    
    def __repr__(self):
        return f"<Ticket(id={self.ticket_id}, status={self.status}, user_id={self.user_id})>"


class ServerStatus(Base):
    """VPN server monitoring data"""
    __tablename__ = "server_status"
    
    id = Column(Integer, primary_key=True, index=True)
    server_name = Column(String(100), nullable=False)
    server_location = Column(String(100), nullable=False)
    
    # Status information
    is_online = Column(Boolean, default=True)
    response_time = Column(Integer, nullable=True)  # milliseconds
    last_check = Column(DateTime, default=func.now())
    
    # Performance metrics
    cpu_usage = Column(Integer, nullable=True)  # percentage
    memory_usage = Column(Integer, nullable=True)  # percentage
    active_connections = Column(Integer, nullable=True)
    bandwidth_usage = Column(JSON, nullable=True)  # {upload: MB, download: MB}
    
    # Status history
    uptime_percentage = Column(Integer, default=100)  # last 24h
    incidents_count = Column(Integer, default=0)  # last 7 days
    
    def __repr__(self):
        return f"<ServerStatus(server={self.server_name}, online={self.is_online})>"


class AIInteraction(Base):
    """Track AI model interactions for improvement"""
    __tablename__ = "ai_interactions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    # Input/Output
    user_input = Column(Text, nullable=False)
    ai_response = Column(Text, nullable=False)
    tools_called = Column(JSON, nullable=True)  # List of tools used
    
    # Processing details
    model_used = Column(String(50), default="gemini-1.5-pro")
    processing_time = Column(Integer, nullable=True)  # milliseconds
    token_usage = Column(JSON, nullable=True)  # {input: count, output: count}
    
    # Quality metrics
    user_satisfaction = Column(String(20), nullable=True)  # satisfied, neutral, dissatisfied
    follow_up_needed = Column(Boolean, default=False)
    
    # Metadata
    timestamp = Column(DateTime, default=func.now())
    session_id = Column(String(100), nullable=True)
    
    def __repr__(self):
        return f"<AIInteraction(id={self.id}, timestamp={self.timestamp})>"


class SystemEvent(Base):
    """System events and monitoring"""
    __tablename__ = "system_events"
    
    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String(50), nullable=False)  # startup, shutdown, error, warning
    event_category = Column(String(50), nullable=False)  # telegram, database, ai, server
    
    # Event details
    message = Column(Text, nullable=False)
    details = Column(JSON, nullable=True)
    severity = Column(String(20), default="info")  # debug, info, warning, error, critical
    
    # Context
    user_id = Column(Integer, nullable=True)
    session_id = Column(String(100), nullable=True)
    
    # Timestamp
    timestamp = Column(DateTime, default=func.now())
    
    def __repr__(self):
        return f"<SystemEvent(type={self.event_type}, severity={self.severity})>"
