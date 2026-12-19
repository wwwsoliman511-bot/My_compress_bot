import os, subprocess, math
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, filters

TOKEN = os.getenv("BOT_TOKEN")
videos = {}

def best_size(duration, w, h, orig_mb):
    # أصغر Bitrate يعطي صورة سليمة بدون تشويش
    bitrate = 0.06 * w * h * 30 / 1000  # kbps
    size = (bitrate + 96) * duration / 8192  # MB
    # مستحيل نقترح أكبر من الأصلي، أقصى شي 70% منه
    size = min(size, orig_mb * 0.7)
    return max(3, math.ceil(size))

def quality(size_mb, duration, w, h):
    bitrate = size_mb*8192/duration - 96
    bpp = bitrate*1000/(w*h*30)
    if bpp >= 0.12: return bitrate, "صافي وقريب من الأصلي ✅"
    if bpp >= 0.055: return bitrate, "سليم غير مشوش ✅"
    if bpp >= 0.03: return bitrate, "متوسط، فيه تشويش بسيط ⚠️"
    return bitrate, "مشوش جداً ❌"

async def start(update, context):
    await update.message.reply_text("أهلاً فيك 🤩\nارسل فيديو، وبحسب لك أصغر حجم سليم وأسألك قبل الضغط")

async def handle(update, context):
    msg = update.message
    v = msg.video
    duration, w, h, size = v.duration, v.width, v.height, v.file_size
    orig_mb = size / 1024 / 1024
    best = best_size(duration, w, h, orig_mb)
    smaller = max(3, round(best * 0.6))
    higher = min(round(orig_mb * 0.9), round(best * 1.6))
    videos[msg.from_user.id] = (v.file_id, duration, w, h)

    _, q_best = quality(best, duration, w, h)
    _, q_small = quality(smaller, duration, w, h)

    text = (f"**معلومات الفيديو**\nالحجم: {orig_mb:.1f} ميجا\n"
            f"المدة: {int(duration//60)}:{int(duration%60):02d}\nالجودة: {w}x{h}\n\n"
            f"**أصغر حجم سليم مناسب: {best} ميجا** ✅\n"
            f"أقل من كذا بيبدأ يتشوش.\n\n"
            f"- {smaller} ميجا: {q_small}\n"
            f"- **{best} ميجا: {q_best} (المناسب)**\n"
            f"- {higher} ميجا: جودة أعلى\n\n"
            f"أضغطه لك لـ {best} ميجا؟")
    kb = [[InlineKeyboardButton(f"نعم، اضغط لـ {best} ميجا ✅", callback_data=str(best))],
          [InlineKeyboardButton(f"أصغر {smaller} ميجا", callback_data=str(smaller)),
           InlineKeyboardButton(f"جودة أعلى {higher} ميجا", callback_data=str(higher))],
          [InlineKeyboardButton("إلغاء ❌", callback_data="0")]]
    await msg.reply_text(text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))

async def compress(update, context):
    q = update.callback_query
    await q.answer()
    size_mb = int(q.data)
    if size_mb == 0:
        await q.edit_message_text("تم الإلغاء، ما ضغطت شي 👍")
        return
    file_id, duration, w, h = videos[q.from_user.id]
    bitrate, desc = quality(size_mb, duration, w, h)
    scale = "scale=-2:1080" if bitrate >= 2500 else "scale=-2:720" if bitrate >= 1200 else "scale=-2:480" if bitrate >= 600 else "scale=-2:360"
    await q.edit_message_text(f"جاري الضغط لـ {size_mb} ميجا...\nالجودة المتوقعة: {desc}")
    path = f"in_{q.from_user.id}.mp4"
    f = await context.bot.get_file(file_id)
    await f.download_to_drive(path)
    out = f"out_{q.from_user.id}.mp4"
    subprocess.run(["ffmpeg", "-y", "-i", path, "-vf", scale, "-vcodec", "libx264", "-b:v", f"{int(bitrate)}k", "-acodec", "aac", "-b:a", "96k", out], check=True)
    await q.message.reply_video(video=open(out, "rb"), caption=f"تم الضغط لـ {size_mb} ميجا ✅\n{desc}")
    os.remove(path)
    os.remove(out)

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.VIDEO, handle))
app.add_handler(CallbackQueryHandler(compress))
app.run_polling()
