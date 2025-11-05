import os
from dotenv import load_dotenv
import logging
from urllib.parse import urlparse

# بارگذاری متغیرهای محیطی از فایل .env
load_dotenv()

def _clean_env(val, default=None):
    """
    پاکسازی و نرمال‌سازی مقادیر محیطی.
    """
    if val is None:
        return default
    v = val.strip()
    if len(v) >= 2 and ((v[0] == v[-1]) and v[0] in ("'", '"')):
        v = v[1:-1]
    return v.strip()

def _fix_proxy_url(proxy_url):
    """
    اصلاح URL پروکسی برای سازگاری
    """
    if not proxy_url:
        return None
    
    if proxy_url.startswith('socks://'):
        proxy_url = proxy_url.replace('socks://', 'socks5://')
    
    try:
        parsed = urlparse(proxy_url)
        if parsed.scheme not in ['http', 'https', 'socks5', 'socks5h']:
            logging.warning(f"Scheme پروکسی پشتیبانی نمی‌شود: {parsed.scheme}")
            return None
        return proxy_url
    except Exception as e:
        logging.warning(f"خطا در بررسی URL پروکسی: {e}")
        return None

class Config:
    """کلاس تنظیمات مرکزی ربات تأیید شماره"""
    
    # تنظیمات ربات
    BOT_TOKEN = _clean_env(os.getenv('BOT_TOKEN'))
    
    # تنظیمات کانال
    CHANNEL_ID = _clean_env(os.getenv('CHANNEL_ID'))
    
    # تنظیمات برنامه
    PROXY_URL = _fix_proxy_url(_clean_env(os.getenv('PROXY_URL')))
    LOG_LEVEL = _clean_env(os.getenv('LOG_LEVEL', 'INFO')).upper()

    @classmethod
    def validate(cls):
        """
        اعتبارسنجی تنظیمات ضروری
        """
        required_settings = {
            'BOT_TOKEN': cls.BOT_TOKEN,
            'CHANNEL_ID': cls.CHANNEL_ID,
        }

        missing = [key for key, value in required_settings.items() if not value]
        if missing:
            raise ValueError(f"تنظیمات ضروری زیر یافت نشد: {', '.join(missing)}")

        # لاگ اطلاعات پروکسی
        if cls.PROXY_URL:
            logging.info(f"🔗 Proxy set: {cls.PROXY_URL}")
        else:
            logging.info("🔗 No proxy configured")

        return True