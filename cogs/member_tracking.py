import disnake
from disnake.ext import commands
import datetime
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db_user.db_init import get_user_data, update_user_data, increment_rejoins
import settings

class MemberTracking(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
    
    @commands.Cog.listener()
    async def on_ready(self):
        print(f"{self.__class__.__name__} cog loaded")
    
    @commands.Cog.listener()
    async def on_member_join(self, member):
        if member.guild.id != settings.GUILD_ID:
            return
        
        user_data = await get_user_data(member.id)
        
        if user_data:
            await increment_rejoins(member.id)
            
            await update_user_data(
                member.id,
                username=str(member),
                joined_at=member.joined_at.isoformat() if member.joined_at else datetime.datetime.now().isoformat()
            )
            
            print(f"Member rejoined: {member} (Total rejoins: {user_data['rejoins'] + 1})")
        else:
            await update_user_data(
                member.id,
                username=str(member),
                joined_at=member.joined_at.isoformat() if member.joined_at else datetime.datetime.now().isoformat(),
                created_at=member.created_at.isoformat(),
                rejoins=0,
                rejections=0
            )
            
            print(f"New member joined: {member}")
        
        if settings.LOG_CHANNEL_ID:
            log_channel = self.bot.get_channel(settings.LOG_CHANNEL_ID)
            if log_channel:
                embed = disnake.Embed(
                    title="Участник присоединился",
                    description=f"{member.mention} ({member.id})",
                    timestamp=datetime.datetime.now()
                )
                embed.set_thumbnail(url=member.display_avatar.url)
                embed.add_field(name="Аккаунт создан", value=f"<t:{int(member.created_at.timestamp())}:R>", inline=True)
                
                if user_data:
                    embed.add_field(name="Перезаходов", value=str(user_data["rejoins"] + 1), inline=True)
                    embed.add_field(name="Недопусков", value=str(user_data["rejections"]), inline=True)
                
                await log_channel.send(embed=embed)
    
    @commands.Cog.listener()
    async def on_member_remove(self, member):
        if member.guild.id != settings.GUILD_ID:
            return
        
        print(f"Member left: {member}")
        
        if settings.LOG_CHANNEL_ID:
            log_channel = self.bot.get_channel(settings.LOG_CHANNEL_ID)
            if log_channel:
                embed = disnake.Embed(
                    title="Участник вышел",
                    description=f"{member.mention} ({member.id})",
                    timestamp=datetime.datetime.now()
                )
                embed.set_thumbnail(url=member.display_avatar.url)
                
                user_data = await get_user_data(member.id)
                if user_data:
                    embed.add_field(name="Перезаходов", value=str(user_data["rejoins"]), inline=True)
                    embed.add_field(name="Недопусков", value=str(user_data["rejections"]), inline=True)
                
                await log_channel.send(embed=embed)

def setup(bot):
    bot.add_cog(MemberTracking(bot)) 