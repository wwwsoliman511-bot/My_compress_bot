import os, subprocess, json
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

TOKEN = os.getenv("BOT_TOKEN")
videos = {}

def probe(path):
    out = subprocess.check_output(["ffprobe","-v","quiet","-print_format","json","-show_format","-show_streams",path])
    d = json.loads(out)
    v = next(s for s in d["streams"] if s["codec_type"]=="video")
    return float(d["format"]["duration"]), int(v["width"]), int(v["height"]), int(d["format"]["size"])

def quality(size_mb, duration, w, h):
    bitrate = size_mb*8192/duration - 96  # kbps
    bpp = bitrate*1000/(w*h*30)
    if bpp >= 0.15: return bitrate, "صافي وقريب من الأصلي ✅"
    if bpp >= 0.08: return bitrate, "جودة حلوة ومقبولة ✅"
    if bpp >= 0.04: return bitrate, "متوسط، فيه تشويش بسيط ⚠️"
    return bitrate, "مشوش جداً ❌"

async def start(update, context):
    await update.message.reply_text("أهلاً فيك 🤩\nارسل فيديو، وبفحصه لك قبل الضغط وأقولك أفضل حجم")

async def handle(update, context):
    msg = update.message
    video = msg.video or msg.document
    status = await msg.reply_text("جاري فحص الفيديو...")
    f = await video.get_file()
    path = f"in_{msg.from_user.id}.mp4"
    await f.download_to_drive(path)
    duration, w, h, size = probe(path)
    videos[msg.from_user.id] = (path, duration, w, h)
    text = f"**معلومات الفيديو**\nالحجم: {size/1024/1024:.1f} ميجا\nالمدة: {int(duration//60)}:{int(duration%60):02d}\nالجودة: {w}x{h}\n\n**إذا ضغطناه:**\n"
    for s in [10,25,50]:
        _, q = quality(s, duration, w, h)
        text += f"- **{s} ميجا:** {q}\n"
    kb = [[InlineKeyboardButton("10 ميجا",callback_data="10"),
           InlineKeyboardButton("25 ميجا",callback_data="25"),
           InlineKeyboardButton("50 ميجا",callback_data="50")]]
    await status.edit_text(text+"\nاختر الحجم:", parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))

async def compress(update, context):
    q = update.callback_query
    await q.answer()
    size_mb = int(q.data)
    path, duration, w, h = videos[q.from_user.id]
    bitrate, desc = quality(size_mb, duration, w, h)
    # تصغير الأبعاد إذا الحجم صغير عشان ما يتشوش أكثر
    scale = "scale=-2:1080" if bitrate>=2500 else "scale=-2:720" if bitrate>=1200 else "scale=-2:480" if bitrate>=600 else "scale=-2:360"
    await q.edit_message_text(f"جاري الضغط لـ {size_mb} ميجا...\nالجودة المتوقعة: {desc}")
    out = f"out_{q.from_user.id}.mp4"
    subprocess.run(["ffmpeg","-y","-i",path,"-vf",scale,"-vcodec","libx264","-b:v",f"{int(bitrate)}k","-acodec","aac","-b:a","96k",out], check=True)
    await q.message.reply_video(video=open(out,"rb"), caption=f"تم الضغط لـ {size_mb} ميجا ✅\n{desc}")
    os.remove(path); os.remove(out)

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.VIDEO | filters.Document.VIDEO, handle))
app.add_handler(CallbackQueryHandler(compress))
app.run_polling()
