import disnake
from disnake.ext import commands
import os
import asyncio
from dotenv import load_dotenv
import settings
from db_user.db_init import init_db

load_dotenv()

intents = disnake.Intents.default()
intents.members = True
intents.message_content = True
intents.presences = True

bot = commands.Bot(
    command_prefix="!",
    intents=intents,
    help_command=None,
    sync_commands=True,
    test_guilds=[settings.GUILD_ID]
)

async def setup_db():
    print("Initializing database...")
    await init_db()
    print("Database initialized successfully")

for filename in os.listdir('./cogs'):
    if filename.endswith('.py') and filename != "__init__.py":
        bot.load_extension(f'cogs.{filename[:-3]}')
        print(f'Loaded cog: {filename[:-3]}')

@bot.event
async def on_ready():
    print(f'Bot is ready! Logged in as {bot.user.name}')
    await bot.change_presence(activity=disnake.Game(name="Верификация пользователей"))
    print(f'Guild ID: {settings.GUILD_ID}')
    
    await setup_db()

if __name__ == "__main__":
    bot.run(settings.TOKEN) 