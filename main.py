import os
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, CallbackQuery
from telegram.ext import Application, CommandHandler, MessageHandler, filters, CallbackQueryHandler, ContextTypes
from yt_dlp import YoutubeDL

# --- Configuration ---
# IMPORTANT: Replace "YOUR_TELEGRAM_BOT_TOKEN" with your new, secret token from BotFather.
TELEGRAM_TOKEN = "8430588435:AAFtEgy_-A67Ovgr9ibOiB1DtDB6fs8gyoU" 

if TELEGRAM_TOKEN == "YOUR_TELEGRAM_BOT_TOKEN":
    print("Please replace 'YOUR_TELEGRAM_BOT_TOKEN' with your actual bot token.")
    exit()

# --- Logging Setup ---
# This will help you understand what the bot is doing and debug any issues.
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# --- Command Handlers ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Sends a welcome message when the /start command is issued."""
    user = update.effective_user
    await update.message.reply_html(
        rf"Hi {user.mention_html()}! Send me a YouTube link to get started.",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("How to use", callback_data='help')],
        ]),
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Sends a help message when the /help command is issued."""
    help_text = (
        "To download a YouTube video or audio, simply send me the YouTube URL.\n\n"
        "I will then ask you if you want to download the 'Audio' or 'Video'.\n\n"
        "Please be patient, as downloading and uploading can take some time, "
        "especially for larger files."
    )
    await update.message.reply_text(help_text)

# --- Message and Callback Handlers ---

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles incoming messages containing YouTube URLs."""
    message_text = update.message.text
    if "youtube.com/" in message_text or "youtu.be/" in message_text:
        context.user_data['url'] = message_text
        keyboard = [
            [
                InlineKeyboardButton("Audio", callback_data='download_audio'),
                InlineKeyboardButton("Video", callback_data='download_video'),
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text('Choose your download format:', reply_markup=reply_markup)
    else:
        await update.message.reply_text("Please send me a valid YouTube URL.")

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Parses the CallbackQuery and initiates the download or shows help."""
    query = update.callback_query
    await query.answer()

    choice = query.data

    if choice == 'help':
        help_text = (
            "To download a YouTube video or audio, simply send me the YouTube URL.\n\n"
            "I will then ask you if you want to download the 'Audio' or 'Video'.\n\n"
            "Please be patient, as downloading and uploading can take some time, "
            "especially for larger files."
        )
        await query.edit_message_text(text=help_text)
        return

    url = context.user_data.get('url')

    if not url:
        await query.edit_message_text(text="Something went wrong. Please send the URL again.")
        return

    await query.edit_message_text(text="Starting download... Please wait.")

    try:
        if choice == 'download_audio':
            await download_audio(query, context, url)
        elif choice == 'download_video':
            await download_video(query, context, url)

    except Exception as e:
        logger.error(f"An error occurred: {e}")
        await query.edit_message_text(text=f"An error occurred during download: {e}")


# --- Download Functions ---

async def download_audio(query: CallbackQuery, context: ContextTypes.DEFAULT_TYPE, url: str) -> None:
    """Downloads the audio from the given URL and sends it to the user."""
    ydl_opts = {
        'format': 'bestaudio/best',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
        'outtmpl': 'downloads/%(title)s.%(ext)s',
        'noplaylist': True,
    }
    with YoutubeDL(ydl_opts) as ydl:
        try:
            info_dict = ydl.extract_info(url, download=True)
            file_name = ydl.prepare_filename(info_dict).replace('.webm', '.mp3').replace('.m4a', '.mp3')
            
            await context.bot.send_chat_action(chat_id=query.message.chat_id, action='upload_audio')
            await query.edit_message_text(text=f"Uploading '{info_dict['title']}'...")
            
            with open(file_name, 'rb') as audio_file:
                await context.bot.send_audio(chat_id=query.message.chat_id, audio=audio_file, title=info_dict['title'])
            
            os.remove(file_name)
            await query.edit_message_text(text="Download complete!")

        except Exception as e:
            logger.error(f"Error downloading audio: {e}")
            await query.edit_message_text(text=f"Sorry, I couldn't download the audio. Error: {e}")

async def download_video(query: CallbackQuery, context: ContextTypes.DEFAULT_TYPE, url: str) -> None:
    """Downloads the video from the given URL and sends it to the user."""
    ydl_opts = {
        'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
        'outtmpl': 'downloads/%(title)s.%(ext)s',
        'noplaylist': True,
    }
    with YoutubeDL(ydl_opts) as ydl:
        try:
            info_dict = ydl.extract_info(url, download=True)
            file_name = ydl.prepare_filename(info_dict)
            
            await context.bot.send_chat_action(chat_id=query.message.chat_id, action='upload_video')
            await query.edit_message_text(text=f"Uploading '{info_dict['title']}'...")

            with open(file_name, 'rb') as video_file:
                await context.bot.send_video(chat_id=query.message.chat_id, video=video_file, supports_streaming=True)

            os.remove(file_name)
            await query.edit_message_text(text="Download complete!")

        except Exception as e:
            logger.error(f"Error downloading video: {e}")
            await query.edit_message_text(text=f"Sorry, I couldn't download the video. Error: {e}")


# --- Main Bot Setup ---

def main() -> None:
    """Start the bot."""
    if not os.path.exists('downloads'):
        os.makedirs('downloads')

    # Increase the timeout settings for handling larger files (5 minutes)
    application = (
        Application.builder()
        .token(TELEGRAM_TOKEN)
        .connect_timeout(300)
        .read_timeout(300)
        .write_timeout(300)
        .build()
    )

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CallbackQueryHandler(button))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    application.run_polling()

if __name__ == '__main__':
    main()

