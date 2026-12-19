import os, subprocess, json
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

TOKEN = os.getenv("BOT_TOKEN")
videos = {}

def quality(size_mb, duration, w, h):
    bitrate = size_mb*8192/duration - 96
    bpp = bitrate*1000/(w*h*30)
    if bpp >= 0.15: return bitrate, "صافي وقريب من الأصلي ✅"
    if bpp >= 0.08: return bitrate, "جودة حلوة ومقبولة ✅"
    if bpp >= 0.04: return bitrate, "متوسط، فيه تشويش بسيط ⚠️"
    return bitrate, "مشوش جداً ❌"

async def start(update, context):
    await update.message.reply_text("أهلاً فيك 🤩\nارسل فيديو، وبفحصه لك فوراً قبل الضغط")

async def handle(update, context):
    msg = update.message
    v = msg.video
    # الفحص من بيانات تليجرام مباشرة، بدون تنزيل
    duration, w, h, size = v.duration, v.width, v.height, v.file_size
    videos[msg.from_user.id] = (v.file_id, duration, w, h)
    text = f"**معلومات الفيديو**\nالحجم: {size/1024/1024:.1f} ميجا\nالمدة: {int(duration//60)}:{int(duration%60):02d}\nالجودة: {w}x{h}\n\n**إذا ضغطناه:**\n"
    for s in [10,25,50]:
        _, q = quality(s, duration, w, h)
        text += f"- **{s} ميجا:** {q}\n"
    kb = [[InlineKeyboardButton("10 ميجا",callback_data="10"),
           InlineKeyboardButton("25 ميجا",callback_data="25"),
           InlineKeyboardButton("50 ميجا",callback_data="50")]]
    await msg.reply_text(text+"\nاختر الحجم:", parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))

async def compress(update, context):
    q = update.callback_query
    await q.answer()
    size_mb = int(q.data)
    file_id, duration, w, h = videos[q.from_user.id]
    bitrate, desc = quality(size_mb, duration, w, h)
    scale = "scale=-2:1080" if bitrate>=2500 else "scale=-2:720" if bitrate>=1200 else "scale=-2:480" if bitrate>=600 else "scale=-2:360"
    await q.edit_message_text(f"جاري تنزيل وضغط الفيديو لـ {size_mb} ميجا...\nالجودة المتوقعة: {desc}")
    path = f"in_{q.from_user.id}.mp4"
    f = await context.bot.get_file(file_id)
    await f.download_to_drive(path)
    out = f"out_{q.from_user.id}.mp4"
    subprocess.run(["ffmpeg","-y","-i",path,"-vf",scale,"-vcodec","libx264","-b:v",f"{int(bitrate)}k","-acodec","aac","-b:a","96k",out], check=True)
    await q.message.reply_video(video=open(out,"rb"), caption=f"تم الضغط لـ {size_mb} ميجا ✅\n{desc}")
    os.remove(path); os.remove(out)

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.VIDEO, handle))
app.add_handler(CallbackQueryHandler(compress))
app.run_polling()
