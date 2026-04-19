import asyncio
import logging
from aiogram import Bot, Dispatcher
import config
from handlers import user, admin
from db.database import init_db

# Setup logging
logging.basicConfig(level=logging.INFO)

async def main():
    # Initialize Database
    init_db()
    
    # Initialize bot and dispatcher
    bot = Bot(token=config.BOT_TOKEN)
    dp = Dispatcher()
    
    # Register routers (Order matters: Admin first to override generic handlers)
    dp.include_router(admin.router)
    dp.include_router(user.router)
    
    print(f"Bot {config.BOT_USERNAME} ishga tushdi...")
    
    # Start polling
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Bot to'xtatildi.")
