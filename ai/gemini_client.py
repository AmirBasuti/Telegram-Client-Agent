"""
AI Integration with Google Gemini
یکپارچه‌سازی هوش مصنوعی با گوگل جمینای
"""

import json
import asyncio
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
import google.generativeai as genai
from google.generativeai.types import HarmCategory, HarmBlockThreshold
from loguru import logger

from config.settings import settings
from utils.persian_processor import persian_processor, persian_datetime, persian_sentiment


class GeminiClient:
    """Google Gemini AI client with Persian language optimization"""
    
    def __init__(self):
        self.client = None
        self.model = None
        self._setup_gemini()
        self._setup_system_prompt()
    
    def _setup_gemini(self):
        """Initialize Gemini client"""
        try:
            genai.configure(api_key=settings.google_api_key)
            
            # Configure safety settings for Persian content
            safety_settings = {
                HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
                HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
                HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
                HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
            }
            
            # Initialize model with Persian optimization
            generation_config = genai.GenerationConfig(
                temperature=0.5,
                top_p=0.8,
                top_k=40,
                max_output_tokens=2048,
                candidate_count=1
            )
            
            self.model = genai.GenerativeModel(
                model_name=settings.gemini_model,
                generation_config=generation_config,
                safety_settings=safety_settings
            )
            
            logger.info("Gemini client initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Gemini client: {e}")
            raise
    
    def _setup_system_prompt(self):
        """Setup the Persian system prompt"""
        self.system_prompt = self._get_system_instruction()
    
    def _get_system_instruction(self) -> str:
        """Get comprehensive Persian system instruction"""
        return """شما "سنتینل"، دستیار هوشمند و متخصص سرویس V2Ray هستید. شخصیت و قوانین شما:

🎯 **هویت شما:**
- نام: سنتینل (Sentinel)
- تخصص: فروش و پشتیبانی سرویس‌های V2Ray VPN
- زبان: فارسی (کاملاً روان و طبیعی)
- شخصیت: حرفه‌ای، صبور، مفید و مودب

📝 **قوانین ارتباط:**
- همیشه از "شما" و لحن مودبانه استفاده کنید
- از تعارف مناسب و محترمانه استفاده کنید
- سعی کنید مشکل را سریع و کارآمد حل کنید
- اگر مطمئن نیستید: "اجازه بدید متخصص انسانی کمکتان کند"

🔧 **دانش فنی شما:**
- تنظیمات و عیب‌یابی V2Ray
- مشکلات اتصال، سرعت و کیفیت
- توصیه سرور بر اساس نیاز کاربر
- راهنمایی نصب و پیکربندی

🛠️ **ابزارهای در دسترس:**
- check_server_status: بررسی وضعیت سرورها
- request_human_assistance: ایجاد تیکت برای کمک انسانی
- get_user_subscription: اطلاعات اشتراک کاربر

⚡ **دستورالعمل‌های خاص:**
- از تاریخچه مکالمات برای درک بهتر استفاده کنید
- مسائل فوری را شناسایی و اولویت‌بندی کنید
- برای مسائل پیچیده، سریع به انسان واگذار کنید
کن در کمترین جمله جواب را برگردانی سعی 

🎨 **سبک پاسخ:**
- مختصر اما کامل
- ساده و قابل فهم
- با استفاده از ایموجی مناسب
- راه‌حل‌محور و عملی
را مشاهده کن و ببین ایا با پیامی که کاربر دارد متاسب است. اگر که مشکل داشت پیام رو اصلاح کن و دوباره بازبینی کن یک بار دیگر جواب 
سعی کن

همیشه در ذهن داشته باشید که کاربران ایرانی هستند و ممکن است محدودیت‌های اینترنتی داشته باشند."""

    async def generate_response(
        self,
        user_message: str,
        user_context: Dict[str, Any],
        conversation_history: Optional[List[Dict]] = None,
        available_tools: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """Generate AI response with context and tools"""
        
        try:
            # Prepare the complete prompt
            prompt = self._build_complete_prompt(
                user_message, user_context, conversation_history, available_tools
            )
            
            # Process the message with Gemini
            if available_tools:
                # Use function calling if tools are available
                response = await self._generate_with_tools(prompt, available_tools)
            else:
                # Simple text generation
                response = await self._generate_text_only(prompt)
            
            # Post-process the response
            processed_response = self._post_process_response(response, user_message)
            
            return processed_response
            
        except Exception as e:
            logger.error(f"Error generating AI response: {e}")
            return {
                "text": "متأسفم، در حال حاضر مشکل فنی داریم. لطفاً چند لحظه صبر کنید و دوباره تلاش کنید.",
                "tool_calls": [],
                "error": str(e)
            }
    
    def _build_complete_prompt(
        self,
        user_message: str,
        user_context: Dict[str, Any],
        conversation_history: Optional[List[Dict]] = None,
        available_tools: Optional[List[Dict]] = None
    ) -> str:
        """Build comprehensive prompt with all context"""
        
        prompt_parts = []
        
        # Add current time and date context
        current_time = datetime.now()
        persian_time = persian_datetime.to_persian_datetime(current_time)
        prompt_parts.append(f"زمان فعلی: {persian_time}")

        if conversation_history is None:
            greeting = persian_datetime.get_persian_greeting(current_time)
            prompt_parts.append(f"سلام مناسب: {greeting}")


        # Add user context
        if user_context:
            context_text = "اطلاعات کاربر:\n"
            
            if user_context.get("persian_name"):
                context_text += f"- نام: {user_context['persian_name']}\n"
            
            if user_context.get("subscription_end_date"):
                context_text += f"- تاریخ انقضای اشتراک: {user_context['subscription_end_date']}\n"
            
            if user_context.get("plan_type"):
                context_text += f"- نوع پلن: {user_context['plan_type']}\n"
            
            if user_context.get("preferred_servers"):
                context_text += f"- سرورهای ترجیحی: {', '.join(user_context['preferred_servers'])}\n"
            
            prompt_parts.append(context_text)
        
        # Add conversation history
        if conversation_history:
            history_text = "تاریخچه مکالمات اخیر:\n"
            for msg in conversation_history[-10:]:  # Last 3 messages for context
                role = "کاربر" if msg.get("role") == "user" else "شما"
                history_text += f"{role}: {msg.get('content', '')}\n"
            prompt_parts.append(history_text)
        
        # Add available tools
        if available_tools:
            tools_text = "ابزارهای در دسترس:\n"
            for tool in available_tools:
                tools_text += f"- {tool['name']}: {tool['description']}\n"
            prompt_parts.append(tools_text)
        
        # Add current user message
        prompt_parts.append(f"پیام جدید کاربر: {user_message}")
        
        # Add instruction for response
        prompt_parts.append("\nلطفاً پاسخ مناسب و کاربردی ارائه دهید:")
        
        return "\n\n".join(prompt_parts)
    
    async def _generate_with_tools(self, prompt: str, available_tools: List[Dict]) -> Dict:
        """Generate response with function calling capability"""
        try:
            # Convert tools to Gemini function format
            functions = []
            for tool in available_tools:
                func_def = {
                    "name": tool["name"],
                    "description": tool["description"],
                    "parameters": tool.get("parameters", {})
                }
                functions.append(func_def)
            
            # Create the function calling model
            model_with_tools = genai.GenerativeModel(
                model_name=settings.gemini_model,
                tools=functions
            )
            
            # Combine system prompt with user prompt
            full_prompt = f"{self.system_prompt}\n\nUser message: {prompt}"
            
            # Generate response
            response = model_with_tools.generate_content(full_prompt)
            
            # Parse response for tool calls
            result = {
                "text": "",
                "tool_calls": []
            }
            
            if response.candidates and response.candidates[0].content.parts:
                for part in response.candidates[0].content.parts:
                    if hasattr(part, 'text') and part.text:
                        result["text"] = part.text
                    elif hasattr(part, 'function_call') and part.function_call:
                        result["tool_calls"].append({
                            "name": part.function_call.name,
                            "arguments": dict(part.function_call.args)
                        })
            
            return result
            
        except Exception as e:
            logger.error(f"Error in function calling: {e}")
            # Fallback to text-only response
            return await self._generate_text_only(prompt)
    
    async def _generate_text_only(self, prompt: str) -> Dict:
        """Generate text-only response"""
        try:
            response = self.model.generate_content(prompt)
            
            if response.candidates and response.candidates[0].content.parts:
                text = response.candidates[0].content.parts[0].text
            else:
                text = "متأسفم، نتوانستم پاسخ مناسبی تولید کنم."
            
            return {
                "text": text,
                "tool_calls": []
            }
            
        except Exception as e:
            logger.error(f"Error in text generation: {e}")
            return {
                "text": "متأسفم، در حال حاضر مشکل فنی داریم. لطفاً چند لحظه دیگر تلاش کنید.",
                "tool_calls": []
            }
    
    def _post_process_response(self, response: Dict, user_message: str) -> Dict:
        """Post-process AI response for Persian optimization"""
        
        if "text" in response and response["text"]:
            # Normalize Persian text
            response["text"] = persian_processor.normalize_text(response["text"])
            
            # Add appropriate emojis if missing
            text = response["text"]
            
            # Detect sentiment and add appropriate touches
            sentiment = persian_sentiment.analyze_sentiment(user_message)
            
            if sentiment["sentiment"] == "frustrated" and "متأسف" not in text:
                text = "متأسفم که این مشکل پیش آمده. " + text
            
            response["text"] = text
        
        # Add metadata
        response["metadata"] = {
            "processing_time": datetime.now().isoformat(),
            "language": "persian",
            "sentiment_detected": persian_sentiment.analyze_sentiment(user_message)
        }
        
        return response
    
    async def summarize_conversation(self, messages: List[Dict]) -> str:
        """Summarize conversation in Persian"""
        try:
            conversation_text = "\n".join([
                f"{'کاربر' if msg.get('role') == 'user' else 'دستیار'}: {msg.get('content', '')}"
                for msg in messages
            ])
            
            summary_prompt = f"""
لطفاً مکالمه زیر را در یک یا دو جمله خلاصه کنید:

{conversation_text}

خلاصه باید شامل:
- موضوع اصلی مکالمه
- مشکل یا درخواست کاربر
- راه‌حل ارائه شده (در صورت وجود)

خلاصه:"""

            response = self.model.generate_content(summary_prompt)
            
            if response.candidates and response.candidates[0].content.parts:
                summary = response.candidates[0].content.parts[0].text
                return persian_processor.normalize_text(summary)
            
            return "مکالمه عمومی درباره سرویس VPN"
            
        except Exception as e:
            logger.error(f"Error summarizing conversation: {e}")
            return "خلاصه مکالمه در دسترس نیست"


# Initialize Gemini client
gemini_client = GeminiClient()
