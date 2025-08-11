"""
Persian Language Processing Utilities
ابزارهای پردازش زبان فارسی
"""

import re
import unicodedata
from typing import List, Dict, Optional, Tuple
from datetime import datetime
import jdatetime
import emoji

# Optional imports
try:
    import nltk
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    ADVANCED_NLP = True
except ImportError:
    ADVANCED_NLP = False

try:
    from loguru import logger
except ImportError:
    import logging
    logger = logging.getLogger(__name__)


class PersianTextProcessor:
    """Simplified Persian text processing"""
    
    def __init__(self):
        """Initialize the Persian text processor"""
        # Basic normalizations without hazm
        self.persian_digits = '۰۱۲۳۴۵۶۷۸۹'
        self.english_digits = '0123456789'
        self.arabic_digits = '٠١٢٣٤٥٦٧٨٩'
        
        # Character mappings
        self.char_mappings = {
            'ي': 'ی',  # Arabic ya to Persian ya
            'ك': 'ک',  # Arabic kaf to Persian kaf
            '٠': '۰', '١': '۱', '٢': '۲', '٣': '۳', '٤': '۴',
            '٥': '۵', '٦': '۶', '٧': '۷', '٨': '۸', '٩': '۹'
        }
        
        # Persian to English number mapping
        self.persian_to_english_nums = {
            '۰': '0', '۱': '1', '۲': '2', '۳': '3', '۴': '4',
            '۵': '5', '۶': '6', '۷': '7', '۸': '8', '۹': '9'
        }
        
        # Download NLTK data if available
        if ADVANCED_NLP:
            try:
                nltk.download('punkt', quiet=True)
                nltk.download('stopwords', quiet=True)
            except:
                pass
    
    def normalize_text(self, text: str) -> str:
        """Basic Persian text normalization"""
        if not text:
            return ""
        
        try:
            # Custom character mappings
            for old_char, new_char in self.char_mappings.items():
                text = text.replace(old_char, new_char)
            
            # Remove extra whitespaces
            text = re.sub(r'\s+', ' ', text.strip())
            
            return text
            
        except Exception as e:
            logger.error(f"Text normalization error: {e}")
            return text
    
    def process_text(self, text: str) -> str:
        """Main text processing method"""
        return self.normalize_text(text)
    
    def extract_persian_words(self, text: str) -> List[str]:
        """Extract Persian words from text"""
        if not text:
            return []
        
        # Simple word extraction using regex
        persian_pattern = r'[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]+'
        words = re.findall(persian_pattern, text)
        return [word.strip() for word in words if len(word.strip()) > 1]



class PersianProcessor:
    """Main Persian processing class for compatibility"""
    
    def __init__(self):
        self.text_processor = PersianTextProcessor()
    
    def process_text(self, text: str) -> str:
        """Process Persian text"""
        return self.text_processor.process_text(text)
    
    def normalize_text(self, text: str) -> str:
        """Normalize Persian text"""
        return self.text_processor.normalize_text(text)
    
    def extract_words(self, text: str) -> List[str]:
        """Extract words from text"""
        return self.text_processor.extract_persian_words(text)
    
    def get_persian_date(self) -> str:
        """Get current Persian date"""
        try:
            return jdatetime.datetime.now().strftime("%Y/%m/%d")
        except Exception:
            return datetime.now().strftime("%Y/%m/%d")
            
            return text
            
        except Exception as e:
            logger.error(f"Error normalizing Persian text: {e}")
            return text
    
    def _fix_common_mistakes(self, text: str) -> str:
        """Fix common Persian typing mistakes"""
        fixes = {
            'می شود': 'می‌شود',
            'نمی توانم': 'نمی‌توانم',
            'می کنم': 'می‌کنم',
            'می خواهم': 'می‌خواهم',
            'در باره': 'درباره',
            'به علت': 'به‌علت'
        }
        
        for wrong, correct in fixes.items():
            text = text.replace(wrong, correct)
        
        return text
    
    def extract_persian_keywords(self, text: str) -> List[str]:
        """Extract meaningful Persian keywords from text"""
        normalized_text = self.normalize_text(text)
        words = self.word_tokenizer.tokenize(normalized_text)
        
        # Filter out stop words and short words
        keywords = []
        stop_words = {'و', 'به', 'از', 'در', 'که', 'با', 'را', 'این', 'آن', 'یک', 'هم', 'تا'}
        
        for word in words:
            if len(word) > 2 and word not in stop_words:
                keywords.append(word)
        
        return keywords
    

    def _clean_for_detection(self, text: str) -> str:
        """Clean text for language detection"""
        # Remove emojis
        text = emoji.demojize(text)
        # Remove numbers and special characters
        text = re.sub(r'[0-9۰-۹٠-٩\W]', ' ', text)
        return text.strip()
    
    def convert_numbers_to_english(self, text: str) -> str:
        """Convert Persian/Arabic numbers to English"""
        for persian, english in self.persian_to_english_nums.items():
            text = text.replace(persian, english)
        return text
    
    def extract_vpn_terms(self, text: str) -> Dict[str, List[str]]:
        """Extract VPN-related terms from Persian text"""
        normalized_text = self.normalize_text(text.lower())
        
        # Simple VPN terms dictionary
        vpn_terms = {
            "connection": ["اتصال", "کانکشن", "وصل", "ارتباط"],
            "speed": ["سرعت", "اسپید", "تند", "آهسته", "کند"],
            "server": ["سرور", "سرو", "ماشین"],
            "problem": ["مشکل", "ایراد", "خرابی", "باگ"]
        }
        
        found_terms = {}
        for category, terms in vpn_terms.items():
            found = []
            for term in terms:
                if term in normalized_text:
                    found.append(term)
            if found:
                found_terms[category] = found
        
        return found_terms


class PersianDateTimeProcessor:
    """Handle Persian calendar and time formatting"""
    
    def __init__(self):
        self.persian_months = [
            "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
            "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"
        ]
        self.persian_weekdays = [
            "شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنج‌شنبه", "جمعه"
        ]
    
    def to_persian_date(self, date: datetime) -> str:
        """Convert datetime to Persian calendar string"""
        try:
            persian_date = jdatetime.datetime.fromgregorian(datetime=date)
            return f"{persian_date.year}/{persian_date.month:02d}/{persian_date.day:02d}"
        except Exception as e:
            logger.error(f"Error converting to Persian date: {e}")
            return date.strftime("%Y/%m/%d")
    
    def to_persian_datetime(self, dt: datetime) -> str:
        """Convert datetime to Persian datetime string"""
        try:
            persian_dt = jdatetime.datetime.fromgregorian(datetime=dt)
            month_name = self.persian_months[persian_dt.month - 1]
            weekday_name = self.persian_weekdays[persian_dt.weekday()]
            
            return f"{weekday_name}، {persian_dt.day} {month_name} {persian_dt.year}"
        except Exception as e:
            logger.error(f"Error converting to Persian datetime: {e}")
            return dt.strftime("%A, %B %d, %Y")
    
    def get_persian_greeting(self, dt: datetime = None) -> str:
        """Get appropriate Persian greeting based on time"""
        if dt is None:
            dt = datetime.now()
        
        hour = dt.hour
        
        if 5 <= hour < 12:
            return "صبح بخیر"
        elif 12 <= hour < 17:
            return "ظهر بخیر"
        elif 17 <= hour < 20:
            return "عصر بخیر"
        else:
            return "شب بخیر"
    
    def is_persian_weekend(self, dt: datetime = None) -> bool:
        """Check if it's Persian weekend (Thursday evening - Friday)"""
        if dt is None:
            dt = datetime.now()
        
        # Thursday after 6 PM or Friday
        if dt.weekday() == 3 and dt.hour >= 18:  # Thursday
            return True
        elif dt.weekday() == 4:  # Friday
            return True
        
        return False


class PersianSentimentAnalyzer:
    """Analyze sentiment in Persian text"""
    
    def __init__(self):
        # Simple Persian sentiment words
        self.positive_words = {
            'خوب', 'عالی', 'فوق‌العاده', 'سریع', 'مناسب', 'راضی', 'ممنون', 'متشکر',
            'دوست دارم', 'خوشحالم', 'راحت', 'آسان', 'بهترین', 'پرسرعت'
        }
        
        self.negative_words = {
            'بد', 'ضعیف', 'کند', 'مشکل', 'خراب', 'ناراحت', 'عصبانی', 'کلافه',
            'نمی‌تونم', 'نمیشه', 'قطع', 'آهسته', 'پایین', 'افتضاح', 'بیخود'
        }
        
        self.frustration_indicators = {
            'دیگه', 'واقعا', 'خسته شدم', 'چرا', 'همش', 'باز', 'دوباره', 'هنوز'
        }
    
    def analyze_sentiment(self, text: str) -> Dict[str, any]:
        """Analyze sentiment of Persian text"""
        normalized_text = PersianTextProcessor().normalize_text(text.lower())
        
        positive_count = sum(1 for word in self.positive_words if word in normalized_text)
        negative_count = sum(1 for word in self.negative_words if word in normalized_text)
        frustration_count = sum(1 for phrase in self.frustration_indicators if phrase in normalized_text)
        
        # Determine overall sentiment
        if frustration_count > 0 or negative_count > positive_count + 1:
            sentiment = "frustrated" if frustration_count > 0 else "negative"
        elif positive_count > negative_count:
            sentiment = "positive"
        else:
            sentiment = "neutral"
        
        return {
            "sentiment": sentiment,
            "positive_score": positive_count,
            "negative_score": negative_count,
            "frustration_score": frustration_count,
            "confidence": min(abs(positive_count - negative_count) / max(positive_count + negative_count, 1), 1.0)
        }


class PersianIntentRecognizer:
    """Recognize user intent from Persian text"""
    
    def __init__(self):
        self.intent_patterns = {
            "connection_problem": [
                r"وصل نم[ی‌]?شه", r"اتصال.*ندارم", r"کانکت نم[ی‌]?کنه",
                r"متصل نم[ی‌]?شم", r"قطع م[ی‌]?شه", r"ارتباط.*برقرار نم[ی‌]?شه"
            ],
            "speed_issue": [
                r"سرعت.*کم", r"آهسته", r"کند", r"لگ.*داره", r"پینگ.*بالا",
                r"سریع.*نیست", r"اسپید.*پایین"
            ],
            "server_change": [
                r"سرور.*عوض", r"سرور.*تغییر", r"سرور.*دیگه", r"لوکیشن.*عوض",
                r"کشور.*عوض"
            ],
            "subscription_renewal": [
                r"تمدید", r"تجدید", r"خرید.*مجدد", r"اشتراک.*تموم",
                r"پلن.*تموم", r"انقضا"
            ],
            "human_assistance": [
                r"آدم.*صحبت", r"انسان.*صحبت", r"پشتیبان.*انسانی", r"شخص.*واقعی",
                r"مدیر", r"سوپرایزر", r"مسئول"
            ],
            "setup_help": [
                r"نصب", r"تنظیم", r"راه.*اندازی", r"کانفیگ", r"ست.*آپ",
                r"راهنمایی.*نصب"
            ],
            "billing_question": [
                r"قیمت", r"هزینه", r"پول", r"پرداخت", r"فاکتور", r"صورتحساب"
            ]
        }
    
    def recognize_intent(self, text: str) -> Tuple[str, float]:
        """Recognize primary intent from Persian text"""
        normalized_text = PersianTextProcessor().normalize_text(text.lower())
        
        intent_scores = {}
        
        for intent, patterns in self.intent_patterns.items():
            score = 0
            for pattern in patterns:
                matches = len(re.findall(pattern, normalized_text))
                score += matches
            
            if score > 0:
                intent_scores[intent] = score
        
        if not intent_scores:
            return "general_inquiry", 0.5
        
        # Get intent with highest score
        primary_intent = max(intent_scores, key=intent_scores.get)
        confidence = min(intent_scores[primary_intent] / len(self.intent_patterns[primary_intent]), 1.0)
        
        return primary_intent, confidence


# Initialize processors
persian_processor = PersianTextProcessor()
persian_datetime = PersianDateTimeProcessor()
persian_sentiment = PersianSentimentAnalyzer()
persian_intent = PersianIntentRecognizer()
