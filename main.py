import io
import pandas as pd
import google.generativeai as genai
from PIL import Image
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

TELEGRAM_TOKEN = "8965679567:AAHY450V3qRNsTX657wefwBx5EJmCmxv-jU"
GENAI_API_KEY = "AQ.Ab8RN6LBz1y" 

genai.configure(api_key=GENAI_API_KEY)
model = genai.GenerativeModel('gemini-1.5-flash')

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['state'] = 'AWAITING_NAME'
    context.user_data['user_sessions'] = {} 
    await update.message.reply_text("👋 بەخێربێیت!\n\n✍️ تکایە ناوی یەکەم کەس بنووسە بۆ ئەوەی دەست بە تۆمارکردنی وەسڵەکانی بکەین:")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    state = context.user_data.get('state')
    
    if text.lower() == 'done' and state != 'AWAITING_RATE':
        sessions = context.user_data.get('user_sessions', {})
        if not sessions:
            await update.message.reply_text("❌ هیچ داتایەک تۆمار نەکراوە بۆ ئەمڕۆ!")
            return
        context.user_data['state'] = 'AWAITING_RATE'
        await update.message.reply_text("🔢 تەواو! ئێستا تکایە ئەو نرخە (Rate) بنووسە کە دەتەوێت پارەکەی پێ دابەش بکەیت (بۆ نموونە بنووسە: 6.92):")
        return

    if state == 'AWAITING_RATE':
        try:
            clean_text = text.replace('÷', '').replace('/', '').strip()
            rate = float(clean_text)
            context.user_data['rate'] = rate
            await generate_final_report(update, context)
        except ValueError:
            await update.message.reply_text("⚠️ تکایە تەنها ژمارەی نرخەکە بە دروستی بنووسە (بۆ نموونە: 6.92):")
        return

    context.user_data['current_name'] = text
    if text not in context.user_data.get('user_sessions', {}):
        context.user_data.setdefault('user_sessions', {})[text] = {'receipts': []}
    
    context.user_data['state'] = 'AWAITING_PICS'
    await update.message.reply_text(f"✅ ناوەکە تۆمارکرا: **[{text}]**\n📥 ئێستا هەموو وێنەی وەسڵەکانی ئەم کەسە بنێرە.\n\n🔄 کاتێک وەسڵەکانی ئەم کەسەت تەواو بوو، ڕاستەوخۆ ناوی کەسی داهاتوو بنووسە. ئەگەر هەموو کەسەکانیشت تەواو کرد، بنووسە done.")

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get('state') != 'AWAITING_PICS':
        await update.message.reply_text("⚠️ تکایە سەرەتا ناوی کەسەکە بنووسە پاشان وێنەکە بنێرە.")
        return

    current_name = context.user_data.get('current_name')
    await update.message.reply_text(f"⏳ خەریکی خوێندنەوەی وەسڵەکەی [{current_name}] م...")

    photo_file = await update.message.photo[-1].get_file()
    photo_bytes = await photo_file.download_as_bytearray()
    img = Image.open(io.BytesIO(photo_bytes))

    prompt = "Extract the transaction amount (RMB). Return only the number."
    
    try:
        response = model.generate_content([prompt, img])
        amount = float(response.text.strip())
        context.user_data['user_sessions'][current_name]['receipts'].append(amount)
        count = len(context.user_data['user_sessions'][current_name]['receipts'])
        await update.message.reply_text(f"✅ وەسڵەکە تۆمارکرا:\n💰 بڕی پارە: {amount} RMB\n📊 کۆی وەسڵەکانی [{current_name}] تا ئێستا: {count} وەسڵ.")
    except:
        await update.message.reply_text("❌ نەمتوانی بڕی پارەکە لەم وێنەیەدا بخوێنمەوە. تکایە دووبارە بینێرەوە.")

async def generate_final_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    sessions = context.user_data.get('user_sessions', {})
    rate = context.user_data.get('rate', 1.0)
    
    report = f"📊 **ڕاپۆرتی کۆتایی (دابەشکردن بەپێی Rate: {rate})**\n ━━━━━━━━━━━━━━━━━━\n\n"
    grand_total_rmb = 0
    grand_total_converted = 0
    
    for name, data in sessions.items():
        total_rmb = sum(data['receipts'])
        count = len(data['receipts'])
        converted_amount = round(total_rmb / rate, 2)
        grand_total_rmb += total_rmb
        grand_total_converted += converted_amount
        
        report += f"👤 **ناو: {name}**\n   • 📦 ژمارەی وەسڵ: {count} دانە\n   • 🇨🇳 کۆی گشتی: {total_rmb} RMB\n   • 💵 دوای دابەشکردن: {converted_amount}\n ──────────────────\n"
    
    report += f"🌟 **کۆبەندی گشتی هەمووان:**\n   • 🔴 کۆی گشتی RMB: {round(grand_total_rmb, 2)} ¥\n   • 🟢 کۆی گشتی گۆڕدراو: {round(grand_total_converted, 2)}"
    await update.message.reply_text(report)
    context.user_data['state'] = 'AWAITING_NAME'
    context.user_data['user_sessions'] = {}

def main():
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.run_polling()

if __name__ == '__main__':
    main()
