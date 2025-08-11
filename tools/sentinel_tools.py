"""
Advanced Tools for Sentinel Agent
ابزارهای پیشرفته برای عامل سنتینل
"""

import asyncio
import asyncio.subprocess
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import httpx
import socket
from loguru import logger

from config.settings import settings, server_config
from database.models import Ticket, ServerStatus, User
from database.connection import get_db
from utils.persian_processor import persian_datetime, persian_processor


class ServerStatusChecker:
    """Check VPN server status and performance"""
    
    def __init__(self):
        self.timeout = settings.server_check_timeout
        self.servers = server_config.SERVERS
    
    async def check_server_status(self, server_name: Optional[str] = None) -> Dict[str, Any]:
        """Check status of specific server or all servers"""
        try:
            if server_name and server_name.lower() in self.servers:
                # Check specific server
                result = await self._check_single_server(server_name.lower())
                return {
                    "status": "success",
                    "data": {server_name: result},
                    "message": f"وضعیت سرور {self.servers[server_name.lower()]['name']} بررسی شد"
                }
            else:
                # Check all servers
                results = {}
                tasks = []
                
                for server_key in self.servers.keys():
                    task = self._check_single_server(server_key)
                    tasks.append((server_key, task))
                
                # Run checks in parallel
                for server_key, task in tasks:
                    try:
                        result = await task
                        results[server_key] = result
                    except Exception as e:
                        logger.error(f"Error checking server {server_key}: {e}")
                        results[server_key] = {
                            "online": False,
                            "error": str(e),
                            "response_time": None
                        }
                
                return {
                    "status": "success",
                    "data": results,
                    "message": "وضعیت همه سرورها بررسی شد"
                }
                
        except Exception as e:
            logger.error(f"Error in server status check: {e}")
            return {
                "status": "error",
                "data": {},
                "message": f"خطا در بررسی وضعیت سرور: {str(e)}"
            }
    
    async def _check_single_server(self, server_key: str) -> Dict[str, Any]:
        """Check single server status"""
        server_info = self.servers[server_key]
        host = server_info["host"]
        port = server_info["port"]
        
        # Ping test
        ping_result = await self._ping_host(host)
        
        # Port connectivity test
        port_result = await self._check_port_connectivity(host, port)
        
        # HTTP test (if applicable)
        http_result = await self._check_http_connectivity(host)
        
        # Determine overall status
        online = ping_result["success"] and port_result["success"]
        
        response_time = None
        if ping_result["success"] and ping_result.get("time"):
            response_time = ping_result["time"]
        elif port_result["success"] and port_result.get("time"):
            response_time = port_result["time"]
        
        return {
            "online": online,
            "response_time": response_time,
            "ping_success": ping_result["success"],
            "port_accessible": port_result["success"],
            "http_accessible": http_result["success"],
            "location": server_info["location"],
            "persian_name": server_info["name"],
            "recommended_for": server_info["recommended_for"],
            "last_check": datetime.now().isoformat()
        }
    
    async def _ping_host(self, host: str) -> Dict[str, Any]:
        """Ping a host to check connectivity"""
        try:
            # Use platform-appropriate ping command
            import platform
            param = "-n" if platform.system().lower() == "windows" else "-c"
            
            process = await asyncio.create_subprocess_exec(
                "ping", param, "1", host,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await asyncio.wait_for(
                process.communicate(), timeout=self.timeout
            )
            
            if process.returncode == 0:
                # Extract ping time (basic parsing)
                output = stdout.decode()
                # This is a simplified ping time extraction
                import re
                time_match = re.search(r'time[<=](\d+)', output)
                ping_time = int(time_match.group(1)) if time_match else None
                
                return {"success": True, "time": ping_time}
            else:
                return {"success": False, "error": stderr.decode()}
                
        except asyncio.TimeoutError:
            return {"success": False, "error": "Ping timeout"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def _check_port_connectivity(self, host: str, port: int) -> Dict[str, Any]:
        """Check if specific port is accessible"""
        try:
            start_time = datetime.now()
            
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port),
                timeout=self.timeout
            )
            
            writer.close()
            await writer.wait_closed()
            
            response_time = (datetime.now() - start_time).total_seconds() * 1000
            
            return {"success": True, "time": int(response_time)}
            
        except asyncio.TimeoutError:
            return {"success": False, "error": "Connection timeout"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def _check_http_connectivity(self, host: str) -> Dict[str, Any]:
        """Check HTTP connectivity"""
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(f"https://{host}", follow_redirects=True)
                return {"success": response.status_code < 400}
        except Exception:
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.get(f"http://{host}", follow_redirects=True)
                    return {"success": response.status_code < 400}
            except Exception as e:
                return {"success": False, "error": str(e)}


class TicketManager:
    """Manage human assistance tickets"""
    
    def __init__(self):
        self.ticket_format = "%y%m%d-%H%M"
    
    async def create_ticket(
        self,
        user_id: int,
        issue_description: str,
        category: str = "general",
        priority: str = "normal",
        user_context: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """Create a new support ticket"""
        
        try:
            # Generate unique ticket ID
            ticket_id = self._generate_ticket_id()
            
            # Get database session
            from database.connection import db_manager
            db = db_manager.get_sync_session()
            
            try:
                # Get user information
                user = db.query(User).filter(User.telegram_user_id == user_id).first()
                
                if not user:
                    return {
                        "status": "error",
                        "message": "کاربر یافت نشد"
                    }
                
                # Create ticket record
                ticket = Ticket(
                    ticket_id=ticket_id,
                    user_id=user.id,
                    title=self._generate_ticket_title(issue_description),
                    description=issue_description,
                    category=category,
                    priority=priority,
                    user_context=user_context or {},
                    status="open"
                )
                
                db.add(ticket)
                db.commit()
                
                # Send notification to admin channel
                await self._notify_admin_channel(ticket, user)
                
                logger.info(f"Created ticket {ticket_id} for user {user_id}")
                
                return {
                    "status": "success",
                    "ticket_id": ticket_id,
                    "message": f"تیکت شما با شناسه {ticket_id} ایجاد شد. یکی از کارشناسان ما به زودی با شما تماس خواهد گرفت."
                }
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Error creating ticket: {e}")
            return {
                "status": "error",
                "message": "خطا در ایجاد تیکت. لطفاً دوباره تلاش کنید."
            }
    
    def _generate_ticket_id(self) -> str:
        """Generate unique ticket ID"""
        now = datetime.now()
        base_id = now.strftime(self.ticket_format)
        
        # Add random suffix to ensure uniqueness
        import random
        suffix = random.randint(10, 99)
        return f"{base_id}-{suffix}"
    
    def _generate_ticket_title(self, description: str) -> str:
        """Generate ticket title from description"""
        # Extract first few words or use intent-based title
        words = persian_processor.normalize_text(description).split()[:5]
        title = " ".join(words)
        
        if len(title) > 50:
            title = title[:47] + "..."
        
        return title or "درخواست کمک"
    
    async def _notify_admin_channel(self, ticket: Ticket, user: User):
        """Send notification to admin Telegram channel"""
        try:
            # This will be called by the Telegram client
            # For now, we'll store the notification data
            notification = {
                "type": "new_ticket",
                "ticket_id": ticket.ticket_id,
                "user_name": user.persian_name or user.username or "کاربر ناشناس",
                "user_telegram_id": user.telegram_user_id,
                "issue": ticket.description,
                "priority": ticket.priority,
                "created_at": ticket.created_at.isoformat()
            }
            
            # Store in a queue or send directly via Telegram client
            # This will be implemented in the Telegram client module
            logger.info(f"Admin notification prepared for ticket {ticket.ticket_id}")
            
        except Exception as e:
            logger.error(f"Error preparing admin notification: {e}")


class UserSubscriptionManager:
    """Manage user subscription information"""
    
    async def get_subscription_details(self, user_id: int) -> Dict[str, Any]:
        """Get detailed subscription information for user"""
        
        try:
            from database.connection import db_manager
            db = db_manager.get_sync_session()
            
            try:
                user = db.query(User).filter(User.telegram_user_id == user_id).first()
                
                if not user:
                    return {
                        "status": "error",
                        "message": "اطلاعات کاربر یافت نشد"
                    }
                
                # Calculate days remaining
                days_remaining = None
                if user.subscription_end_date:
                    remaining = user.subscription_end_date - datetime.now()
                    days_remaining = remaining.days if remaining.days >= 0 else 0
                
                # Format dates in Persian
                persian_end_date = None
                if user.subscription_end_date:
                    persian_end_date = persian_datetime.to_persian_date(user.subscription_end_date)
                
                subscription_info = {
                    "plan_type": user.plan_type or "نامشخص",
                    "status": user.subscription_status or "نامشخص",
                    "end_date": persian_end_date,
                    "days_remaining": days_remaining,
                    "preferred_servers": user.preferred_servers or [],
                    "registration_date": persian_datetime.to_persian_date(user.registration_date)
                }
                
                return {
                    "status": "success",
                    "data": subscription_info,
                    "message": "اطلاعات اشتراک دریافت شد"
                }
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Error getting subscription details: {e}")
            return {
                "status": "error",
                "message": "خطا در دریافت اطلاعات اشتراک"
            }
    
    async def check_renewal_needed(self, user_id: int) -> Dict[str, Any]:
        """Check if user needs subscription renewal"""
        
        subscription_info = await self.get_subscription_details(user_id)
        
        if subscription_info["status"] != "success":
            return subscription_info
        
        data = subscription_info["data"]
        days_remaining = data.get("days_remaining")
        
        if days_remaining is None:
            return {
                "status": "unknown",
                "needs_renewal": False,
                "message": "تاریخ انقضای اشتراک مشخص نیست"
            }
        
        # Determine renewal urgency
        if days_remaining <= 0:
            urgency = "expired"
            message = "اشتراک شما منقضی شده است"
        elif days_remaining <= 3:
            urgency = "urgent"
            message = f"اشتراک شما {days_remaining} روز دیگر منقضی می‌شود"
        elif days_remaining <= 7:
            urgency = "soon"
            message = f"اشتراک شما {days_remaining} روز دیگر منقضی می‌شود"
        else:
            urgency = "not_needed"
            message = f"اشتراک شما {days_remaining} روز دیگر فعال است"
        
        return {
            "status": "success",
            "needs_renewal": urgency in ["expired", "urgent", "soon"],
            "urgency": urgency,
            "days_remaining": days_remaining,
            "message": message
        }


class ProactiveAssistant:
    """Proactive assistance and recommendations"""
    
    def __init__(self):
        self.server_checker = ServerStatusChecker()
        self.subscription_manager = UserSubscriptionManager()
    
    async def analyze_user_context(self, user_id: int, message: str) -> Dict[str, Any]:
        """Analyze user context and provide proactive suggestions"""
        
        recommendations = []
        
        try:
            # Check subscription status
            subscription_check = await self.subscription_manager.check_renewal_needed(user_id)
            if subscription_check.get("needs_renewal"):
                recommendations.append({
                    "type": "subscription_renewal",
                    "priority": subscription_check.get("urgency", "normal"),
                    "message": subscription_check.get("message", "")
                })
            
            # Analyze message for technical issues
            message_lower = persian_processor.normalize_text(message.lower())
            
            # Check for speed issues
            speed_keywords = ["کند", "آهسته", "سرعت", "لگ", "پینگ"]
            if any(keyword in message_lower for keyword in speed_keywords):
                server_status = await self.server_checker.check_server_status()
                if server_status["status"] == "success":
                    recommendations.append({
                        "type": "server_optimization",
                        "priority": "normal",
                        "message": "بررسی سرورهای بهینه برای بهبود سرعت",
                        "data": server_status["data"]
                    })
            
            # Check for connection issues
            connection_keywords = ["وصل", "اتصال", "قطع", "کانکت"]
            if any(keyword in message_lower for keyword in connection_keywords):
                recommendations.append({
                    "type": "connection_help",
                    "priority": "high",
                    "message": "راهنمایی عیب‌یابی اتصال"
                })
            
            return {
                "status": "success",
                "recommendations": recommendations
            }
            
        except Exception as e:
            logger.error(f"Error in proactive analysis: {e}")
            return {
                "status": "error",
                "recommendations": []
            }


# Initialize tool instances
server_checker = ServerStatusChecker()
ticket_manager = TicketManager()
subscription_manager = UserSubscriptionManager()
proactive_assistant = ProactiveAssistant()
