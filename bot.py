import os
import subprocess
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, ContextTypes, filters

TOKEN = os.environ.get("BOT_TOKEN")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("أهلاً فيك في بوت ضاغط فيديو 🤖\nأرسل لي أي فيديو، وبضغطه لك لـ 10 ميجا وبرجعه لك.")

async def compress_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = await update.message.reply_text("وصلني الفيديو، جاري الضغط لـ 10 ميجا... ⏳")
    try:
        file = await update.message.video.get_file()
        input_path = "input.mp4"
        output_path = "output.mp4"
        await file.download_to_drive(input_path)

        # نضغط الفيديو لـ 10 ميجا تقريباً
        # نحسب البت ريت حسب مدة الفيديو
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", input_path], capture_output=True, text=True)
        duration = float(probe.stdout.strip() or 60)
        # 10 ميجا = 80 ميجابت، نخصم الصوت
        target_bitrate = int((80 * 1000) / duration) - 128
        if target_bitrate < 300:
            target_bitrate = 300

        cmd = [
            "ffmpeg", "-y", "-i", input_path,
            "-c:v", "libx264", "-b:v", f"{target_bitrate}k",
            "-vf", "scale=-2:480",
            "-c:a", "aac", "-b:a", "128k",
            output_path
        ]
        subprocess.run(cmd, capture_output=True)

        await update.message.reply_video(video=open(output_path, "rb"), caption="تم ✅ صغرت لك الفيديو لـ 10 ميجا")
        await msg.delete()
        os.remove(input_path)
        if os.path.exists(output_path):
            os.remove(output_path)
    except Exception as e:
        await msg.edit_text(f"صار خطأ: {e}")

if __name__ == "__main__":
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.VIDEO, compress_video))
    app.run_polling()
