import os, subprocess, math, zipfile
from PIL import Image
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, filters

TOKEN = os.getenv("BOT_TOKEN")
items = {}

def target_height(duration, h, orig_mb):
    orig_bitrate = orig_mb * 8192 / duration  # kbps
    if orig_bitrate < 1500: return min(h, 480)   # أصلي مضغوط، لا نكبره
    if duration <= 60: return min(h, 1080)       # قصير، خله فخم
    return min(h, 720)                           # طويل، 720 أوضح مقابل الحجم

def best_video(duration, w, h, orig_mb):
    th = target_height(duration, h, orig_mb)
    tw = int(w * th / h)
    bitrate = 0.07 * tw * th * 30 / 1000
    size = (bitrate + 96) * duration / 8192
    return max(3, math.ceil(min(size, orig_mb * 0.65))), th

def quality(size_mb, duration, w, h):
    bitrate = size_mb*8192/duration - 96
    bpp = bitrate*1000/(w*h*30)
    if bpp >= 0.06: return bitrate, "سليم وواضح ✅"
    if bpp >= 0.035: return bitrate, "تشويش بسيط ⚠️"
    return bitrate, "مشوش ❌"

async def start(update, context):
    await update.message.reply_text("أهلاً فيك 🤩\nارسل فيديو أو صورة أو ملف، وبحسب لك أصغر حجم سليم وأسألك قبل الضغط")

async def ask(msg, text, best, smaller, higher, kind):
    kb = [[InlineKeyboardButton(f"نعم، اضغط لـ {best} ✅", callback_data=f"{kind}:{best}")],
          [InlineKeyboardButton(f"أصغر {smaller}", callback_data=f"{kind}:{smaller}"),
           InlineKeyboardButton(f"جودة أعلى {higher}", callback_data=f"{kind}:{higher}")],
          [InlineKeyboardButton("إلغاء ❌", callback_data="x:0")]]
    await msg.reply_text(text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))

async def handle_video(update, context):
    msg, v = update.message, update.message.video
    orig = v.file_size/1024/1024
    best, th = best_video(v.duration, v.width, v.height, orig)
    items[msg.from_user.id] = ("video", v.file_id, v.duration, v.width, v.height, th)
    text = (f"**فيديو**\nالحجم: {orig:.1f} ميجا\nالمدة: {v.duration//60}:{v.duration%60:02d}\n"
            f"الجودة: {v.width}x{v.height} ← بنضغطه {th}p\n\n"
            f"**أصغر حجم سليم وواضح: {best} ميجا** ✅\nأضغطه لك؟")
    await ask(msg, text, best, max(3,round(best*.6)), min(round(orig*.85),round(best*1.5)), "v")

async def handle_photo(update, context):
    msg, p = update.message, update.message.photo[-1]
    orig = p.file_size/1024/1024
    best = max(1, round(orig*0.4))
    items[msg.from_user.id] = ("photo", p.file_id)
    text = f"**صورة**\nالحجم: {orig:.2f} ميجا\nالأبعاد: {p.width}x{p.height}\n\n**أصغر حجم سليم: {best} ميجا** ✅\nأضغطها لك؟"
    await ask(msg, text, best, max(1,round(best*.6)), round(best*1.8), "p")

async def handle_doc(update, context):
    msg, d = update.message, update.message.document
    orig = d.file_size/1024/1024
    items[msg.from_user.id] = ("doc", d.file_id, d.file_name or "file")
    best = max(1, round(orig*0.8))
    text = f"**ملف:** {d.file_name}\nالحجم: {orig:.1f} ميجا\n\nبضغطه ZIP، المتوقع **{best} ميجا** تقريباً\nأضغطه لك؟"
    await ask(msg, text, best, best, best, "d")

async def compress(update, context):
    q = update.callback_query
    await q.answer()
    kind, size_mb = q.data.split(":")
    size_mb = int(size_mb)
    if kind == "x":
        await q.edit_message_text("تم الإلغاء 👍"); return
    data = items[q.from_user.id]
    await q.edit_message_text("جاري الضغط بأفضل جودة، بياخذ وقت شوية...")
    f = await context.bot.get_file(data[1])
    path = f"in_{q.from_user.id}"
    await f.download_to_drive(path)

    if kind == "v":
        _, _, duration, w, h, th = data
        tw = int(w * th / h)
        bitrate, desc = quality(size_mb, duration, tw, th)
        out = path + ".mp4"
        common = ["ffmpeg","-y","-i",path,"-vf",f"scale=-2:{th}","-vcodec","libx264",
                  "-preset","medium","-profile:v","high","-b:v",f"{int(bitrate)}k"]
        subprocess.run(common + ["-pass","1","-an","-f","null","/dev/null"], check=True)
        subprocess.run(common + ["-pass","2","-acodec","aac","-b:a","96k",out], check=True)
        await q.message.reply_video(video=open(out,"rb"), caption=f"تم الضغط لـ {size_mb} ميجا ✅ {desc}")
    elif kind == "p":
        out = path + ".jpg"
        im = Image.open(path).convert("RGB")
        im.thumbnail((1920,1920))
        im.save(out, "JPEG", quality=85, optimize=True, progressive=True)
        await q.message.reply_photo(photo=open(out,"rb"), caption="تم ضغط الصورة ✅ واضحة")
    else:
        out = path + ".zip"
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(path, arcname=data[2])
        await q.message.reply_document(document=open(out,"rb"), caption="تم ضغط الملف ✅")
    os.remove(path); os.remove(out)

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.VIDEO, handle_video))
app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
app.add_handler(MessageHandler(filters.Document.ALL, handle_doc))
app.add_handler(CallbackQueryHandler(compress))
app.run_polling()
