"""
Telegram Client using Telethon for Personal Account
کلاینت تلگرام با استفاده از تلیتون برای اکانت شخصی
"""

import asyncio
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime, timedelta
import json
from telethon import TelegramClient, events
from telethon.tl.types import User as TelegramUser
from telethon.errors import FloodWaitError, SessionPasswordNeededError
from loguru import logger

from config.settings import settings
from database.models import User, Message, Conversation
from database.connection import get_db
from utils.persian_processor import persian_processor, persian_intent, persian_sentiment, persian_datetime
from ai.gemini_client import gemini_client
from tools.sentinel_tools import server_checker, ticket_manager, subscription_manager, proactive_assistant


class SentinelTelegramClient:
    """Telegram client for Sentinel VPN assistant"""
    
    def __init__(self):
        self.client = None
        self.is_running = False
        self.message_handlers: Dict[str, Callable] = {}
        self._setup_client()
        self._setup_handlers()

    
    def _setup_client(self):
        """Initialize Telegram client"""
        try:
            self.client = TelegramClient(
                settings.telegram_session_name,
                settings.telegram_api_id,
                settings.telegram_api_hash,
                device_model="Sentinel VPN Assistant",
                system_version="1.0.0",
                app_version="1.0.0",
                lang_code="fa",
                system_lang_code="fa"
            )
            
            logger.info("Telegram client initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize Telegram client: {e}")
            raise
    
    def _setup_handlers(self):
        """Setup message handlers"""
        
        @self.client.on(events.NewMessage(incoming=True))
        async def handle_new_message(event):
            """Handle incoming messages"""
            try:
                # Skip if message is from self or channels
                if event.is_channel or event.is_group:
                    return
                
                sender = await event.get_sender()
                if not isinstance(sender, TelegramUser):
                    return
                
                # Process the message
                await self._process_incoming_message(event, sender)
                
            except Exception as e:
                logger.error(f"Error handling message: {e}")
        
        @self.client.on(events.MessageEdited(incoming=True))
        async def handle_edited_message(event):
            """Handle edited messages"""
            try:
                # For now, treat edited messages as new messages
                sender = await event.get_sender()
                if isinstance(sender, TelegramUser):
                    await self._process_incoming_message(event, sender)
                    
            except Exception as e:
                logger.error(f"Error handling edited message: {e}")
    
    async def start(self):
        """Start the Telegram client"""
        try:
            await self.client.start(phone=settings.telegram_phone)
            
            me = await self.client.get_me()
            logger.info(f"Telegram client started as {me.first_name} ({me.username})")
            
            self.is_running = True
            
            # Send startup notification to admin
            await self._send_startup_notification()

        except SessionPasswordNeededError:
            logger.error("Two-factor authentication enabled. Please provide password.")
            raise
        except Exception as e:
            logger.error(f"Error starting Telegram client: {e}")
            raise
    
    async def stop(self):
        """Stop the Telegram client"""
        try:
            self.is_running = False
            await self.client.disconnect()
            logger.info("Telegram client stopped")
        except Exception as e:
            logger.error(f"Error stopping Telegram client: {e}")
    
    async def _process_incoming_message(self, event, sender: TelegramUser):
        """Process incoming message from user"""
        
        try:
            # Extract message details
            user_id = sender.id
            message_text = event.message.text or ""
            message_id = event.message.id
            
            # Skip empty messages
            if not message_text.strip():
                return
            
            logger.info(f"Processing message from {sender.first_name} ({user_id}): \n\n{message_text[:50]}...\n")
            
            # Get or create user in database
            user_data = await self._get_or_create_user(sender)
            
            # Save incoming message
            await self._save_message(user_data["id"], message_text, "user", message_id)
            
            # Process message and generate response
            response = await self._generate_response(user_id, message_text, user_data)
            
            # Send response
            if response and response.get("text"):
                await self._send_message(user_id, response["text"])
                
                # Save assistant response
                await self._save_message(user_data["id"], response["text"], "assistant")
            
            # Handle any tool calls
            if response and response.get("tool_calls"):
                await self._handle_tool_calls(user_id, response["tool_calls"], user_data)
            
        except FloodWaitError as e:
            logger.warning(f"Rate limited. Waiting {e.seconds} seconds")
            await asyncio.sleep(e.seconds)
        except Exception as e:
            logger.error(f"Error processing message: {e}")
            # Send error message to user
            try:
                await self._send_message(
                    user_id,
                    "متأسفم، در حال حاضر مشکل فنی داریم. لطفاً چند لحظه دیگر تلاش کنید."
                )
            except:
                pass
    
    async def _get_or_create_user(self, telegram_user: TelegramUser) -> Dict[str, Any]:
        """Get existing user or create new one"""
        
        from database.connection import db_manager
        
        db = db_manager.get_sync_session()
        try:
            # Check if user exists
            user = db.query(User).filter(User.telegram_user_id == telegram_user.id).first()
            
            if user:
                # Update last activity
                user.last_activity = datetime.now()
                user.total_messages += 1
                db.commit()
            else:
                # Create new user
                user = User(
                    telegram_user_id=telegram_user.id,
                    username=telegram_user.username,
                    first_name=telegram_user.first_name,
                    last_name=telegram_user.last_name,
                    persian_name=telegram_user.first_name,  # Can be updated later
                    total_messages=1
                )
                db.add(user)
                db.commit()
                
                logger.info(f"Created new user: {telegram_user.first_name} ({telegram_user.id})")
            
            return {
                "id": user.id,
                "telegram_user_id": user.telegram_user_id,
                "persian_name": user.persian_name,
                "subscription_end_date": user.subscription_end_date,
                "plan_type": user.plan_type,
                "preferred_servers": user.preferred_servers,
                "preferred_language_tone": user.preferred_language_tone
            }
            
        finally:
            db.close()
    
    async def _save_message(
        self,
        user_db_id: int,
        content: str,
        message_type: str,
        telegram_message_id: Optional[int] = None
    ):
        """Save message to database"""
        
        try:
            from database.connection import db_manager
            
            db = db_manager.get_sync_session()
            try:
                # Get or create conversation for today
                today = datetime.now().date()
                conversation = db.query(Conversation).filter(
                    Conversation.user_id == user_db_id,
                    Conversation.conversation_date >= today
                ).first()
                
                if not conversation:
                    conversation = Conversation(
                        user_id=user_db_id,
                        conversation_date=datetime.now()
                    )
                    db.add(conversation)
                    db.commit()
                
                # Analyze message content
                intent = None
                sentiment_score = None
                entities = None
                
                if message_type == "user":
                    intent, confidence = persian_intent.recognize_intent(content)
                    sentiment = persian_sentiment.analyze_sentiment(content)
                    sentiment_score = sentiment["sentiment"]
                    
                    # Extract VPN-related entities
                    entities = persian_processor.extract_vpn_terms(content)
                
                # Create message record
                message = Message(
                    conversation_id=conversation.id,
                    content=content,
                    message_type=message_type,
                    language_detected="persian",
                    intent=intent,
                    sentiment_score=sentiment_score,
                    entities=entities,
                    telegram_message_id=telegram_message_id
                )
                
                db.add(message)
                db.commit()
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Error saving message: {e}")
    
    async def _generate_response(
        self,
        user_id: int,
        message_text: str,
        user_data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Generate AI response to user message"""
        
        try:
            # Get conversation history
            conversation_history = await self._get_conversation_history(user_data["id"])
            
            # Get available tools
            available_tools = self._get_available_tools()
            
            # Generate response using Gemini
            response = await gemini_client.generate_response(
                user_message=message_text,
                user_context=user_data,
                conversation_history=conversation_history,
                available_tools=available_tools
            )
            
            return response
            
        except Exception as e:
            logger.error(f"Error generating response: {e}")
            return {
                "text": "متأسفم، در حال حاضر نتوانستم پاسخ مناسبی تولید کنم. لطفاً دوباره تلاش کنید.",
                "tool_calls": []
            }
    
    async def _get_conversation_history(self, user_db_id: int) -> List[Dict[str, Any]]:
        """Get recent conversation history for user"""
        
        try:
            from database.connection import db_manager
            
            db = db_manager.get_sync_session()
            try:
                # Get messages from last 24 hours
                yesterday = datetime.now() - timedelta(days=1)
                
                messages = db.query(Message).join(Conversation).filter(
                    Conversation.user_id == user_db_id,
                    Message.timestamp >= yesterday
                ).order_by(Message.timestamp.desc()).limit(10).all()
                
                history = []
                for msg in reversed(messages):  # Reverse to get chronological order
                    history.append({
                        "role": "user" if msg.message_type == "user" else "assistant",
                        "content": msg.content,
                        "timestamp": msg.timestamp.isoformat()
                    })
                
                return history
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Error getting conversation history: {e}")
            return []
    
    def _get_available_tools(self) -> List[Dict[str, Any]]:
        """Get list of available tools for AI"""
        
        return [
            {
                "name": "check_server_status",
                "description": "بررسی وضعیت سرورهای VPN",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "server_name": {
                            "type": "string",
                            "description": "نام سرور (اختیاری)"
                        }
                    }
                }
            },
            {
                "name": "request_human_assistance",
                "description": "ایجاد تیکت برای کمک انسانی",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "issue_description": {
                            "type": "string",
                            "description": "توضیح مشکل کاربر"
                        },
                        "priority": {
                            "type": "string",
                            "enum": ["low", "normal", "high", "urgent"],
                            "description": "اولویت تیکت"
                        }
                    },
                    "required": ["issue_description"]
                }
            },
            {
                "name": "get_subscription_details",
                "description": "دریافت اطلاعات اشتراک کاربر",
                "parameters": {
                    "type": "object",
                    "properties": {}
                }
            }
        ]
    
    async def _handle_tool_calls(
        self,
        user_id: int,
        tool_calls: List[Dict],
        user_data: Dict[str, Any]
    ):
        """Handle AI tool calls"""
        
        for tool_call in tool_calls:
            tool_name = tool_call.get("name")
            arguments = tool_call.get("arguments", {})
            
            try:
                if tool_name == "check_server_status":
                    result = await server_checker.check_server_status(
                        arguments.get("server_name")
                    )
                    await self._send_server_status_message(user_id, result)
                
                elif tool_name == "request_human_assistance":
                    result = await ticket_manager.create_ticket(
                        user_id=user_id,
                        issue_description=arguments.get("issue_description", "کمک انسانی درخواست شده"),
                        priority=arguments.get("priority", "normal"),
                        user_context=user_data
                    )
                    await self._send_ticket_confirmation(user_id, result)
                
                elif tool_name == "get_subscription_details":
                    result = await subscription_manager.get_subscription_details(user_id)
                    await self._send_subscription_info(user_id, result)
                
            except Exception as e:
                logger.error(f"Error executing tool {tool_name}: {e}")
    
    async def _send_message(self, user_id: int, text: str):
        """Send message to user"""
        try:
            await self.client.send_message(user_id, text)
            logger.debug(f"Sent message to {user_id}: {text[:50]}...")
        except Exception as e:
            logger.error(f"Error sending message to {user_id}: {e}")
    
    async def _send_server_status_message(self, user_id: int, result: Dict):
        """Send formatted server status message"""
        
        if result["status"] != "success":
            await self._send_message(user_id, f"خطا در بررسی سرور: {result['message']}")
            return
        
        message_parts = ["📊 وضعیت سرورها:\n"]
        
        for server_key, server_data in result["data"].items():
            status_emoji = "🟢" if server_data["online"] else "🔴"
            name = server_data["persian_name"]
            
            if server_data["response_time"]:
                message_parts.append(f"{status_emoji} {name}: آنلاین (پینگ: {server_data['response_time']}ms)")
            else:
                message_parts.append(f"{status_emoji} {name}: {'آنلاین' if server_data['online'] else 'آفلاین'}")
        
        await self._send_message(user_id, "\n".join(message_parts))
    
    async def _send_ticket_confirmation(self, user_id: int, result: Dict):
        """Send ticket creation confirmation"""
        
        if result["status"] == "success":
            message = f"✅ {result['message']}\n\n🔍 برای پیدا کردن مکالمه، شناسه تیکت را در تلگرام جستجو کنید: {result['ticket_id']}"
        else:
            message = f"❌ {result['message']}"
        
        await self._send_message(user_id, message)
        
        # Also send to admin channel
        if result["status"] == "success":
            await self._send_admin_notification(result["ticket_id"], user_id)
    
    async def _send_subscription_info(self, user_id: int, result: Dict):
        """Send subscription information"""
        
        if result["status"] != "success":
            await self._send_message(user_id, f"خطا در دریافت اطلاعات: {result['message']}")
            return
        
        data = result["data"]
        message_parts = ["📋 اطلاعات اشتراک شما:\n"]
        
        message_parts.append(f"📦 نوع پلن: {data['plan_type']}")
        message_parts.append(f"📅 تاریخ انقضا: {data['end_date'] or 'نامشخص'}")
        
        if data['days_remaining'] is not None:
            if data['days_remaining'] > 0:
                message_parts.append(f"⏰ باقی‌مانده: {data['days_remaining']} روز")
            else:
                message_parts.append("⚠️ اشتراک منقضی شده")
        
        if data['preferred_servers']:
            servers = ", ".join(data['preferred_servers'])
            message_parts.append(f"🌐 سرورهای ترجیحی: {servers}")
        
        await self._send_message(user_id, "\n".join(message_parts))
    
    async def _send_admin_notification(self, ticket_id: str, user_id: int):
        """Send notification to admin channel"""
        
        try:
            admin_message = f"""🎫 تیکت جدید

🆔 شناسه: {ticket_id}
👤 کاربر: {user_id}
🕐 زمان: {persian_datetime.to_persian_datetime(datetime.now())}

برای یافتن مکالمه، شناسه {ticket_id} را جستجو کنید."""
            
            await self.client.send_message(settings.admin_channel_id, admin_message)
            
        except Exception as e:
            logger.error(f"Error sending admin notification: {e}")
    
    async def _send_startup_notification(self):
        """Send startup notification to admin"""
        
        try:
            startup_message = f"""🤖 سیستم سنتینل راه‌اندازی شد

⏰ زمان: {persian_datetime.to_persian_datetime(datetime.now())}
🔄 وضعیت: آماده پاسخگویی

سیستم آماده دریافت و پردازش پیام‌های کاربران است."""
            await self.client.send_message(settings.admin_channel_id, startup_message)
            
        except Exception as e:
            logger.error(f"Error sending startup notification: {e}")


# Initialize client instance
telegram_client = SentinelTelegramClient()
