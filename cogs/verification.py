import disnake
from disnake.ext import commands
import asyncio
import datetime
from typing import Union
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import settings
from db_user.db_init import (get_user_data, update_user_data, increment_rejections, 
                            log_verification, get_twin_accounts, add_twin_account, 
                            remove_twin_account)

class FeedbackModal(disnake.ui.Modal):
    def __init__(self, verifier_id, verifier_name):
        self.verifier_id = verifier_id
        self.verifier_name = verifier_name
        components = [
            disnake.ui.TextInput(
                label="Мнение о верификации:",
                placeholder="Напишите ваше мнение о процессе верификации...",
                custom_id="feedback_text",
                style=disnake.TextInputStyle.paragraph,
                min_length=1,
                max_length=1000,
            ),
        ]
        super().__init__(title="Оставить отзыв", components=components)

    async def callback(self, inter: disnake.ModalInteraction):
        feedback_text = inter.text_values["feedback_text"]
        
        await inter.response.defer(ephemeral=True)
        
        try:
            original_message = inter.message
            if original_message:
                await original_message.edit(view=None)
        except Exception:
            pass
        
        if settings.FEEDBACK_CHANNEL_ID:
            try:
                feedback_channel = inter.client.get_channel(settings.FEEDBACK_CHANNEL_ID)
                if feedback_channel:
                    guild = inter.client.get_guild(settings.GUILD_ID)
                    server_avatar_url = guild.icon.url if guild and guild.icon else None
                    
                    embed = disnake.Embed(
                        title="Оставили новый отзыв!",
                        description=f"> {feedback_text}"
                    )
                    if server_avatar_url:
                        embed.set_thumbnail(url=server_avatar_url)
                    
                    embed.add_field(
                        name="**Оставил отзыв:**", 
                        value=f"・{inter.author.mention}\n・{inter.author.id}", 
                        inline=True
                    )
                    embed.add_field(
                        name="**Верифицировал:**", 
                        value=f"・<@{self.verifier_id}>\n・{self.verifier_id}", 
                        inline=True
                    )
                    
                    await feedback_channel.send(embed=embed)
            except Exception:
                pass

class FeedbackButton(disnake.ui.View):
    def __init__(self, verifier_id, verifier_name):
        super().__init__(timeout=None)
        self.verifier_id = verifier_id
        self.verifier_name = verifier_name
    
    @disnake.ui.button(label="Оставить отзыв", style=disnake.ButtonStyle.secondary, custom_id=settings.BUTTON_FEEDBACK)
    async def feedback_button(self, button: disnake.ui.Button, inter: disnake.MessageInteraction):
        try:
            await inter.response.send_modal(FeedbackModal(self.verifier_id, self.verifier_name))
        except Exception as e:
            try:
                await inter.response.send_message("Произошла ошибка при открытии формы отзыва. Попробуйте позже.", ephemeral=True)
            except:
                pass

class AddTwinModal(disnake.ui.Modal):
    def __init__(self, user_id, user_name, author_id):
        self.user_id = user_id
        self.user_name = user_name
        self.author_id = author_id
        components = [
            disnake.ui.TextInput(
                label="ID пользователя",
                placeholder="Введите ID твинк-аккаунта",
                custom_id="twin_id",
                style=disnake.TextInputStyle.short,
                min_length=1,
                max_length=20,
            ),
            disnake.ui.TextInput(
                label="Тип связи",
                placeholder="Введите 'основа' или 'твинк'",
                custom_id="relationship_type",
                style=disnake.TextInputStyle.short,
                min_length=1,
                max_length=10,
                value="твинк",
            ),
        ]
        super().__init__(title=f"Добавить твинк для {user_name}", components=components)

    async def callback(self, inter: disnake.ModalInteraction):
        twin_id_str = inter.text_values["twin_id"]
        relationship_type = inter.text_values["relationship_type"].lower()
        
        try:
            await inter.response.defer(ephemeral=True)
        except (disnake.NotFound, disnake.HTTPException):
            return
        
        try:
            if relationship_type not in ["основа", "твинк"]:
                relationship_type = "твинк"
            
            try:
                twin_id = int(twin_id_str)
            except ValueError:
                await inter.edit_original_response(content="Ошибка: ID должен быть числом.")
                return
                
            twin_member = inter.guild.get_member(twin_id)
            if not twin_member:
                await inter.edit_original_response(content="Ошибка: Пользователь с таким ID не найден на сервере.")
                return
                
            await add_twin_account(self.user_id, twin_id, relationship_type, self.author_id)
            
            twin_accounts = await get_twin_accounts(self.user_id)
            
            target_user = inter.guild.get_member(self.user_id)
            if not target_user:
                await inter.edit_original_response(content="Ошибка: Пользователь больше не найден на сервере.")
                return
                
            embed, view = await self._create_twin_embed(target_user, twin_accounts, inter.author)
            
            try:
                await inter.message.edit(embed=embed, view=view)
                await inter.edit_original_response(content="Твинк добавлен успешно.")
            except Exception:
                await inter.edit_original_response(content="Твинк добавлен успешно, но не удалось обновить панель. Попробуйте открыть её заново.")
        
        except Exception as e:
            try:
                await inter.edit_original_response(content=f"Произошла ошибка: {str(e)}")
            except:
                pass
    
    async def _create_twin_embed(self, target_user, twin_accounts, author):
        embed = disnake.Embed(
            title=f"Твинки пользователя - {target_user.display_name}"
        )
        embed.set_thumbnail(url=target_user.display_avatar.url)
        
        if not twin_accounts:
            embed.description = "**Отсутствуют.**"
        else:
            twins_list = []
            for i, twin in enumerate(twin_accounts, 1):
                twin_member = author.guild.get_member(twin["twin_id"])
                twin_mention = f"<@{twin['twin_id']}>" if twin_member else f"ID: {twin['twin_id']}"
                twins_list.append(f"{i}) {twin_mention} - {twin['relationship_type']}")
            
            embed.description = "\n".join(twins_list)
        
        view = TwinManagementView(target_user, author)
        
        return embed, view

class RemoveTwinModal(disnake.ui.Modal):
    def __init__(self, user_id, user_name, author_id):
        self.user_id = user_id
        self.user_name = user_name
        self.author_id = author_id
        components = [
            disnake.ui.TextInput(
                label="Номер твинка",
                placeholder="Введите номер твинка для удаления",
                custom_id="twin_number",
                style=disnake.TextInputStyle.short,
                min_length=1,
                max_length=3,
            ),
        ]
        super().__init__(title=f"Удалить твинк для {user_name}", components=components)

    async def callback(self, inter: disnake.ModalInteraction):
        twin_number_str = inter.text_values["twin_number"]
        
        try:
            await inter.response.defer(ephemeral=True)
        except (disnake.NotFound, disnake.HTTPException):
            return
        
        try:
            try:
                twin_number = int(twin_number_str)
            except ValueError:
                await inter.edit_original_response(content="Ошибка: Номер должен быть числом.")
                return
                
            success = await remove_twin_account(self.user_id, twin_number)
            
            if not success:
                await inter.edit_original_response(content="Ошибка: Твинк с таким номером не найден.")
                return
            
            twin_accounts = await get_twin_accounts(self.user_id)
            
            target_user = inter.guild.get_member(self.user_id)
            if not target_user:
                await inter.edit_original_response(content="Ошибка: Пользователь больше не найден на сервере.")
                return
                
            embed, view = await self._create_twin_embed(target_user, twin_accounts, inter.author)
            
            try:
                await inter.message.edit(embed=embed, view=view)
                await inter.edit_original_response(content="Твинк удален успешно.")
            except Exception:
                await inter.edit_original_response(content="Твинк удален успешно, но не удалось обновить панель. Попробуйте открыть её заново.")
        
        except Exception as e:
            try:
                await inter.edit_original_response(content=f"Произошла ошибка: {str(e)}")
            except:
                pass
    
    async def _create_twin_embed(self, target_user, twin_accounts, author):
        embed = disnake.Embed(
            title=f"Твинки пользователя - {target_user.display_name}"
        )
        embed.set_thumbnail(url=target_user.display_avatar.url)
        
        if not twin_accounts:
            embed.description = "**Отсутствуют.**"
        else:
            twins_list = []
            for i, twin in enumerate(twin_accounts, 1):
                twin_member = author.guild.get_member(twin["twin_id"])
                twin_mention = f"<@{twin['twin_id']}>" if twin_member else f"ID: {twin['twin_id']}"
                twins_list.append(f"{i}) {twin_mention} - {twin['relationship_type']}")
            
            embed.description = "\n".join(twins_list)
        
        view = TwinManagementView(target_user, author)
        
        return embed, view

class TwinManagementView(disnake.ui.View):
    def __init__(self, target_user, author):
        super().__init__(timeout=300)
        self.target_user = target_user
        self.author = author
    
    @disnake.ui.button(label="➕Добавить твинк", style=disnake.ButtonStyle.primary, custom_id=settings.BUTTON_ADD_TWIN)
    async def add_twin_button(self, button: disnake.ui.Button, interaction: disnake.MessageInteraction):
        if interaction.author.id != self.author.id:
            return await interaction.response.send_message("Вы не можете использовать эту кнопку.", ephemeral=True)
        
        try:
            await interaction.response.send_modal(
                AddTwinModal(self.target_user.id, self.target_user.display_name, interaction.author.id)
            )
        except Exception as e:
            await interaction.response.send_message(f"Произошла ошибка: {str(e)}", ephemeral=True)
    
    @disnake.ui.button(label="➖Удалить твинк", style=disnake.ButtonStyle.danger, custom_id=settings.BUTTON_REMOVE_TWIN)
    async def remove_twin_button(self, button: disnake.ui.Button, interaction: disnake.MessageInteraction):
        if interaction.author.id != self.author.id:
            return await interaction.response.send_message("Вы не можете использовать эту кнопку.", ephemeral=True)
        
        try:
            await interaction.response.send_modal(
                RemoveTwinModal(self.target_user.id, self.target_user.display_name, interaction.author.id)
            )
        except Exception as e:
            await interaction.response.send_message(f"Произошла ошибка: {str(e)}", ephemeral=True)
    
    @disnake.ui.button(label="Назад", style=disnake.ButtonStyle.secondary, custom_id=settings.BUTTON_BACK)
    async def back_button(self, button: disnake.ui.Button, interaction: disnake.MessageInteraction):
        if interaction.author.id != self.author.id:
            return await interaction.response.send_message("Вы не можете использовать эту кнопку.", ephemeral=True)
        
        try:
            user_data = await get_user_data(self.target_user.id)
            
            device = Verification._get_device(Verification, self.target_user)
            status = Verification._get_status(Verification, self.target_user)
            
            rejoins = user_data["rejoins"] if user_data else 0
            rejections = user_data["rejections"] if user_data else 0
            joined_at = user_data["joined_at"] if user_data else self.target_user.joined_at.isoformat() if self.target_user.joined_at else "Неизвестно"
            created_at = user_data["created_at"] if user_data else self.target_user.created_at.isoformat() if self.target_user.created_at else "Неизвестно"
            
            try:
                joined_date = datetime.datetime.fromisoformat(joined_at)
                joined_at = joined_date.strftime("%d.%m.%Y %H:%M")
            except (ValueError, TypeError):
                joined_at = "Неизвестно"
                
            try:
                created_date = datetime.datetime.fromisoformat(created_at)
                created_at = created_date.strftime("%d.%m.%Y %H:%M")
            except (ValueError, TypeError):
                created_at = "Неизвестно"
            
            embed = disnake.Embed(title=f"Панель верификации - {self.target_user.display_name}")
            embed.set_thumbnail(url=self.target_user.display_avatar.url)
            
            embed.add_field(name="**Дата захода:**", value=f"`{joined_at}`", inline=True)
            embed.add_field(name="**Дата создания:**", value=f"`{created_at}`", inline=True)
            embed.add_field(name="**Перезаходов:**", value=f"`{rejoins}`", inline=True)
            
            embed.add_field(name="**Недопусков:**", value=f"`{rejections}`", inline=True)
            embed.add_field(name="**Устройство:**", value=f"`{device}`", inline=True)
            embed.add_field(name="**Статус:**", value=f"`{status}`", inline=True)
            
            embed.set_footer(text=f"ID: {self.target_user.id}")
            
            view = VerificationButtons(self.target_user, self.author)
            
            await interaction.response.edit_message(embed=embed, view=view)
            
        except Exception as e:
            await interaction.response.send_message(f"Произошла ошибка: {str(e)}", ephemeral=True)

class VerificationButtons(disnake.ui.View):
    def __init__(self, target_user: disnake.Member, author: disnake.Member):
        super().__init__(timeout=300)
        self.target_user = target_user
        self.author = author
    
    @disnake.ui.button(label="♂️ Мужчина", style=disnake.ButtonStyle.primary, custom_id=settings.BUTTON_MALE)
    async def male_button(self, button: disnake.ui.Button, interaction: disnake.MessageInteraction):
        if interaction.author.id != self.author.id:
            return await interaction.response.send_message("Вы не можете использовать эту кнопку.", ephemeral=True)
        
        try:
            if settings.REMOVE_ROLE_ID:
                remove_role = interaction.guild.get_role(settings.REMOVE_ROLE_ID)
                if remove_role and remove_role in self.target_user.roles:
                    await self.target_user.remove_roles(remove_role, reason="Verification: Removed unverified role")
            
            if settings.MALE_ROLE_ID:
                role = interaction.guild.get_role(settings.MALE_ROLE_ID)
                if role:
                    await self.target_user.add_roles(role, reason="Verification: Male")
        except disnake.Forbidden:
            await interaction.response.send_message(
                "У бота недостаточно прав для управления ролями. Убедитесь, что роль бота находится выше выдаваемых ролей в списке ролей сервера.", 
                ephemeral=True
            )
            return
        except Exception as e:
            await interaction.response.send_message(
                f"Произошла ошибка при выдаче роли: {str(e)}", 
                ephemeral=True
            )
            return
        
        try:
            await log_verification(
                self.target_user.id, 
                interaction.author.id,
                "male_verified", 
                datetime.datetime.now().isoformat()
            )
        except Exception:
            pass
        
        server_avatar_url = interaction.guild.icon.url if interaction.guild and interaction.guild.icon else None
        
        embed = disnake.Embed(
            title="Успешная верификация"
        )
        if server_avatar_url:
            embed.set_thumbnail(url=server_avatar_url)
        
        embed.description = f"> {interaction.author.mention}, пользователь {self.target_user.mention}\n\nБыла выдана роль: **Мужская гендер**"
        
        try:
            await interaction.response.edit_message(embed=embed, view=None)
        except (disnake.NotFound, disnake.HTTPException):
            try:
                await interaction.edit_original_message(embed=embed, view=None)
            except:
                pass
        
        try:
            dm_embed = disnake.Embed(
                title=settings.SERVER_NAME,
                description=f"Добро пожаловать на сервер {settings.SERVER_NAME}!\n\n> Вас верифицировал:\n• {interaction.author.mention}\n\n{datetime.datetime.now().strftime('%d.%m.%Y %H:%M')}"
            )
            if server_avatar_url:
                dm_embed.set_thumbnail(url=server_avatar_url)
            
            feedback_view = FeedbackButton(interaction.author.id, interaction.author.display_name)
            
            await self.target_user.send(embed=dm_embed, view=feedback_view)
        except Exception:
            pass
        
        self.stop()
    
    @disnake.ui.button(label="♀️ Женщина", style=disnake.ButtonStyle.primary, custom_id=settings.BUTTON_FEMALE)
    async def female_button(self, button: disnake.ui.Button, interaction: disnake.MessageInteraction):
        if interaction.author.id != self.author.id:
            return await interaction.response.send_message("Вы не можете использовать эту кнопку.", ephemeral=True)
        
        try:
            if settings.REMOVE_ROLE_ID:
                remove_role = interaction.guild.get_role(settings.REMOVE_ROLE_ID)
                if remove_role and remove_role in self.target_user.roles:
                    await self.target_user.remove_roles(remove_role, reason="Verification: Removed unverified role")
            
            if settings.FEMALE_ROLE_ID:
                role = interaction.guild.get_role(settings.FEMALE_ROLE_ID)
                if role:
                    await self.target_user.add_roles(role, reason="Verification: Female")
        except disnake.Forbidden:
            await interaction.response.send_message(
                "У бота недостаточно прав для управления ролями. Убедитесь, что роль бота находится выше выдаваемых ролей в списке ролей сервера.", 
                ephemeral=True
            )
            return
        except Exception as e:
            await interaction.response.send_message(
                f"Произошла ошибка при выдаче роли: {str(e)}", 
                ephemeral=True
            )
            return
        
        try:
            await log_verification(
                self.target_user.id, 
                interaction.author.id,
                "female_verified", 
                datetime.datetime.now().isoformat()
            )
        except Exception:
            pass
        
        server_avatar_url = interaction.guild.icon.url if interaction.guild and interaction.guild.icon else None
        
        embed = disnake.Embed(
            title="Успешная верификация"
        )
        if server_avatar_url:
            embed.set_thumbnail(url=server_avatar_url)
        
        embed.description = f"> {interaction.author.mention}, пользователь {self.target_user.mention}\n\nБыла выдана роль: **Женская гендер**"
        
        try:
            await interaction.response.edit_message(embed=embed, view=None)
        except (disnake.NotFound, disnake.HTTPException):
            try:
                await interaction.edit_original_message(embed=embed, view=None)
            except:
                pass
        
        try:
            dm_embed = disnake.Embed(
                title=settings.SERVER_NAME,
                description=f"Добро пожаловать на сервер {settings.SERVER_NAME}!\n\n> Вас верифицировал:\n• {interaction.author.mention}\n\n{datetime.datetime.now().strftime('%d.%m.%Y %H:%M')}"
            )
            if server_avatar_url:
                dm_embed.set_thumbnail(url=server_avatar_url)
            
            feedback_view = FeedbackButton(interaction.author.id, interaction.author.display_name)
            
            await self.target_user.send(embed=dm_embed, view=feedback_view)
        except Exception:
            pass
        
        self.stop()
    
    @disnake.ui.button(label="📛 Недопуск", style=disnake.ButtonStyle.danger, custom_id=settings.BUTTON_REJECT)
    async def reject_button(self, button: disnake.ui.Button, interaction: disnake.MessageInteraction):
        if interaction.author.id != self.author.id:
            return await interaction.response.send_message("Вы не можете использовать эту кнопку.", ephemeral=True)
        
        try:
            if settings.REMOVE_ROLE_ID:
                remove_role = interaction.guild.get_role(settings.REMOVE_ROLE_ID)
                if remove_role and remove_role in self.target_user.roles:
                    await self.target_user.remove_roles(remove_role, reason="Verification: Removed unverified role")
            
            if settings.REJECTED_ROLE_ID:
                role = interaction.guild.get_role(settings.REJECTED_ROLE_ID)
                if role:
                    await self.target_user.add_roles(role, reason="Verification: Rejected")
        except disnake.Forbidden:
            await interaction.response.send_message(
                "У бота недостаточно прав для управления ролями. Убедитесь, что роль бота находится выше выдаваемых ролей в списке ролей сервера.", 
                ephemeral=True
            )
            return
        except Exception as e:
            await interaction.response.send_message(
                f"Произошла ошибка при выдаче роли: {str(e)}", 
                ephemeral=True
            )
            return
        
        try:
            await increment_rejections(self.target_user.id)
            
            await log_verification(
                self.target_user.id, 
                interaction.author.id,
                "rejected", 
                datetime.datetime.now().isoformat()
            )
        except Exception:
            pass
        
        server_avatar_url = interaction.guild.icon.url if interaction.guild and interaction.guild.icon else None
        
        embed = disnake.Embed(
            title="Недопуск"
        )
        if server_avatar_url:
            embed.set_thumbnail(url=server_avatar_url)
        
        embed.description = f"> {interaction.author.mention}, пользователь {self.target_user.mention}\n\nБыла выдана роль: **Недопуск**"
        
        try:
            await interaction.response.edit_message(embed=embed, view=None)
        except (disnake.NotFound, disnake.HTTPException):
            try:
                await interaction.edit_original_message(embed=embed, view=None)
            except:
                pass
        
        self.stop()
    
    @disnake.ui.button(label="📜 Твинки", style=disnake.ButtonStyle.secondary, custom_id=settings.BUTTON_ALT)
    async def alt_button(self, button: disnake.ui.Button, interaction: disnake.MessageInteraction):
        if interaction.author.id != self.author.id:
            return await interaction.response.send_message("Вы не можете использовать эту кнопку.", ephemeral=True)
        
        try:
            await interaction.response.defer()
        except (disnake.NotFound, disnake.HTTPException):
            return
        
        role_added = False
        try:
            if settings.ALT_ROLE_ID:
                role = interaction.guild.get_role(settings.ALT_ROLE_ID)
                if role:
                    await self.target_user.add_roles(role, reason="Verification: Alt account")
                    role_added = True
        except disnake.Forbidden:
            pass
        except Exception:
            pass
        
        if role_added:
            try:
                await log_verification(
                    self.target_user.id, 
                    interaction.author.id,
                    "alt_account", 
                    datetime.datetime.now().isoformat()
                )
            except Exception:
                pass
        
        try:
            twin_accounts = await get_twin_accounts(self.target_user.id)
            
            embed = disnake.Embed(
                title=f"Твинки пользователя - {self.target_user.display_name}"
            )
            embed.set_thumbnail(url=self.target_user.display_avatar.url)
            
            if not twin_accounts:
                embed.description = "**Отсутствуют.**"
            else:
                twins_list = []
                for i, twin in enumerate(twin_accounts, 1):
                    twin_member = interaction.guild.get_member(twin["twin_id"])
                    twin_mention = f"<@{twin['twin_id']}>" if twin_member else f"ID: {twin['twin_id']}"
                    twins_list.append(f"{i}) {twin_mention} - {twin['relationship_type']}")
                
                embed.description = "\n".join(twins_list)
            
            view = TwinManagementView(self.target_user, interaction.author)
            
            await interaction.edit_original_response(embed=embed, view=view)
            
        except Exception as e:
            await interaction.response.send_message(
                f"Произошла ошибка при загрузке твинков: {str(e)}", 
                ephemeral=True
            )
            
        self.stop()

class Verification(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
    
    @commands.Cog.listener()
    async def on_ready(self):
        print(f"{self.__class__.__name__} cog loaded")
    
    @commands.Cog.listener()
    async def on_member_join(self, member):
        await update_user_data(
            member.id,
            username=str(member),
            joined_at=member.joined_at.isoformat() if member.joined_at else datetime.datetime.now().isoformat(),
            created_at=member.created_at.isoformat()
        )
    
    def _get_device(self, member: disnake.Member) -> str:
        if member.is_on_mobile():
            return "📱 Мобильный"
        
        for activity in member.activities:
            if isinstance(activity, disnake.CustomActivity):
                continue
            if isinstance(activity, disnake.Spotify):
                return "🖥️ Компьютер (Spotify)"
            return "🖥️ Компьютер"
        
        return "🌐 Веб/Неизвестно"
    
    def _get_status(self, member: disnake.Member) -> str:
        status_map = {
            disnake.Status.online: "🟢 В сети",
            disnake.Status.idle: "🟡 Неактивен",
            disnake.Status.dnd: "🔴 Не беспокоить",
            disnake.Status.offline: "⚫ Не в сети"
        }
        return status_map.get(member.status, "⚫ Не в сети")
    
    @commands.slash_command(name="verify", description="Верифицировать пользователя")
    async def verify_command(
        self, 
        inter: disnake.ApplicationCommandInteraction,
        user: str
    ):
        try:
            await inter.response.defer(ephemeral=False)
        except (disnake.NotFound, disnake.HTTPException):
            return

        try:
            has_required_role = False
            allowed_role_ids = settings.VERIFY_ROLE_IDS
            
            if not allowed_role_ids:
                has_required_role = inter.author.id == inter.guild.owner_id
            else:
                for role in inter.author.roles:
                    if role.id in allowed_role_ids:
                        has_required_role = True
                        break
            
            if not has_required_role and inter.author.id != inter.guild.owner_id:
                allowed_roles = [f"<@&{role_id}>" for role_id in allowed_role_ids]
                roles_text = ", ".join(allowed_roles) if allowed_roles else "Нет настроенных ролей"
                
                return await inter.edit_original_response(
                    content=f"У вас нет разрешения на использование этой команды.\nРазрешенные роли: {roles_text}"
                )
            
            target_user = None
            
            if user.startswith("<@") and user.endswith(">"):
                try:
                    user_id = int(user.replace("<@", "").replace(">", "").replace("!", ""))
                    target_user = inter.guild.get_member(user_id)
                except ValueError:
                    pass
            
            if not target_user:
                try:
                    user_id = int(user.strip())
                    target_user = inter.guild.get_member(user_id)
                except ValueError:
                    for member in inter.guild.members:
                        if user.lower() in member.name.lower() or user.lower() in str(member).lower():
                            target_user = member
                            break
            
            if not target_user:
                return await inter.edit_original_response(
                    content="Пользователь не найден. Укажите корректный ID или @упоминание."
                )

            try:
                user_data = await get_user_data(target_user.id)
                
                device = self._get_device(target_user)
                status = self._get_status(target_user)
                await update_user_data(
                    target_user.id, 
                    username=str(target_user),
                    last_device=device,
                    last_status=status
                )
                
                rejoins = user_data["rejoins"] if user_data else 0
                rejections = user_data["rejections"] if user_data else 0
                joined_at = user_data["joined_at"] if user_data else target_user.joined_at.isoformat() if target_user.joined_at else "Неизвестно"
                created_at = user_data["created_at"] if user_data else target_user.created_at.isoformat() if target_user.created_at else "Неизвестно"
                
                try:
                    joined_date = datetime.datetime.fromisoformat(joined_at)
                    joined_at = joined_date.strftime("%d.%m.%Y %H:%M")
                except (ValueError, TypeError):
                    joined_at = "Неизвестно"
                    
                try:
                    created_date = datetime.datetime.fromisoformat(created_at)
                    created_at = created_date.strftime("%d.%m.%Y %H:%M")
                except (ValueError, TypeError):
                    created_at = "Неизвестно"
                
                embed = disnake.Embed(
                    title=f"Панель верификации - {target_user.display_name}"
                )
                embed.set_thumbnail(url=target_user.display_avatar.url)
                
                embed.add_field(name="**Дата захода:**", value=f"`{joined_at}`", inline=True)
                embed.add_field(name="**Дата создания:**", value=f"`{created_at}`", inline=True)
                embed.add_field(name="**Перезаходов:**", value=f"`{rejoins}`", inline=True)
                
                embed.add_field(name="**Недопусков:**", value=f"`{rejections}`", inline=True)
                embed.add_field(name="**Устройство:**", value=f"`{device}`", inline=True)
                embed.add_field(name="**Статус:**", value=f"`{status}`", inline=True)
                
                embed.set_footer(text=f"ID: {target_user.id}")
                
                view = VerificationButtons(target_user, inter.author)
                
                await inter.edit_original_response(embed=embed, view=view)
                
            except Exception as e:
                await inter.edit_original_response(content=f"Произошла ошибка при получении данных: {str(e)}")
        except Exception as e:
            try:
                await inter.edit_original_response(content=f"Произошла непредвиденная ошибка: {str(e)}")
            except:
                pass

def setup(bot):
    bot.add_cog(Verification(bot)) 