import disnake
from disnake.ext import commands
import asyncio
import datetime
import sys
import os
from typing import Optional, Dict, List, Any
import aiohttp

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import settings
from db_user.db_init import log_voice_join, log_voice_leave, get_support_stats, get_day_support_stats

def format_time_hm(seconds):
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    return f"{hours}ч {minutes}м"

class DaySelect(disnake.ui.Select):
    def __init__(self, stats: Dict[str, Any], member: disnake.Member):
        self.stats = stats
        self.member = member
        
        day_names = {
            0: "Понедельник",
            1: "Вторник",
            2: "Среда",
            3: "Четверг",
            4: "Пятница",
            5: "Суббота",
            6: "Воскресенье"
        }
        
        options = []
        for day_idx in range(7):
            options.append(
                disnake.SelectOption(
                    label=day_names[day_idx],
                    value=str(day_idx),
                    description=f"{format_time_hm(stats['weekly_activity'][day_idx])}"
                )
            )
        
        options.append(
            disnake.SelectOption(
                label="Вся неделя",
                value="all",
                description=f"{format_time_hm(stats['weekly_total_seconds'])}"
            )
        )
        
        super().__init__(
            placeholder="Выберите день",
            min_values=1,
            max_values=1,
            options=options,
        )
    
    async def callback(self, inter: disnake.MessageInteraction):
        await inter.response.defer()
        
        if self.values[0] == "all":
            embed = self.create_weekly_embed()
        else:
            day_idx = int(self.values[0])
            embed = await self.create_day_embed(day_idx)
        
        await inter.edit_original_message(embed=embed, view=self.view)

    def create_weekly_embed(self) -> disnake.Embed:
        embed = disnake.Embed(
            title=f"Статистика саппорта - {self.member.display_name}"
        )
        embed.set_thumbnail(url=self.member.display_avatar.url)
        
        day_names = {
            0: "Понедельник",
            1: "Вторник",
            2: "Среда",
            3: "Четверг",
            4: "Пятница",
            5: "Суббота",
            6: "Воскресенье"
        }
        
        weekly_lines = []
        for day_idx in range(7):
            seconds = self.stats["weekly_activity"][day_idx]
            time_str = format_time_hm(seconds) if seconds > 0 else "0ч 0м"
            weekly_lines.append(f"{day_names[day_idx]}: {time_str}")
        
        weekly_text = "\n".join(weekly_lines)
        
        embed.add_field(
            name="**Онлайн:**", 
            value=f"```{weekly_text}```", 
            inline=False
        )
        
        total_time = format_time_hm(self.stats["weekly_total_seconds"])
        
        embed.add_field(
            name="**За неделю:**", 
            value=f"```{total_time}```", 
            inline=True
        )
        
        embed.add_field(
            name="**Верифицировал:**", 
            value=f"```{self.stats['verification_count']}```", 
            inline=True
        )
        
        embed.add_field(
            name="**Недопусков:**", 
            value=f"```{self.stats['rejection_count']}```", 
            inline=True
        )
        
        embed.set_footer(text=f"Статистика с {self.stats['week_start']} • Сброс: {self.stats['next_reset']}")
        
        return embed
    
    async def create_day_embed(self, day_idx: int) -> disnake.Embed:
        day_names = {
            0: "Понедельник",
            1: "Вторник",
            2: "Среда",
            3: "Четверг",
            4: "Пятница",
            5: "Суббота",
            6: "Воскресенье"
        }
        
        day_stats = await get_day_support_stats(self.member.id, day_idx)
        
        embed = disnake.Embed(
            title=f"Статистика саппорта - {self.member.display_name}"
        )
        embed.set_thumbnail(url=self.member.display_avatar.url)
        
        embed.add_field(
            name=f"**{day_names[day_idx]}:**",
            value="\u200b",
            inline=False
        )
        
        embed.add_field(
            name="**Онлайн:**", 
            value=f"```{format_time_hm(self.stats['weekly_activity'][day_idx])}```", 
            inline=True
        )
        
        embed.add_field(
            name="**Верифицировал:**", 
            value=f"```{day_stats['verification_count']}```", 
            inline=True
        )
        
        embed.add_field(
            name="**Недопусков:**", 
            value=f"```{day_stats['rejection_count']}```", 
            inline=True
        )
        
        week_start = datetime.datetime.strptime(self.stats['week_start'], "%d.%m.%Y")
        day_date = week_start + datetime.timedelta(days=day_idx)
        day_date_str = day_date.strftime("%d.%m.%Y")
        
        embed.set_footer(text=f"Статистика {day_date_str}")
        
        return embed

class DaySelectView(disnake.ui.View):
    def __init__(self, stats: Dict[str, Any], member: disnake.Member):
        super().__init__(timeout=180)
        self.add_item(DaySelect(stats, member))

class SupportTracking(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.active_support = {}
    
    @commands.Cog.listener()
    async def on_ready(self):
        print(f"{self.__class__.__name__} cog loaded")
    
    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        if settings.SUPPORT_ROLE_ID not in [role.id for role in member.roles]:
            return
        
        if (after.channel and after.channel.id in settings.SUPPORT_VOICE_CHANNELS and 
            (before.channel is None or before.channel.id != after.channel.id)):
            await log_voice_join(member.id, after.channel.id)
            self.active_support[member.id] = after.channel.id
            print(f"Support {member} joined voice channel {after.channel.name}")
        
        if (before.channel and before.channel.id in settings.SUPPORT_VOICE_CHANNELS and 
            (after.channel is None or after.channel.id != before.channel.id)):
            if member.id in self.active_support:
                duration = await log_voice_leave(member.id, before.channel.id)
                del self.active_support[member.id]
                print(f"Support {member} left voice channel {before.channel.name} (duration: {duration}s)")
    
    @commands.slash_command(name="support", description="Показать статистику саппорта")
    async def support_command(
        self, 
        inter: disnake.ApplicationCommandInteraction,
        member: Optional[disnake.Member] = None
    ):
        try:
            await inter.response.defer(ephemeral=False)
        except (disnake.NotFound, disnake.HTTPException, aiohttp.client_exceptions.ClientOSError, 
                asyncio.exceptions.CancelledError, ConnectionResetError):
            print(f"Connection issue during support command from {inter.author}")
            return
        except Exception as e:
            print(f"Unexpected error in support command defer: {str(e)}")
            return
        
        try:
            if member is None:
                member = inter.author
            
            is_support = False
            if settings.SUPPORT_ROLE_ID in [role.id for role in member.roles]:
                is_support = True
            elif inter.author.id == inter.guild.owner_id:
                is_support = True
            
            if not is_support and member.id != inter.author.id:
                return await inter.edit_original_response(
                    content="Вы можете просматривать статистику только для саппортов."
                )
            
            stats = await get_support_stats(member.id)
            
            embed = DaySelect(stats, member).create_weekly_embed()
            view = DaySelectView(stats, member)
            
            try:
                await inter.edit_original_response(embed=embed, view=view)
            except (disnake.HTTPException, aiohttp.client_exceptions.ClientOSError, 
                    asyncio.exceptions.CancelledError, ConnectionResetError):
                print(f"Could not send support stats to {inter.author} - connection issue")
            
        except Exception as e:
            try:
                await inter.edit_original_response(
                    content=f"Произошла ошибка при получении статистики: {str(e)}"
                )
            except:
                print(f"Failed to send error message for support command: {str(e)}")
            print(f"Error in support command: {str(e)}")

def setup(bot):
    bot.add_cog(SupportTracking(bot)) 