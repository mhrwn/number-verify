import logging
import uuid
import socks
import socket
import re
from telegram import (
    Update,
    ReplyKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardRemove
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
    ConversationHandler
)
from config import Config

# تنظیم لاگ‌گیری
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=getattr(logging, Config.LOG_LEVEL)
)
logger = logging.getLogger(__name__)

# مراحل مکالمه
REQUEST_CONTACT = range(1)

# الگوی مشترک برای شناسایی لغو (فرمان یا متن دکمه)
CANCEL_PATTERN = r'^(?:/cancel|/cansel|لغو|Cancel|cancel)$'

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """دستور /start - خوش آمدگویی"""
    try:
        welcome_text = (
            "👋 به ربات تأیید شماره خوش آمدید!\n\n"
            "برای تأیید هویت خود از دستور /verify استفاده کنید."
        )
        await update.message.reply_text(welcome_text)
        logger.info(f"کاربر {update.message.from_user.id} دستور start را فراخوانی کرد")
    except Exception as e:
        logger.error(f"خطا در start_command: {e}")

async def verify_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """دستور /verify - شروع فرآیند تأیید شماره"""
    try:
        # ایجاد دکمه اشتراک‌گذاری شماره و دکمه لغو (بدون اسلش)
        contact_keyboard = KeyboardButton("📱 Share My Contact", request_contact=True)
        cancel_keyboard = KeyboardButton("لغو")
        custom_keyboard = [[contact_keyboard], [cancel_keyboard]]
        
        reply_markup = ReplyKeyboardMarkup(
            custom_keyboard,
            resize_keyboard=True,
            one_time_keyboard=True
        )
        
        await update.message.reply_text(
            "لطفاً برای تأیید هویت، شماره تلفن خود را به اشتراک بگذارید:",
            reply_markup=reply_markup
        )
        
        return REQUEST_CONTACT
        
    except Exception as e:
        logger.error(f"خطا در verify_command: {e}")
        await update.message.reply_text("❌ خطا در شروع فرآیند تأیید!")
        return ConversationHandler.END

# تابع کمکی برای تشخیص شماره ایرانی
def _is_iranian_number(phone_number: str) -> bool:
    """
    پذیرش فرمت‌های:
    +98xxxxxxxxxx
    0098xxxxxxxxxx
    0xxxxxxxxxx
    """
    if not phone_number:
        return False
    digits = re.sub(r'\D', '', phone_number)
    if digits.startswith('0098') and len(digits) == 14:
        return True
    if digits.startswith('98') and len(digits) == 12:
        return True
    if digits.startswith('0') and len(digits) == 11:
        return True
    return False

async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """پردازش شماره تماس ارسالی"""
    try:
        user = update.message.from_user
        contact = update.message.contact
        
        # بررسی اینکه شماره متعلق به خود کاربر است
        if contact.user_id != user.id:
            await update.message.reply_text(
                "❌ لطفاً فقط شماره خود را به اشتراک بگذارید!",
                reply_markup=ReplyKeyboardRemove()
            )
            return REQUEST_CONTACT
        
        phone_number = contact.phone_number

        # بررسی اینکه شماره متعلق به ایران باشد
        if not _is_iranian_number(phone_number):
            await update.message.reply_text(
                "⚠️ لطفاً یک شماره تلفن ایرانی ارسال کنید (مثال: +98912..., 0912...).",
                reply_markup=ReplyKeyboardRemove()
            )
            return REQUEST_CONTACT
        
        # تولید کد یکتا
        unique_code = str(uuid.uuid4())[:8].upper()
        
        # ارسال پیام تایید به کاربر
        await update.message.reply_text(
            f"✅ شماره شما با موفقیت تأیید شد!\n\n"
            f"📞 شماره: {phone_number}\n"
            f"🔢 کد پیگیری: {unique_code}",
            reply_markup=ReplyKeyboardRemove()
        )
        
        # ارسال اطلاعات به کانال/گروه
        channel_message = (
            f"📋 درخواست تأیید جدید:\n"
            f"👤 کاربر: {user.first_name} {user.last_name or ''}\n"
            f"🆔 آیدی: {user.id}\n"
            f"📞 شماره: {phone_number}\n"
            f"🔢 کد یکتا: {unique_code}\n"
            f"⏰ زمان: {update.message.date.strftime('%Y-%m-%d %H:%M:%S')}"
        )
        
        try:
            await context.bot.send_message(
                chat_id=Config.CHANNEL_ID,
                text=channel_message
            )
            logger.info(f"اطلاعات کاربر {user.id} به کانال {Config.CHANNEL_ID} ارسال شد")
        except Exception as e:
            logger.error(f"خطا در ارسال اطلاعات به کانال: {e}")
            await update.message.reply_text("⚠️ اطلاعات تأیید ثبت شد اما ارسال به گروه با خطا مواجه شد!")
        
        return ConversationHandler.END
        
    except Exception as e:
        logger.error(f"خطا در handle_contact: {e}")
        await update.message.reply_text(
            "❌ خطا در پردازش اطلاعات!",
            reply_markup=ReplyKeyboardRemove()
        )
        return ConversationHandler.END

async def handle_invalid_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """مدیریت ورودی‌های نامعتبر"""
    await update.message.reply_text(
        "❌ لطفاً فقط از دکمه «📱 Share My Contact» استفاده کنید!\n"
        "برای لغو عملیات از دستور /cancel استفاده کنید.",
        reply_markup=ReplyKeyboardRemove()
    )
    return REQUEST_CONTACT

async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """لغو فرآیند تأیید و بازگشت به صفحهٔ اصلی"""
    try:
        context.user_data.clear()
    except Exception:
        pass

    try:
        await update.message.reply_text(
            "❌ فرآیند تأیید لغو شد.\n\n"
            "👋 به ربات تأیید شماره خوش آمدید!\n\n"
            "برای تأیید هویت خود از دستور /verify استفاده کنید.",
            reply_markup=ReplyKeyboardRemove()
        )
    except Exception as e:
        logger.error(f"خطا در cancel_command: {e}")
    return ConversationHandler.END

async def post_init(application):
    """عملیات پس از راه‌اندازی ربات"""
    try:
        commands = [
            ("start", "شروع کار با ربات"),
            ("verify", "تأیید شماره تلفن"),
            ("cancel", "لغو عملیات جاری")
        ]
        await application.bot.set_my_commands(commands)
        logger.info("✅ منوی فرمان‌های ربات با موفقیت تنظیم شد!")
        
        # دریافت اطلاعات ربات
        bot_info = await application.bot.get_me()
        logger.info(f"🤖 ربات {bot_info.first_name} راه‌اندازی شد")
        logger.info(f"🔗 نام کاربری: @{bot_info.username}")
        
    except Exception as e:
        logger.error(f"❌ خطا در تنظیم منوی فرمان‌ها: {e}")

def main():
    """تابع اصلی راه‌اندازی ربات"""
    try:
        # اعتبارسنجی تنظیمات
        Config.validate()

        # پیکربندی پراکسی
        proxy_url = Config.PROXY_URL
        if proxy_url and proxy_url.startswith("socks5://"):
            proxy_url = proxy_url.replace("socks5://", "")
            host, port = proxy_url.split(":")
            socks.set_default_proxy(socks.SOCKS5, host, int(port))
            socket.socket = socks.socksocket
            logger.info(f"🔗 Proxy configured: {host}:{port}")

        # ساخت اپلیکیشن
        application = Application.builder()\
            .token(Config.BOT_TOKEN)\
            .post_init(post_init)\
            .build()

        # ثبت هندلرهای سراسری برای /cancel و /cansel قبل از conv_handler
        application.add_handler(CommandHandler("cancel", cancel_command))
        application.add_handler(CommandHandler("cansel", cancel_command))

        # ثبت هندلرهای مکالمه برای تأیید شماره
        conv_handler = ConversationHandler(
            entry_points=[CommandHandler('verify', verify_command)],
            states={
                REQUEST_CONTACT: [
                    MessageHandler(filters.CONTACT, handle_contact),
                    # هندلر مخصوص لغو (متن دکمه یا فرمان)
                    MessageHandler(filters.Regex(CANCEL_PATTERN), cancel_command),
                    # فقط متن‌های غیرفرمان و غیرِلغو را به handle_invalid_input ارسال کن
                    MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex(CANCEL_PATTERN), handle_invalid_input)
                ]
            },
            fallbacks=[CommandHandler('cancel', cancel_command), CommandHandler('cansel', cancel_command)],
            allow_reentry=True
        )

        # ثبت سایر هندلرها
        application.add_handler(CommandHandler("start", start_command))
        application.add_handler(conv_handler)

        # راه‌اندازی ربات
        logger.info("🚀 در حال راه‌اندازی ربات...")
        application.run_polling(
            drop_pending_updates=True,
            allowed_updates=Update.ALL_TYPES
        )

    except Exception as e:
        logger.error(f"❌ خطا در راه‌اندازی ربات: {e}")
        raise

if __name__ == "__main__":
    main()