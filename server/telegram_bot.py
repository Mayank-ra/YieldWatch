import os
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from datetime import datetime
import aiohttp
import json

class DeFiTelegramBot:
    def __init__(self, db_session_factory):
        self.session_factory = db_session_factory
        self.bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
        self.api_url = "http://localhost:8000"
        self.application = None
        
    def is_enabled(self):
        return bool(self.bot_token)
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command"""
        user = update.effective_user
        chat_id = update.effective_chat.id
        
        # Register user
        async with aiohttp.ClientSession() as session:
            try:
                payload = {
                    "telegram_user_id": str(user.id),
                    "telegram_chat_id": str(chat_id),
                    "telegram_username": user.username or user.first_name
                }
                async with session.post(f"{self.api_url}/api/telegram/register", json=payload) as resp:
                    result = await resp.json()
                    
                    welcome_text = f"""
🤖 Welcome to DeFi Trigger Bot, {user.first_name}!

I monitor DeFi opportunities and risks 24/7 and send you alerts when:
🟢 High-yield opportunities appear (APY > 10%)
🔴 Liquidation risks are detected
⚠️ Pool health issues arise

You'll receive notifications with voting buttons to decide on actions as a community.

Use /triggers to see active alerts
Use /help for more commands
"""
                    await update.message.reply_text(welcome_text)
            except Exception as e:
                print(f"[Telegram Bot] Error registering user: {e}")
                await update.message.reply_text("Welcome! Unable to register right now, but you can still use the bot.")
    
    async def triggers_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /triggers command - show active triggers"""
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(f"{self.api_url}/api/triggers") as resp:
                    triggers = await resp.json()
                    
                    active_triggers = [t for t in triggers if t['status'] == 'ACTIVE']
                    
                    if not active_triggers:
                        await update.message.reply_text("No active triggers right now. I'll notify you when new opportunities arise!")
                        return
                    
                    response = f"📊 *Active Triggers ({len(active_triggers)})*\n\n"
                    
                    for trigger in active_triggers[:5]:
                        emoji = "🟢" if trigger['type'] == 'OPPORTUNITY' else "🔴" if trigger['type'] == 'RISK' else "⚠️"
                        response += f"{emoji} *{trigger['title']}*\n"
                        response += f"📝 {trigger['description'][:100]}...\n"
                        response += f"🗳 Votes: {trigger['totalVotes']}\n\n"
                    
                    await update.message.reply_text(response, parse_mode='Markdown')
                    
            except Exception as e:
                print(f"[Telegram Bot] Error fetching triggers: {e}")
                await update.message.reply_text("Unable to fetch triggers right now. Please try again later.")
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command"""
        help_text = """
🤖 *DeFi Trigger Bot Commands*

/start - Register and get started
/triggers - View active triggers
/help - Show this help message

📊 *How Voting Works:*
When I detect a DeFi opportunity or risk, I'll send you a message with voting buttons. Click your choice to vote!

Votes are aggregated in real-time and visible on the web dashboard.
"""
        await update.message.reply_text(help_text, parse_mode='Markdown')
    
    async def handle_vote(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle inline keyboard button clicks (votes)"""
        query = update.callback_query
        
        # Parse callback data: "vote_<trigger_id>_<action_id>"
        callback_data = query.data
        parts = callback_data.split('_', 2)  # Split only on first 2 underscores
        
        if len(parts) != 3 or parts[0] != 'vote':
            await query.answer("Invalid vote data", show_alert=True)
            return
        
        trigger_id = parts[1]
        action_id = parts[2]  # This can now contain underscores
        user_id = str(query.from_user.id)
        
        # Submit vote via API
        async with aiohttp.ClientSession() as session:
            try:
                payload = {
                    "triggerId": trigger_id,
                    "userId": user_id,
                    "choiceId": action_id,
                    "weight": 1
                }
                async with session.post(f"{self.api_url}/api/webhook/vote", json=payload) as resp:
                    if resp.status == 200:
                        await query.answer("✅ Vote recorded! Check the dashboard for live results.", show_alert=False)
                    else:
                        result = await resp.json()
                        error_msg = result.get('detail', 'Unknown error')
                        if 'already voted' in error_msg.lower():
                            await query.answer("⚠️ You've already voted on this trigger.", show_alert=True)
                        else:
                            await query.answer(f"❌ Vote failed: {error_msg}", show_alert=True)
            except Exception as e:
                print(f"[Telegram Bot] Error submitting vote: {e}")
                await query.answer("❌ Unable to submit vote. Please try again.", show_alert=True)
    
    async def send_trigger_notification(self, trigger_id: str, trigger_type: str, title: str, 
                                       description: str, actions: list, apy: float = None, 
                                       tvl: float = None, project: str = None, risk_premium: float = None,
                                       benchmark_rate: float = None, benchmark_key: str = None):
        """Send a trigger notification to all registered users with enhanced risk premium context"""
        if not self.is_enabled() or not self.application:
            print("[Telegram Bot] Bot not enabled or not initialized")
            return
        
        from main import UserDB
        db = next(iter([self.session_factory()]))
        
        try:
            users = db.query(UserDB).all()
            
            emoji = "🟢" if trigger_type == 'OPPORTUNITY' else "🔴" if trigger_type == 'RISK' else "⚠️"
            
            message = f"{emoji} *{title}*\n\n"
            message += f"📝 {description}\n\n"
            
            # Enhanced display with risk premium context
            if apy:
                message += f"💰 APY: {apy:.2f}%\n"
            if benchmark_rate and benchmark_key:
                message += f"🏦 Risk-Free Rate: {benchmark_rate:.2f}% ({benchmark_key})\n"
            if risk_premium and risk_premium > 0:
                message += f"✨ *Risk Premium: +{risk_premium:.2f}%*\n"
                message += f"_(You earn {risk_premium:.2f}% extra for taking on smart contract risk)_\n"
            if tvl:
                message += f"💎 TVL: ${tvl:,.0f}\n"
            if project:
                message += f"🏛 Project: {project}\n"
            
            message += f"\n🗳 *Vote on Action:*"
            
            # Create inline keyboard with voting buttons
            keyboard = []
            for action in actions[:3]:  # Limit to 3 actions for Telegram
                button = InlineKeyboardButton(
                    text=f"{action['description'][:30]}",
                    callback_data=f"vote_{trigger_id}_{action['id']}"
                )
                keyboard.append([button])
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            # Send to all registered users
            sent_count = 0
            for user in users:
                try:
                    await self.application.bot.send_message(
                        chat_id=user.telegram_chat_id,
                        text=message,
                        parse_mode='Markdown',
                        reply_markup=reply_markup
                    )
                    sent_count += 1
                except Exception as e:
                    print(f"[Telegram Bot] Failed to send to user {user.telegram_user_id}: {e}")
            
            print(f"[Telegram Bot] Sent notification to {sent_count}/{len(users)} users")
            
        except Exception as e:
            print(f"[Telegram Bot] Error sending notification: {e}")
        finally:
            db.close()
    
    async def send_message(self, message: str):
        """Send a simple text message to all registered users"""
        if not self.is_enabled() or not hasattr(self, 'application'):
            print("[Telegram Bot] Bot not enabled or not started yet")
            return
        
        from main import UserDB
        db = self.session_factory()
        
        try:
            users = db.query(UserDB).all()
            if not users:
                print("[Telegram Bot] No registered users to notify")
                return
            
            sent_count = 0
            for user in users:
                try:
                    await self.application.bot.send_message(
                        chat_id=user.telegram_chat_id,
                        text=message,
                        parse_mode='Markdown'
                    )
                    sent_count += 1
                except Exception as e:
                    print(f"[Telegram Bot] Failed to send to user {user.telegram_user_id}: {e}")
            
            print(f"[Telegram Bot] Sent message to {sent_count}/{len(users)} users")
            
        except Exception as e:
            print(f"[Telegram Bot] Error sending message: {e}")
        finally:
            db.close()
    
    async def start_bot(self):
        """Initialize and start the Telegram bot"""
        if not self.is_enabled():
            print("[Telegram Bot] Bot token not provided - bot disabled")
            return
        
        self.application = Application.builder().token(self.bot_token).build()
        
        # Register handlers
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("triggers", self.triggers_command))
        self.application.add_handler(CommandHandler("help", self.help_command))
        self.application.add_handler(CallbackQueryHandler(self.handle_vote))
        
        # Initialize the application
        await self.application.initialize()
        await self.application.start()
        await self.application.updater.start_polling()
        
        print("[Telegram Bot] Bot started successfully")
    
    async def stop_bot(self):
        """Stop the Telegram bot"""
        if self.application:
            await self.application.updater.stop()
            await self.application.stop()
            await self.application.shutdown()
            print("[Telegram Bot] Bot stopped")
