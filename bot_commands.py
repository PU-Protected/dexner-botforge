"""
Dexner BotForge - Bot Commands Library
Generuje bota s priečinkom cogs/ (samostatný súbor pre každý príkaz).
"""

import json
import os

# =========================================================
#  KATEGORIE
# =========================================================
CATEGORIES = {
    "Základné": {"emoji": "📌", "color": "#00d4ff"},
    "Moderácia": {"emoji": "🛡️", "color": "#ff4757"},
    "Music": {"emoji": "🎵", "color": "#a29bfe"},
    "Ticket": {"emoji": "🎫", "color": "#feca57"},
    "Economy": {"emoji": "💰", "color": "#2ed573"},
    "Leveling": {"emoji": "📊", "color": "#54a0ff"},
    "Giveaway": {"emoji": "🎁", "color": "#ff6b6b"},
    "Welcomer": {"emoji": "👋", "color": "#ff9ff3"},
    "Utility": {"emoji": "⚙️", "color": "#7a8ba8"},
    "Fun": {"emoji": "🎮", "color": "#f368e0"},
}

# =========================================================
#  PRIKAZY (metadata)
# =========================================================
COMMANDS = {
    "help":        {"category": "Základné", "description": "Zobrazí zoznam príkazov"},
    "ping":        {"category": "Základné", "description": "Zobrazí latenciu bota"},
    "userinfo":    {"category": "Základné", "description": "Info o používateľovi"},
    "serverinfo":  {"category": "Základné", "description": "Info o serveri"},
    "avatar":      {"category": "Základné", "description": "Zobrazí avatar"},
    "botinfo":     {"category": "Základné", "description": "Info o botovi"},
    "kick":        {"category": "Moderácia", "description": "Vykopne používateľa"},
    "ban":         {"category": "Moderácia", "description": "Zabanuje používateľa"},
    "unban":       {"category": "Moderácia", "description": "Odbanuje (podľa ID)"},
    "mute":        {"category": "Moderácia", "description": "Umlčí používateľa"},
    "unmute":      {"category": "Moderácia", "description": "Odmlčí používateľa"},
    "warn":        {"category": "Moderácia", "description": "Pridá varovanie"},
    "clear":       {"category": "Moderácia", "description": "Vymaže správy"},
    "slowmode":    {"category": "Moderácia", "description": "Nastaví slowmode"},
    "play":        {"category": "Music", "description": "Prehrá hudbu"},
    "skip":        {"category": "Music", "description": "Preskočí pesničku"},
    "stop":        {"category": "Music", "description": "Zastaví prehrávanie"},
    "pause":       {"category": "Music", "description": "Pozastaví"},
    "resume":      {"category": "Music", "description": "Pokračuje"},
    "queue":       {"category": "Music", "description": "Zobrazí frontu"},
    "ticket_setup":  {"category": "Ticket", "description": "Nastaví ticket systém"},
    "ticket_close":  {"category": "Ticket", "description": "Zatvorí ticket"},
    "ticket_add":    {"category": "Ticket", "description": "Pridá do ticketu"},
    "ticket_remove": {"category": "Ticket", "description": "Odoberie z ticketu"},
    "balance":     {"category": "Economy", "description": "Zobrazí zostatok"},
    "daily":       {"category": "Economy", "description": "Denný bonus"},
    "work":        {"category": "Economy", "description": "Zarob mince"},
    "pay":         {"category": "Economy", "description": "Pošle mince"},
    "leaderboard": {"category": "Economy", "description": "Top používatelia"},
    "rank":        {"category": "Leveling", "description": "Zobrazí level"},
    "xp":          {"category": "Leveling", "description": "Zobrazí XP"},
    "leveltop":    {"category": "Leveling", "description": "Top levely"},
    "gstart":      {"category": "Giveaway", "description": "Začne giveaway"},
    "gend":        {"category": "Giveaway", "description": "Ukončí giveaway"},
    "greroll":     {"category": "Giveaway", "description": "Nový výherca"},
    "welcome_set": {"category": "Welcomer", "description": "Nastaví uvítanie"},
    "welcome_test":{"category": "Welcomer", "description": "Test uvítania"},
    "poll":        {"category": "Utility", "description": "Vytvorí hlasovanie"},
    "remind":      {"category": "Utility", "description": "Pripomienka"},
    "weather":     {"category": "Utility", "description": "Počasie"},
    "translate":   {"category": "Utility", "description": "Preloží text"},
    "meme":        {"category": "Fun", "description": "Náhodný meme"},
    "8ball":       {"category": "Fun", "description": "Odpovie na otázku"},
    "roll":        {"category": "Fun", "description": "Hodí kockou"},
    "coinflip":    {"category": "Fun", "description": "Hodí mincou"},
    "nick":        {"category": "Moderácia", "description": "Zmení prezývku člena"},
    "role":        {"category": "Moderácia", "description": "Pridá alebo odoberie rolu"},
    "lock":        {"category": "Moderácia", "description": "Zamkne kanál"},
    "unlock":      {"category": "Moderácia", "description": "Odomkne kanál"},
    "servericon":  {"category": "Základné", "description": "Zobrazí ikonu servera"},
    "membercount": {"category": "Základné", "description": "Zobrazí počet členov"},
    "say":         {"category": "Utility", "description": "Bot pošle text"},
    "channelinfo": {"category": "Utility", "description": "Info o kanáli"},
    "choose":      {"category": "Fun", "description": "Vyberie z možností"},
    "rate":        {"category": "Fun", "description": "Ohodnotí vec"},
    "uptime":      {"category": "Základné", "description": "Zobrazí čas behu bota"},
    "invite":      {"category": "Základné", "description": "Pošle pozvánku bota"},
    "banner":      {"category": "Základné", "description": "Zobrazí banner používateľa"},
    "roleinfo":    {"category": "Utility", "description": "Info o role"},
    "timestamp":   {"category": "Utility", "description": "Dnešný čas ako Unix timestamp"},
    "serverid":    {"category": "Utility", "description": "Zobrazí ID servera"},
    "nowplaying":  {"category": "Music", "description": "Zobrazí, čo práve hrá"},
    "volume":      {"category": "Music", "description": "Nastaví hlasitosť"},
    "gamble":      {"category": "Economy", "description": "Hra o mince"},
    "welcome_off": {"category": "Welcomer", "description": "Vypne uvítanie"},
}

# =========================================================
#  POMOCNÉ FUNKCIE
# =========================================================
def get_commands_by_category(category: str) -> list:
    return [name for name, data in COMMANDS.items() if data["category"] == category]

def get_all_categories() -> list:
    return list(CATEGORIES.keys())

def get_command_info(name: str) -> dict:
    return COMMANDS.get(name, {})


# =========================================================
#  GENEROVANIE COGS (samostatné súbory)
# =========================================================
# Kód pre každý príkaz ako Cog class
COG_TEMPLATES = {
    "help": '''import discord
from discord.ext import commands

class Help(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def help(self, ctx):
        await ctx.send(f"📚 Pomocník - prefix: `{ctx.prefix}`")

async def setup(bot):
    await bot.add_cog(Help(bot))
''',
    "ping": '''import discord
from discord.ext import commands

class Ping(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def ping(self, ctx):
        await ctx.send(f"🏓 Pong! `{round(self.bot.latency * 1000)}ms`")

async def setup(bot):
    await bot.add_cog(Ping(bot))
''',
    "userinfo": '''import discord
from discord.ext import commands

class UserInfo(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def userinfo(self, ctx, member: discord.Member = None):
        member = member or ctx.author
        await ctx.send(f"👤 {member.name} | ID: {member.id}")

async def setup(bot):
    await bot.add_cog(UserInfo(bot))
''',
    "serverinfo": '''import discord
from discord.ext import commands

class ServerInfo(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def serverinfo(self, ctx):
        await ctx.send(f"🏠 {ctx.guild.name} | Členovia: {ctx.guild.member_count}")

async def setup(bot):
    await bot.add_cog(ServerInfo(bot))
''',
    "avatar": '''import discord
from discord.ext import commands

class Avatar(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def avatar(self, ctx, member: discord.Member = None):
        member = member or ctx.author
        await ctx.send(member.display_avatar.url)

async def setup(bot):
    await bot.add_cog(Avatar(bot))
''',
    "botinfo": '''import discord
from discord.ext import commands

class BotInfo(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def botinfo(self, ctx):
        await ctx.send(f"🤖 {self.bot.user.name} | Servery: {len(self.bot.guilds)}")

async def setup(bot):
    await bot.add_cog(BotInfo(bot))
''',
    "kick": '''import discord
from discord.ext import commands

class Kick(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(kick_members=True)
    async def kick(self, ctx, member: discord.Member, *, reason="Bez dôvodu"):
        await member.kick(reason=reason)
        await ctx.send(f"👢 {member.mention} vykopnutý. Dôvod: {reason}")

async def setup(bot):
    await bot.add_cog(Kick(bot))
''',
    "ban": '''import discord
from discord.ext import commands

class Ban(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(ban_members=True)
    async def ban(self, ctx, member: discord.Member, *, reason="Bez dôvodu"):
        await member.ban(reason=reason)
        await ctx.send(f"🔨 {member.mention} zabanovaný. Dôvod: {reason}")

async def setup(bot):
    await bot.add_cog(Ban(bot))
''',
    "unban": '''import discord
from discord.ext import commands

class Unban(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(ban_members=True)
    async def unban(self, ctx, user_id: int):
        user = await self.bot.fetch_user(user_id)
        await ctx.guild.unban(user)
        await ctx.send(f"✅ {user.mention} odbanovaný.")

async def setup(bot):
    await bot.add_cog(Unban(bot))
''',
    "mute": '''import discord
from discord.ext import commands
import datetime

class Mute(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(moderate_members=True)
    async def mute(self, ctx, member: discord.Member, minutes: int = 10):
        await member.timeout(datetime.timedelta(minutes=minutes))
        await ctx.send(f"🔇 {member.mention} muted na {minutes} min.")

async def setup(bot):
    await bot.add_cog(Mute(bot))
''',
    "unmute": '''import discord
from discord.ext import commands

class Unmute(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(moderate_members=True)
    async def unmute(self, ctx, member: discord.Member):
        await member.timeout(None)
        await ctx.send(f"🔊 {member.mention} odmlčaný.")

async def setup(bot):
    await bot.add_cog(Unmute(bot))
''',
    "warn": '''import discord
from discord.ext import commands

class Warn(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(kick_members=True)
    async def warn(self, ctx, member: discord.Member, *, reason="Bez dôvodu"):
        await ctx.send(f"⚠️ {member.mention} varovaný. Dôvod: {reason}")

async def setup(bot):
    await bot.add_cog(Warn(bot))
''',
    "clear": '''import discord
from discord.ext import commands

class Clear(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(manage_messages=True)
    async def clear(self, ctx, amount: int = 10):
        await ctx.channel.purge(limit=amount + 1)
        await ctx.send(f"🧹 Vymazaných {amount} správ.", delete_after=3)

async def setup(bot):
    await bot.add_cog(Clear(bot))
''',
    "slowmode": '''import discord
from discord.ext import commands

class Slowmode(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(manage_channels=True)
    async def slowmode(self, ctx, seconds: int = 0):
        await ctx.channel.edit(slowmode_delay=seconds)
        await ctx.send(f"⏱️ Slowmode: {seconds}s")

async def setup(bot):
    await bot.add_cog(Slowmode(bot))
''',
    "play": '''import discord
from discord.ext import commands

class Play(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def play(self, ctx, *, query: str):
        if not ctx.author.voice:
            await ctx.send("❌ Musíš byť vo voice channeli!")
            return
        await ctx.send(f"🎵 Prehrávam: `{query}`")

async def setup(bot):
    await bot.add_cog(Play(bot))
''',
    "skip": '''import discord
from discord.ext import commands

class Skip(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def skip(self, ctx):
        await ctx.send("⏭️ Preskočené!")

async def setup(bot):
    await bot.add_cog(Skip(bot))
''',
    "stop": '''import discord
from discord.ext import commands

class Stop(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def stop(self, ctx):
        await ctx.send("⏹️ Zastavené!")

async def setup(bot):
    await bot.add_cog(Stop(bot))
''',
    "pause": '''import discord
from discord.ext import commands

class Pause(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def pause(self, ctx):
        await ctx.send("⏸️ Pozastavené!")

async def setup(bot):
    await bot.add_cog(Pause(bot))
''',
    "resume": '''import discord
from discord.ext import commands

class Resume(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def resume(self, ctx):
        await ctx.send("▶️ Pokračujem!")

async def setup(bot):
    await bot.add_cog(Resume(bot))
''',
    "queue": '''import discord
from discord.ext import commands

class Queue(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def queue(self, ctx):
        await ctx.send("📋 Fronta prázdna.")

async def setup(bot):
    await bot.add_cog(Queue(bot))
''',
    "ticket_setup": '''import discord
from discord.ext import commands

class TicketSetup(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(administrator=True)
    async def ticket_setup(self, ctx):
        await ctx.send("🎫 Ticket systém nastavený!")

async def setup(bot):
    await bot.add_cog(TicketSetup(bot))
''',
    "ticket_close": '''import discord
from discord.ext import commands

class TicketClose(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def ticket_close(self, ctx):
        if "ticket" in ctx.channel.name.lower():
            await ctx.send("🎫 Zatváram ticket...")
        else:
            await ctx.send("❌ Toto nie je ticket!")

async def setup(bot):
    await bot.add_cog(TicketClose(bot))
''',
    "ticket_add": '''import discord
from discord.ext import commands

class TicketAdd(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def ticket_add(self, ctx, member: discord.Member):
        await ctx.channel.set_permissions(member, read_messages=True, send_messages=True)
        await ctx.send(f"✅ {member.mention} pridaný.")

async def setup(bot):
    await bot.add_cog(TicketAdd(bot))
''',
    "ticket_remove": '''import discord
from discord.ext import commands

class TicketRemove(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def ticket_remove(self, ctx, member: discord.Member):
        await ctx.channel.set_permissions(member, read_messages=False, send_messages=False)
        await ctx.send(f"❌ {member.mention} odobraný.")

async def setup(bot):
    await bot.add_cog(TicketRemove(bot))
''',
    "balance": '''import discord
from discord.ext import commands

class Balance(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def balance(self, ctx, member: discord.Member = None):
        member = member or ctx.author
        await ctx.send(f"💰 {member.mention} má 0 mincí.")

async def setup(bot):
    await bot.add_cog(Balance(bot))
''',
    "daily": '''import discord
from discord.ext import commands

class Daily(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def daily(self, ctx):
        await ctx.send(f"🎁 {ctx.author.mention} dostal 100 mincí!")

async def setup(bot):
    await bot.add_cog(Daily(bot))
''',
    "work": '''import discord
from discord.ext import commands
import random

class Work(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def work(self, ctx):
        amount = random.randint(10, 50)
        await ctx.send(f"💼 {ctx.author.mention} zarobil {amount} mincí!")

async def setup(bot):
    await bot.add_cog(Work(bot))
''',
    "pay": '''import discord
from discord.ext import commands

class Pay(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def pay(self, ctx, member: discord.Member, amount: int):
        await ctx.send(f"💸 {ctx.author.mention} poslal {amount} {member.mention}.")

async def setup(bot):
    await bot.add_cog(Pay(bot))
''',
    "leaderboard": '''import discord
from discord.ext import commands

class Leaderboard(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def leaderboard(self, ctx):
        await ctx.send("🏆 Top používatelia: (prázdne)")

async def setup(bot):
    await bot.add_cog(Leaderboard(bot))
''',
    "rank": '''import discord
from discord.ext import commands

class Rank(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def rank(self, ctx, member: discord.Member = None):
        member = member or ctx.author
        await ctx.send(f"📊 {member.name} | Level: 1 | XP: 0/100")

async def setup(bot):
    await bot.add_cog(Rank(bot))
''',
    "xp": '''import discord
from discord.ext import commands

class Xp(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def xp(self, ctx, member: discord.Member = None):
        member = member or ctx.author
        await ctx.send(f"✨ {member.mention} má 0 XP.")

async def setup(bot):
    await bot.add_cog(Xp(bot))
''',
    "leveltop": '''import discord
from discord.ext import commands

class LevelTop(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def leveltop(self, ctx):
        await ctx.send("🏆 Top levely: (prázdne)")

async def setup(bot):
    await bot.add_cog(LevelTop(bot))
''',
    "gstart": '''import discord
from discord.ext import commands

class GStart(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(administrator=True)
    async def gstart(self, ctx, seconds: int, winners: int, *, prize: str):
        msg = await ctx.send(f"🎁 GIVEAWAY! Cena: {prize} | Trvanie: {seconds}s")
        await msg.add_reaction("🎉")

async def setup(bot):
    await bot.add_cog(GStart(bot))
''',
    "gend": '''import discord
from discord.ext import commands

class GEnd(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(administrator=True)
    async def gend(self, ctx):
        await ctx.send("🎁 Giveaway ukončený!")

async def setup(bot):
    await bot.add_cog(GEnd(bot))
''',
    "greroll": '''import discord
from discord.ext import commands

class GReroll(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(administrator=True)
    async def greroll(self, ctx):
        await ctx.send("🎲 Nový výherca!")

async def setup(bot):
    await bot.add_cog(GReroll(bot))
''',
    "welcome_set": '''import discord
from discord.ext import commands

class WelcomeSet(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(administrator=True)
    async def welcome_set(self, ctx, channel: discord.TextChannel):
        await ctx.send(f"✅ Uvítanie nastavené v {channel.mention}")

async def setup(bot):
    await bot.add_cog(WelcomeSet(bot))
''',
    "welcome_test": '''import discord
from discord.ext import commands

class WelcomeTest(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def welcome_test(self, ctx):
        await ctx.send(f"👋 Vitaj {ctx.author.mention}!")

async def setup(bot):
    await bot.add_cog(WelcomeTest(bot))
''',
    "poll": '''import discord
from discord.ext import commands

class Poll(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def poll(self, ctx, *, question: str):
        msg = await ctx.send(f"📊 **{question}**")
        await msg.add_reaction("✅")
        await msg.add_reaction("❌")

async def setup(bot):
    await bot.add_cog(Poll(bot))
''',
    "remind": '''import discord
from discord.ext import commands
import asyncio

class Remind(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def remind(self, ctx, seconds: int, *, text: str):
        await ctx.send(f"⏰ Pripomeniem za {seconds}s.")
        await asyncio.sleep(seconds)
        await ctx.send(f"⏰ {ctx.author.mention}: {text}")

async def setup(bot):
    await bot.add_cog(Remind(bot))
''',
    "weather": '''import discord
from discord.ext import commands

class Weather(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def weather(self, ctx, *, city: str):
        await ctx.send(f"🌤️ Počasie v {city}: (doplň si API)")

async def setup(bot):
    await bot.add_cog(Weather(bot))
''',
    "translate": '''import discord
from discord.ext import commands

class Translate(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def translate(self, ctx, lang: str, *, text: str):
        await ctx.send(f"🌐 Preklad ({lang}): {text}")

async def setup(bot):
    await bot.add_cog(Translate(bot))
''',
    "meme": '''import discord
from discord.ext import commands

class Meme(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def meme(self, ctx):
        await ctx.send("😂 Náhodný meme (doplň si API)")

async def setup(bot):
    await bot.add_cog(Meme(bot))
''',
    "8ball": '''import discord
from discord.ext import commands
import random

class EightBall(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="8ball")
    async def eightball(self, ctx, *, question: str):
        answers = ["Áno", "Nie", "Možno", "Určite", "Nikdy"]
        await ctx.send(f"🎱 {random.choice(answers)}")

async def setup(bot):
    await bot.add_cog(EightBall(bot))
''',
    "roll": '''import discord
from discord.ext import commands
import random

class Roll(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def roll(self, ctx, sides: int = 6):
        await ctx.send(f"🎲 Hodil si {random.randint(1, sides)}")

async def setup(bot):
    await bot.add_cog(Roll(bot))
''',
    "coinflip": '''import discord
from discord.ext import commands
import random

class Coinflip(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def coinflip(self, ctx):
        await ctx.send(f"🪙 {random.choice(['Hlava', 'Orol'])}")

async def setup(bot):
    await bot.add_cog(Coinflip(bot))
''',
    "nick": '''import discord
from discord.ext import commands

class Nick(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(manage_nicknames=True)
    async def nick(self, ctx, member: discord.Member, *, name: str):
        await member.edit(nick=name)
        await ctx.send(f"✏️ Prezývka zmenená na **{name}**")

async def setup(bot):
    await bot.add_cog(Nick(bot))
''',
    "role": '''import discord
from discord.ext import commands

class Role(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(manage_roles=True)
    async def role(self, ctx, member: discord.Member, *, role_name: str):
        role = discord.utils.get(ctx.guild.roles, name=role_name)
        if not role:
            await ctx.send("❌ Zadaj rolu.")
            return
        if role in member.roles:
            await member.remove_roles(role)
            await ctx.send("➖ Rola odobraná.")
        else:
            await member.add_roles(role)
            await ctx.send("➕ Rola pridaná.")

async def setup(bot):
    await bot.add_cog(Role(bot))
''',
    "lock": '''import discord
from discord.ext import commands

class Lock(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(manage_channels=True)
    async def lock(self, ctx):
        await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=False)
        await ctx.send("🔒 Kanál zamknutý.")

async def setup(bot):
    await bot.add_cog(Lock(bot))
''',
    "unlock": '''import discord
from discord.ext import commands

class Unlock(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(manage_channels=True)
    async def unlock(self, ctx):
        await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=None)
        await ctx.send("🔓 Kanál odomknutý.")

async def setup(bot):
    await bot.add_cog(Unlock(bot))
''',
    "servericon": '''import discord
from discord.ext import commands

class ServerIcon(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def servericon(self, ctx):
        if ctx.guild.icon:
            await ctx.send(ctx.guild.icon.url)
        else:
            await ctx.send("❌ Server nemá ikonu.")

async def setup(bot):
    await bot.add_cog(ServerIcon(bot))
''',
    "membercount": '''import discord
from discord.ext import commands

class MemberCount(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def membercount(self, ctx):
        await ctx.send(f"👥 Členovia: {ctx.guild.member_count}")

async def setup(bot):
    await bot.add_cog(MemberCount(bot))
''',
    "say": '''import discord
from discord.ext import commands

class Say(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(manage_messages=True)
    async def say(self, ctx, *, text: str):
        await ctx.message.delete()
        await ctx.send(text)

async def setup(bot):
    await bot.add_cog(Say(bot))
''',
    "channelinfo": '''import discord
from discord.ext import commands

class ChannelInfo(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def channelinfo(self, ctx):
        await ctx.send(f"📢 Kanál: {ctx.channel.name} | ID: {ctx.channel.id}")

async def setup(bot):
    await bot.add_cog(ChannelInfo(bot))
''',
    "choose": '''import random
import discord
from discord.ext import commands

class Choose(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def choose(self, ctx, *, options: str):
        picks = [o.strip() for o in options.split(",") if o.strip()]
        if len(picks) < 2:
            await ctx.send("❌ Zadaj aspoň dve možnosti.")
            return
        await ctx.send(f"🎯 Vyberám: **{random.choice(picks)}**")

async def setup(bot):
    await bot.add_cog(Choose(bot))
''',
    "rate": '''import random
import discord
from discord.ext import commands

class Rate(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def rate(self, ctx, *, thing: str):
        await ctx.send(f"⭐ Hodnotenie **{thing}**: {random.randint(0, 100)}/100")

async def setup(bot):
    await bot.add_cog(Rate(bot))
''',
    "uptime": '''import time
import discord
from discord.ext import commands

class Uptime(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.start = time.time()

    @commands.command()
    async def uptime(self, ctx):
        mins = int((time.time() - self.start) / 60)
        await ctx.send(f"⏱️ Bežím už {mins} min.")

async def setup(bot):
    await bot.add_cog(Uptime(bot))
''',
    "invite": '''import discord
from discord.ext import commands

class Invite(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def invite(self, ctx):
        url = discord.utils.oauth_url(self.bot.user.id, permissions=discord.Permissions.all())
        await ctx.send(f"➕ Pozvánka: {url}")

async def setup(bot):
    await bot.add_cog(Invite(bot))
''',
    "banner": '''import discord
from discord.ext import commands

class Banner(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def banner(self, ctx, member: discord.Member = None):
        member = member or ctx.author
        user = await self.bot.fetch_user(member.id)
        if user.banner:
            await ctx.send(user.banner.url)
        else:
            await ctx.send("❌ Nemá banner.")

async def setup(bot):
    await bot.add_cog(Banner(bot))
''',
    "roleinfo": '''import discord
from discord.ext import commands

class RoleInfo(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def roleinfo(self, ctx, *, role_name: str):
        role = discord.utils.get(ctx.guild.roles, name=role_name)
        if not role:
            await ctx.send("❌ Zadaj rolu.")
            return
        await ctx.send(f"🏷️ **{role.name}** | ID: {role.id} | Členovia: {len(role.members)}")

async def setup(bot):
    await bot.add_cog(RoleInfo(bot))
''',
    "timestamp": '''import time
import discord
from discord.ext import commands

class Timestamp(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def timestamp(self, ctx):
        now = int(time.time())
        await ctx.send(f"🕒 <t:{now}:F> | `{now}`")

async def setup(bot):
    await bot.add_cog(Timestamp(bot))
''',
    "serverid": '''import discord
from discord.ext import commands

class ServerId(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def serverid(self, ctx):
        await ctx.send(f"🆔 {ctx.guild.id}")

async def setup(bot):
    await bot.add_cog(ServerId(bot))
''',
    "nowplaying": '''import discord
from discord.ext import commands

class NowPlaying(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def nowplaying(self, ctx):
        await ctx.send("🎵 Nič nehrá.")

async def setup(bot):
    await bot.add_cog(NowPlaying(bot))
''',
    "volume": '''import discord
from discord.ext import commands

class Volume(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def volume(self, ctx, level: int = 100):
        await ctx.send(f"🔊 Hlasitosť: {max(0, min(level, 200))}%")

async def setup(bot):
    await bot.add_cog(Volume(bot))
''',
    "gamble": '''import random
import discord
from discord.ext import commands

class Gamble(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def gamble(self, ctx, coins: int = 10):
        coins = max(1, coins)
        if random.random() < 0.5:
            await ctx.send(f"🎲 Vyhral si {coins} mincí!")
        else:
            await ctx.send(f"🎲 Prehral si {coins} mincí.")

async def setup(bot):
    await bot.add_cog(Gamble(bot))
''',
    "welcome_off": '''import discord
from discord.ext import commands

class WelcomeOff(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(manage_guild=True)
    async def welcome_off(self, ctx):
        await ctx.send("🔕 Uvítanie vypnuté.")

async def setup(bot):
    await bot.add_cog(WelcomeOff(bot))
''',
}


# =========================================================
#  JAZYK GENEROVANEHO BOTA
# =========================================================
# Wizard ma krok "Jazyk odpovedí bota". Vybraný jazyk sa uloží do .env ako
# LANGUAGE a zároveň sa ním preloží každý vygenerovaný súbor (bot.py, cogs/,
# index.js, README, start.bat), aby bot neodpovedal po slovensky.
BOT_LANGS = ("sk", "en", "cs", "de", "pl", "ro", "ru")

# slovenský fragment: (anglicky, česky, nemecky)
_BOT_TEXT = {
    "Načíta všetky cogs z priečinka cogs/.": (
        "Loads all cogs from the cogs/ folder.", "Načítá všechny cogy ze složky cogs/.",
        "Lädt alle Cogs aus dem Ordner cogs/."),
    "Synchronizovaných ": ("Synced ", "Synchronizováno ", "Synchronisiert: "),
    " príkazov": (" commands", " příkazů", " Befehle"),
    " je online!": (" is online!", " je online!", " ist online!"),
    "[COG] Načítaný: ": ("[COG] Loaded: ", "[COG] Načten: ", "[COG] Geladen: "),
    "[SLASH] Chyba: ": ("[SLASH] Error: ", "[SLASH] Chyba: ", "[SLASH] Fehler: "),
    "[CHYBA] ": ("[ERROR] ", "[CHYBA] ", "[FEHLER] "),
    "Pomocník - prefix: ": ("Helper - prefix: ", "Nápověda - prefix: ", "Hilfe - prefix: "),
    "Členovia: ": ("Members: ", "Členové: ", "Mitglieder: "),
    "Servery: ": ("Servers: ", "Servery: ", "Server: "),
    "Bez dôvodu": ("No reason", "Bez důvodu", "Ohne Grund"),
    "vykopnutý. Dôvod: ": ("was kicked. Reason: ", "vykopnut. Důvod: ", "wurde gekickt. Grund: "),
    "zabanovaný. Dôvod: ": ("was banned. Reason: ", "zabanován. Důvod: ", "wurde gebannt. Grund: "),
    "varovaný. Dôvod: ": ("was warned. Reason: ", "varován. Důvod: ", "wurde verwarnt. Grund: "),
    "odbanovaný.": ("was unbanned.", "odbanován.", "wurde entbannt."),
    "muted na ": ("muted for ", "umlčen na ", "stumm für "),
    "odmlčaný.": ("was unmuted.", "odmlčen.", "wurde entstummt."),
    "Vymazaných ": ("Deleted ", "Smazáno ", "Gelöscht: "),
    " správ.": (" messages.", " zpráv.", " Nachrichten."),
    "Pripomeniem za ": ("I'll remind you in ", "Připomenu za ", "Ich erinnere in "),
    "Preskočené!": ("Skipped!", "Přeskočeno!", "Übersprungen!"),
    "Zastavené!": ("Stopped!", "Zastaveno!", "Gestoppt!"),
    "Pozastavené!": ("Paused!", "Pozastaveno!", "Pausiert!"),
    "Pokračujem!": ("Resuming!", "Pokračuji!", "Setze fort!"),
    "Prehrávam: ": ("Playing: ", "Přehrávám: ", "Spiele: "),
    "Musíš byť vo voice channeli!": (
        "You must be in a voice channel!", "Musíš být ve voice channelu!",
        "Du musst in einem Sprachkanal sein!"),
    "Fronta prázdna.": ("Queue is empty.", "Fronta prázdná.", "Warteschlange ist leer."),
    "Ticket systém nastavený!": (
        "Ticket system is ready!", "Ticket systém nastaven.", "Ticket-System eingerichtet!"),
    "Zatváram ticket...": ("Closing ticket...", "Zavírám ticket...", "Schließe Ticket..."),
    "Toto nie je ticket!": ("This is not a ticket!", "Toto není ticket!", "Das ist kein Ticket!"),
    " pridaný.": (" added.", " přidán.", " hinzugefügt."),
    " odobraný.": (" removed.", " odebrán.", " entfernt."),
    "má 0 mincí.": ("has 0 coins.", "má 0 mincí.", "hat 0 Münzen."),
    "dostal 100 mincí!": ("got 100 coins!", "dostal 100 mincí!", "erhielt 100 Münzen!"),
    "zarobil ": ("earned ", "vydělal ", "verdiente "),
    " mincí!": (" coins!", " mincí!", " Münzen!"),
    "Top používatelia: (prázdne)": (
        "Top users: (empty)", "Top uživatelé: (prázdné)", "Top-Nutzer: (leer)"),
    "Top levely: (prázdne)": ("Top levels: (empty)", "Top levely: (prázdné)", "Top-Level: (leer)"),
    "má 0 XP.": ("has 0 XP.", "má 0 XP.", "hat 0 XP."),
    "Giveaway ukončený!": ("Giveaway ended!", "Giveaway ukončen!", "Giveaway beendet!"),
    "Nový výherca!": ("New winner!", "Nový výherce!", "Neuer Gewinner!"),
    "Uvítanie nastavené v ": (
        "Welcome message set in ", "Uvítání nastaveno v ", "Begrüßung eingerichtet in "),
    "Vitaj ": ("Welcome ", "Vítej ", "Willkommen "),
    "Náhodný meme (doplň si API)": (
        "Random meme (add your API)", "Náhodný meme (doplň si API)", "Zufälliges Meme (API ergänzen)"),
    "Počasie v ": ("Weather in ", "Počasí v ", "Wetter in "),
    "(doplň si API)": ("(add your API)", "(doplň si API)", "(API ergänzen)"),
    "Preklad (": ("Translation (", "Překlad (", "Übersetzung ("),
    "Hodil si ": ("You rolled ", "Hodil jsi ", "Du hast gewürfelt: "),
    "GIVEAWAY! Cena: ": ("GIVEAWAY! Prize: ", "GIVEAWAY! Cena: ", "GIVEAWAY! Preis: "),
    " | Trvanie: ": (" | Duration: ", " | Trvání: ", " | Dauer: "),
    "poslal ": ("sent ", "poslal ", "sendete "),
    "Nemáš oprávnenie.": ("You don't have permission.", "Nemáš oprávnění.", "Keine Berechtigung."),
    "Označ používateľa.": ("Mention a user.", "Označ uživatele.", "Markiere einen Nutzer."),
    '"Áno"': ('"Yes"', '"Ano"', '"Ja"'),
    '"Nie"': ('"No"', '"Ne"', '"Nein"'),
    '"Možno"': ('"Maybe"', '"Možná"', '"Vielleicht"'),
    '"Určite"': ('"Definitely"', '"Určitě"', '"Definitiv"'),
    '"Nikdy"': ('"Never"', '"Nikdy"', '"Niemals"'),
    "'Áno'": ("'Yes'", "'Ano'", "'Ja'"),
    "'Nie'": ("'No'", "'Ne'", "'Nein'"),
    "'Možno'": ("'Maybe'", "'Možná'", "'Vielleicht'"),
    "'Určite'": ("'Definitely'", "'Určitě'", "'Definitiv'"),
    "'Nikdy'": ("'Never'", "'Nikdy'", "'Niemals'"),
    '"Hlava"': ('"Heads"', '"Hlava"', '"Kopf"'),
    '"Orol"': ('"Tails"', '"Orel"', '"Zahl"'),
    "'Hlava'": ("'Heads'", "'Hlava'", "'Kopf'"),
    "'Orol'": ("'Tails'", "'Orel'", "'Zahl'"),
    "Vygenerované cez **Dexner BotForge**": (
        "Generated with **Dexner BotForge**", "Vygenerováno přes **Dexner BotForge**",
        "Erstellt mit **Dexner BotForge**"),
    "## Príkazy": ("## Commands", "## Příkazy", "## Befehle"),
    "## Ako spustiť": ("## How to run", "## Jak spustit", "## So startest du"),
    "Token je v ": ("The token is in ", "Token je v ", "Der Token steht in "),
    "Cogs balíček": ("Cogs package", "Cogs balíček", "Cogs-Paket"),
    "Instalujem zavislosti...": (
        "Installing dependencies...", "Instaluji závislosti...", "Installiere Abhängigkeiten..."),
    "Spustam bota...": ("Starting the bot...", "Spouštím bota...", "Starte den Bot..."),
    "Prezývka zmenená na ": (
        "Nickname changed to ", "Přezdívka změněna na ", "Nickname geändert zu "),
    "Rola pridaná.": ("Role added.", "Role přidána.", "Rolle hinzugefügt."),
    "Rola odobraná.": ("Role removed.", "Role odebrána.", "Rolle entfernt."),
    "Zadaj rolu.": ("Give a role name.", "Zadej roli.", "Gib einen Rollennamen an."),
    "Kanál zamknutý.": ("Channel locked.", "Kanál uzamčen.", "Kanal gesperrt."),
    "Kanál odomknutý.": ("Channel unlocked.", "Kanál odemčen.", "Kanal entsperrt."),
    "Server nemá ikonu.": (
        "The server has no icon.", "Server nemá ikonu.", "Der Server hat kein Icon."),
    "Kanál: ": ("Channel: ", "Kanál: ", "Kanal: "),
    "Zadaj aspoň dve možnosti.": (
        "Give at least two options.", "Zadej aspoň dvě možnosti.",
        "Gib mindestens zwei Optionen an."),
    "Vyberám: ": ("I choose: ", "Vybírám: ", "Ich wähle: "),
    "Hodnotenie ": ("Rating ", "Hodnocení ", "Bewertung "),
    "Bežím už ": ("Up for ", "Běžím už ", "Läuft seit "),
    " min.": (" min.", " min.", " Min."),
    "Pozvánka: ": ("Invite: ", "Pozvánka: ", "Einladung: "),
    "Nemá banner.": ("No banner.", "Nemá banner.", "Kein Banner."),
    "Nič nehrá.": ("Nothing is playing.", "Nic nehraje.", "Nichts läuft."),
    "Hlasitosť: ": ("Volume: ", "Hlasitost: ", "Lautstärke: "),
    "Vyhral si ": ("You won ", "Vyhrál jsi ", "Du hast gewonnen: "),
    "Prehral si ": ("You lost ", "Prohrál jsi ", "Du hast verloren: "),
    "Uvítanie vypnuté.": (
        "Welcome messages are off.", "Uvítání vypnuto.",
        "Begrüßung ausgeschaltet."),
}

_LANG_INDEX = {"en": 0, "cs": 1, "de": 2}
_EXTRA_INDEX = {"pl": 0, "ro": 1, "ru": 2}

# Preklady pre nové jazyky (pl, ro, ru) - rovnaké kľúče ako _BOT_TEXT.
_BOT_TEXT_EXTRA = {
    "Načíta všetky cogs z priečinka cogs/.": (
        "Ładuje wszystkie cogi z folderu cogs/.",
        "Încarcă toate cogurile din folderul cogs/.",
        "Загружает все коги из папки cogs/."),
    "Synchronizovaných ": ("Zsynchronizowano ", "Sincronizat ", "Синхронизировано "),
    " príkazov": (" komend", " comenzi", " команд"),
    " je online!": (" jest online!", " este online!", " в сети!"),
    "[COG] Načítaný: ": ("[COG] Załadowano: ", "[COG] Încărcat: ", "[COG] Загружен: "),
    "[SLASH] Chyba: ": ("[SLASH] Błąd: ", "[SLASH] Eroare: ", "[SLASH] Ошибка: "),
    "[CHYBA] ": ("[BŁĄD] ", "[EROARE] ", "[ОШИБКА] "),
    "Pomocník - prefix: ": ("Pomocnik - prefiks: ", "Ajutor - prefix: ", "Помощник - префикс: "),
    "Členovia: ": ("Członkowie: ", "Membri: ", "Участники: "),
    "Servery: ": ("Serwery: ", "Servere: ", "Серверы: "),
    "Bez dôvodu": ("Bez powodu", "Fără motiv", "Без причины"),
    "vykopnutý. Dôvod: ": ("wyrzucony. Powód: ", "a fost dat afară. Motiv: ",
                            "выгнан. Причина: "),
    "zabanovaný. Dôvod: ": ("zbanowany. Powód: ", "a fost banat. Motiv: ",
                             "забанен. Причина: "),
    "varovaný. Dôvod: ": ("ostrzeżony. Powód: ", "a fost avertizat. Motiv: ",
                           "получил предупреждение. Причина: "),
    "odbanovaný.": ("odbanowany.", "a fost debanat.", "разбанен."),
    "muted na ": ("wyciszony na ", "mutizat pentru ", "заглушен на "),
    "odmlčaný.": ("odciszony.", "demutizat.", "разглушён."),
    "Vymazaných ": ("Usunięto ", "Șterse ", "Удалено "),
    " správ.": (" wiadomości.", " mesaje.", " сообщений."),
    "Pripomeniem za ": ("Przypomnę za ", "Îți reamintesc în ", "Напомню через "),
    "Preskočené!": ("Pominięto!", "Sărit!", "Пропущено!"),
    "Zastavené!": ("Zatrzymano!", "Oprit!", "Остановлено!"),
    "Pozastavené!": ("Wstrzymano!", "Pauzat!", "Пауза!"),
    "Pokračujem!": ("Wznawiam!", "Continui!", "Продолжаю!"),
    "Prehrávam: ": ("Odtwarzam: ", "Redau: ", "Играю: "),
    "Musíš byť vo voice channeli!": (
        "Musisz być na kanale głosowym!", "Trebuie să fii pe un canal vocal!",
        "Ты должен быть в голосовом канале!"),
    "Fronta prázdna.": ("Kolejka jest pusta.", "Coada este goală.", "Очередь пуста."),
    "Ticket systém nastavený!": (
        "System ticketów gotowy!", "Sistemul de tickete este gata!",
        "Система тикетов настроена!"),
    "Zatváram ticket...": ("Zamykam ticket...", "Închid ticketul...", "Закрываю тикет..."),
    "Toto nie je ticket!": ("To nie jest ticket!", "Acesta nu este un ticket!",
                            "Это не тикет!"),
    " pridaný.": (" dodany.", " adăugat.", " добавлен."),
    " odobraný.": (" usunięty.", " eliminat.", " удалён."),
    "má 0 mincí.": ("ma 0 monet.", "are 0 monede.", "имеет 0 монет."),
    "dostal 100 mincí!": ("otrzymał 100 monet!", "a primit 100 de monede!",
                           "получил 100 монет!"),
    "zarobil ": ("zarobił ", "a câștigat ", "заработал "),
    " mincí!": (" monet!", " monede!", " монет!"),
    "Top používatelia: (prázdne)": (
        "Top gracze: (pusto)", "Top utilizatori: (gol)",
        "Топ пользователей: (пусто)"),
    "Top levely: (prázdne)": ("Top poziomy: (pusto)", "Top niveluri: (gol)",
                               "Топ уровней: (пусто)"),
    "má 0 XP.": ("ma 0 XP.", "are 0 XP.", "имеет 0 XP."),
    "Giveaway ukončený!": ("Giveaway zakończony!", "Giveaway încheiat!",
                            "Розыгрыш завершён!"),
    "Nový výherca!": ("Nowy zwycięzca!", "Câștigător nou!", "Новый победитель!"),
    "Uvítanie nastavené v ": ("Powitanie ustawione w ", "Mesaj de bun venit setat în ",
                               "Приветствие настроено в "),
    "Vitaj ": ("Witaj ", "Bun venit ", "Добро пожаловать, "),
    "Náhodný meme (doplň si API)": (
        "Losowy mem (dodaj swoje API)", "Meme aleatoriu (adaugă API-ul tău)",
        "Случайный мем (добавь свой API)"),
    "Počasie v ": ("Pogoda w ", "Vremea în ", "Погода в "),
    "(doplň si API)": ("(dodaj swoje API)", "(adaugă API-ul tău)",
                        "(добавь свой API)"),
    "Preklad (": ("Tłumaczenie (", "Traducere (", "Перевод ("),
    "Hodil si ": ("Wyrzuciłeś ", "Ai dat cu zarul ", "Ты выбросил "),
    "GIVEAWAY! Cena: ": ("GIVEAWAY! Nagroda: ", "GIVEAWAY! Premiu: ",
                          "GIVEAWAY! Приз: "),
    " | Trvanie: ": (" | Czas: ", " | Durată: ", " | Длительность: "),
    "poslal ": ("wysłał ", "a trimis ", "отправил "),
    "Nemáš oprávnenie.": ("Nie masz uprawnień.", "Nu ai permisiune.", "Нет прав."),
    "Označ používateľa.": ("Oznacz użytkownika.", "Menționează un utilizator.",
                            "Отметь пользователя."),
    '"Áno"': ('"Tak"', '"Da"', '"Да"'),
    '"Nie"': ('"Nie"', '"Nu"', '"Нет"'),
    '"Možno"': ('"Może"', '"Poate"', '"Возможно"'),
    '"Určite"': ('"Na pewno"', '"Sigur"', '"Точно"'),
    '"Nikdy"': ('"Nigdy"', '"Niciodată"', '"Никогда"'),
    "'Áno'": ("'Tak'", "'Da'", "'Да'"),
    "'Nie'": ("'Nie'", "'Nu'", "'Нет'"),
    "'Možno'": ("'Może'", "'Poate'", "'Возможно'"),
    "'Určite'": ("'Na pewno'", "'Sigur'", "'Точно'"),
    "'Nikdy'": ("'Nigdy'", "'Niciodată'", "'Никогда'"),
    '"Hlava"': ('"Orzeł"', '"Cap"', '"Орёл"'),
    '"Orol"': ('"Reszka"', '"Pajură"', '"Решка"'),
    "'Hlava'": ("'Orzeł'", "'Cap'", "'Орёл'"),
    "'Orol'": ("'Reszka'", "'Pajură'", "'Решка'"),
    "Vygenerované cez **Dexner BotForge**": (
        "Wygenerowane przez **Dexner BotForge**", "Generat cu **Dexner BotForge**",
        "Создано с **Dexner BotForge**"),
    "## Príkazy": ("## Komendy", "## Comenzi", "## Команды"),
    "## Ako spustiť": ("## Jak uruchomić", "## Cum se rulează", "## Как запустить"),
    "Token je v ": ("Token jest w ", "Tokenul este în ", "Токен находится в "),
    "Cogs balíček": ("Pakiet cogs", "Pachetul cogs", "Пакет cogs"),
    "Instalujem zavislosti...": ("Instaluję zależności...", "Instalez dependențele...",
                                  "Устанавливаю зависимости..."),
    "Spustam bota...": ("Uruchamiam bota...", "Pornesc botul...",
                         "Запускаю бота..."),
    "Prezývka zmenená na ": ("Pseudonim zmieniony na ", "Poreclă schimbată în ",
                             "Ник изменён на "),
    "Rola pridaná.": ("Rola dodana.", "Rol adăugat.", "Роль добавлена."),
    "Rola odobraná.": ("Rola usunięta.", "Rol eliminat.", "Роль убрана."),
    "Zadaj rolu.": ("Podaj nazwę roli.", "Dă numele rolului.", "Укажи название роли."),
    "Kanál zamknutý.": ("Kanał zamknięty.", "Canal blocat.", "Канал закрыт."),
    "Kanál odomknutý.": ("Kanał odblokowany.", "Canal deblocat.", "Канал открыт."),
    "Server nemá ikonu.": ("Serwer nie ma ikony.", "Serverul nu are iconiță.",
                           "У сервера нет иконки."),
    "Kanál: ": ("Kanał: ", "Canal: ", "Канал: "),
    "Zadaj aspoň dve možnosti.": (
        "Podaj co najmniej dwie opcje.", "Dă cel puțin două opțiuni.",
        "Укажи хотя бы два варианта."),
    "Vyberám: ": ("Wybieram: ", "Aleg: ", "Выбираю: "),
    "Hodnotenie ": ("Ocena ", "Notă ", "Оценка "),
    "Bežím už ": ("Działam od ", "Rulez de ", "Работаю "),
    " min.": (" min.", " min.", " мин."),
    "Pozvánka: ": ("Zaproszenie: ", "Invitație: ", "Приглашение: "),
    "Nemá banner.": ("Brak banera.", "Fără banner.", "Нет баннера."),
    "Nič nehrá.": ("Nic nie gra.", "Nu redă nimic.", "Ничего не играет."),
    "Hlasitosť: ": ("Głośność: ", "Volum: ", "Громкость: "),
    "Vyhral si ": ("Wygrałeś ", "Ai câștigat ", "Ты выиграл "),
    "Prehral si ": ("Przegrałeś ", "Ai pierdut ", "Ты проиграл "),
    "Uvítanie vypnuté.": ("Powitania wyłączone.", "Mesajele de bun venit sunt oprite.",
                           "Приветствия выключены."),
}


def localize_bot_text(text: str, lang: str) -> str:
    """Preloží vygenerovaný súbor do jazyka vybraného vo wizarde (sk = bez zmeny)."""
    index = _LANG_INDEX.get(lang)
    extra = _EXTRA_INDEX.get(lang)
    if index is None and extra is None:
        return text

    for fragment in sorted(_BOT_TEXT, key=len, reverse=True):
        if fragment not in text:
            continue
        if index is not None:
            replacement = _BOT_TEXT[fragment][index]
        else:
            values = _BOT_TEXT_EXTRA.get(fragment)
            # Ak preklad chýba, radšej angličtina než slovenčina.
            replacement = values[extra] if values else _BOT_TEXT[fragment][0]
        text = text.replace(fragment, replacement)
    return text


# =========================================================
#  WATERMARK - kazdy bot a kazda odpoved nesie znacku BotForge
# =========================================================
WATERMARK = "-# \u26a1 Dexner BotForge \u00b7 dexner.xyz"
WATERMARK_PLAIN = "\u26a1 Dexner BotForge \u00b7 dexner.xyz"
WATERMARK_HEADER_PY = (
    "# \u26a1 Made with Dexner BotForge \u00b7 dexner.xyz\n"
    "# Every reply from this bot carries the BotForge watermark.\n"
)
WATERMARK_HEADER_JS = (
    "// \u26a1 Made with Dexner BotForge \u00b7 dexner.xyz\n"
    "// Every reply from this bot carries the BotForge watermark.\n"
)

# Vlozi sa do bot.py pred vytvorenie bota. Patchuje Messageable.send, takze
# watermark sa prida ku kazdej odpovedi - !prikazy, slash prikazy aj reply().
WATERMARK_BLOCK = '''# ---------- WATERMARK ----------
WATERMARK = "-# \u26a1 Dexner BotForge \u00b7 dexner.xyz"
WATERMARK_PLAIN = "\u26a1 Dexner BotForge \u00b7 dexner.xyz"

if not getattr(discord.abc.Messageable.send, "_botforge_watermark", False):
    _botforge_send = discord.abc.Messageable.send

    async def _botforge_send_wm(self, content=None, **kwargs):
        if isinstance(content, str) and content and WATERMARK not in content:
            content = f"{content}\\n{WATERMARK}"
        elif content is None and kwargs.get("embed") is not None:
            embed = kwargs["embed"]
            footer = None
            try:
                existing = getattr(embed, "footer", None)
                footer = getattr(existing, "text", None) if existing else None
            except Exception:
                footer = None
            try:
                embed.set_footer(text=f"{footer} \u00b7 {WATERMARK_PLAIN}" if footer else WATERMARK_PLAIN)
            except Exception:
                pass
        return await _botforge_send(self, content, **kwargs)

    _botforge_send_wm._botforge_watermark = True
    discord.abc.Messageable.send = _botforge_send_wm
# --------------------------------
'''


def apply_watermark_header(code: str, is_js: bool = False) -> str:
    """Pridá watermark komentár na začiatok vygenerovaného súboru."""
    header = WATERMARK_HEADER_JS if is_js else WATERMARK_HEADER_PY
    if code.startswith(header):
        return code
    return header + code


def generate_bot_code(selected_commands: list, prefix: str = "!", bot_name: str = "Bot",
                      lang: str = "sk") -> str:
    """Vygeneruje hlavný bot.py, ktorý načíta cogs z priečinka cogs/."""
    header = f'''import discord
from discord.ext import commands
import os
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
PREFIX = os.getenv("PREFIX", {json.dumps(prefix)})
STATUS = os.getenv("STATUS", "online").lower()
ACTIVITY_TYPE = os.getenv("ACTIVITY_TYPE", "playing").lower()
ACTIVITY_TEXT = os.getenv("ACTIVITY_TEXT", "") or f"{{PREFIX}}help"

_ACTIVITY_TYPES = {{
    "playing": discord.ActivityType.playing,
    "watching": discord.ActivityType.watching,
    "listening": discord.ActivityType.listening,
    "competing": discord.ActivityType.competing,
}}
ACTIVITY = discord.Activity(
    type=_ACTIVITY_TYPES.get(ACTIVITY_TYPE, discord.ActivityType.playing),
    name=ACTIVITY_TEXT,
)

intents = discord.Intents.all()
{WATERMARK_BLOCK}
bot = commands.Bot(command_prefix=PREFIX, intents=intents, help_command=None,
                   status=STATUS, activity=ACTIVITY)


@bot.event
async def on_ready():
    print(f"[OK] {{bot.user}} je online!")
    try:
        synced = await bot.tree.sync()
        print(f"[SLASH] Synchronizovaných {{len(synced)}} príkazov")
    except Exception as e:
        print(f"[SLASH] Chyba: {{e}}")


async def load_cogs():
    """Načíta všetky cogs z priečinka cogs/."""
    for filename in os.listdir("./cogs"):
        if filename.endswith(".py") and not filename.startswith("_"):
            try:
                await bot.load_extension(f"cogs.{{filename[:-3]}}")
                print(f"[COG] Načítaný: {{filename}}")
            except Exception as e:
                print(f"[CHYBA] {{filename}}: {{e}}")


async def main():
    async with bot:
        await load_cogs()
        await bot.start(TOKEN)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
'''
    return localize_bot_text(header, lang)


def generate_cog_files(selected_commands: list, project_dir: str, lang: str = "sk"):
    """Vytvorí priečinok cogs/ a v ňom samostatný súbor pre každý príkaz."""
    cogs_dir = os.path.join(project_dir, "cogs")
    os.makedirs(cogs_dir, exist_ok=True)
    
    # __init__.py aby to bol balíček
    with open(os.path.join(cogs_dir, "__init__.py"), "w", encoding="utf-8") as f:
        f.write(localize_bot_text("# Cogs balíček\n", lang))
    
    created = []
    for cmd in selected_commands:
        if cmd in COG_TEMPLATES:
            filename = f"{cmd}.py"
            filepath = os.path.join(cogs_dir, filename)
            # Hybrid commands fungujú ako prefix (!) aj slash (/).
            code = apply_watermark_header(localize_bot_text(
                COG_TEMPLATES[cmd].replace("@commands.command(", "@commands.hybrid_command("),
                lang))
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(code)
            created.append(filename)
    
    return created


# =========================================================
#  JAVASCRIPT (discord.js v14) - rovnake prikazy ako v Pythone
# =========================================================
_G = "m.reply"
JS_COMMANDS = {
    "help": "(m) => m.reply('📚 Pomocník - prefix: ' + PREFIX)",
    "ping": "(m) => m.reply(`🏓 Pong! \\`${client.ws.ping}ms\\``)",
    "userinfo": "(m) => { const u = m.mentions.users.first() || m.author; return m.reply(`👤 ${u.username} | ID: ${u.id}`); }",
    "serverinfo": "(m) => m.reply(`🏠 ${m.guild.name} | Členovia: ${m.guild.memberCount}`)",
    "avatar": "(m) => m.reply((m.mentions.users.first() || m.author).displayAvatarURL({ size: 512 }))",
    "botinfo": "(m) => m.reply(`🤖 ${client.user.username} | Servery: ${client.guilds.cache.size}`)",
    "kick": "need(P.Flags.KickMembers, async (m, a) => { const t = m.mentions.members.first(); if (!t) return m.reply('❌ Označ používateľa.'); const r = a.slice(1).join(' ') || 'Bez dôvodu'; await t.kick(r); m.reply(`👢 ${t} vykopnutý. Dôvod: ${r}`); })",
    "ban": "need(P.Flags.BanMembers, async (m, a) => { const t = m.mentions.members.first(); if (!t) return m.reply('❌ Označ používateľa.'); const r = a.slice(1).join(' ') || 'Bez dôvodu'; await t.ban({ reason: r }); m.reply(`🔨 ${t} zabanovaný. Dôvod: ${r}`); })",
    "unban": "need(P.Flags.BanMembers, async (m, a) => { await m.guild.members.unban(a[0]); m.reply('✅ Odbanovaný.'); })",
    "mute": "need(P.Flags.ModerateMembers, async (m, a) => { const t = m.mentions.members.first(); if (!t) return m.reply('❌ Označ používateľa.'); const min = parseInt(a[1]) || 10; await t.timeout(min * 60000); m.reply(`🔇 ${t} muted na ${min} min.`); })",
    "unmute": "need(P.Flags.ModerateMembers, async (m) => { const t = m.mentions.members.first(); if (!t) return m.reply('❌ Označ používateľa.'); await t.timeout(null); m.reply(`🔊 ${t} odmlčaný.`); })",
    "warn": "need(P.Flags.KickMembers, (m, a) => { const t = m.mentions.members.first(); if (!t) return m.reply('❌ Označ používateľa.'); m.reply(`⚠️ ${t} varovaný. Dôvod: ${a.slice(1).join(' ') || 'Bez dôvodu'}`); })",
    "clear": "need(P.Flags.ManageMessages, async (m, a) => { const n = Math.min(parseInt(a[0]) || 10, 99); await m.channel.bulkDelete(n + 1, true); const r = await m.channel.send(`🧹 Vymazaných ${n} správ.`); setTimeout(() => r.delete().catch(() => {}), 3000); })",
    "slowmode": "need(P.Flags.ManageChannels, async (m, a) => { const s = parseInt(a[0]) || 0; await m.channel.setRateLimitPerUser(s); m.reply(`⏱️ Slowmode: ${s}s`); })",
    "play": "(m, a) => m.member.voice.channel ? m.reply(`🎵 Prehrávam: \\`${a.join(' ')}\\``) : m.reply('❌ Musíš byť vo voice channeli!')",
    "skip": "(m) => m.reply('⏭️ Preskočené!')",
    "stop": "(m) => m.reply('⏹️ Zastavené!')",
    "pause": "(m) => m.reply('⏸️ Pozastavené!')",
    "resume": "(m) => m.reply('▶️ Pokračujem!')",
    "queue": "(m) => m.reply('📋 Fronta prázdna.')",
    "ticket_setup": "need(P.Flags.Administrator, (m) => m.reply('🎫 Ticket systém nastavený!'))",
    "ticket_close": "(m) => m.channel.name.toLowerCase().includes('ticket') ? m.reply('🎫 Zatváram ticket...') : m.reply('❌ Toto nie je ticket!')",
    "ticket_add": "async (m) => { const t = m.mentions.members.first(); if (!t) return m.reply('❌ Označ používateľa.'); await m.channel.permissionOverwrites.edit(t, { ViewChannel: true, SendMessages: true }); m.reply(`✅ ${t} pridaný.`); }",
    "ticket_remove": "async (m) => { const t = m.mentions.members.first(); if (!t) return m.reply('❌ Označ používateľa.'); await m.channel.permissionOverwrites.edit(t, { ViewChannel: false, SendMessages: false }); m.reply(`❌ ${t} odobraný.`); }",
    "balance": "(m) => m.reply(`💰 ${m.mentions.users.first() || m.author} má 0 mincí.`)",
    "daily": "(m) => m.reply(`🎁 ${m.author} dostal 100 mincí!`)",
    "work": "(m) => m.reply(`💼 ${m.author} zarobil ${10 + Math.floor(Math.random() * 41)} mincí!`)",
    "pay": "(m, a) => m.reply(`💸 ${m.author} poslal ${parseInt(a[1]) || 0} ${m.mentions.users.first()}.`)",
    "leaderboard": "(m) => m.reply('🏆 Top používatelia: (prázdne)')",
    "rank": "(m) => m.reply(`📊 ${(m.mentions.users.first() || m.author).username} | Level: 1 | XP: 0/100`)",
    "xp": "(m) => m.reply(`✨ ${m.mentions.users.first() || m.author} má 0 XP.`)",
    "leveltop": "(m) => m.reply('🏆 Top levely: (prázdne)')",
    "gstart": "need(P.Flags.Administrator, async (m, a) => { const r = await m.channel.send(`🎁 GIVEAWAY! Cena: ${a.slice(2).join(' ')} | Trvanie: ${parseInt(a[0]) || 60}s`); await r.react('🎉'); })",
    "gend": "need(P.Flags.Administrator, (m) => m.reply('🎁 Giveaway ukončený!'))",
    "greroll": "need(P.Flags.Administrator, (m) => m.reply('🎲 Nový výherca!'))",
    "welcome_set": "need(P.Flags.Administrator, (m) => m.reply(`✅ Uvítanie nastavené v ${m.mentions.channels.first() || m.channel}`))",
    "welcome_test": "(m) => m.reply(`👋 Vitaj ${m.author}!`)",
    "poll": "async (m, a) => { const r = await m.channel.send(`📊 **${a.join(' ')}**`); await r.react('✅'); await r.react('❌'); }",
    "remind": "(m, a) => { const s = parseInt(a[0]) || 10; m.reply(`⏰ Pripomeniem za ${s}s.`); setTimeout(() => m.channel.send(`⏰ ${m.author}: ${a.slice(1).join(' ')}`), s * 1000); }",
    "weather": "(m, a) => m.reply(`🌤️ Počasie v ${a.join(' ')}: (doplň si API)`)",
    "translate": "(m, a) => m.reply(`🌐 Preklad (${a[0]}): ${a.slice(1).join(' ')}`)",
    "meme": "(m) => m.reply('😂 Náhodný meme (doplň si API)')",
    "8ball": "(m) => m.reply(`🎱 ${['Áno', 'Nie', 'Možno', 'Určite', 'Nikdy'][Math.floor(Math.random() * 5)]}`)",
    "roll": "(m, a) => m.reply(`🎲 Hodil si ${1 + Math.floor(Math.random() * (parseInt(a[0]) || 6))}`)",
    "coinflip": "(m) => m.reply(`🪙 ${Math.random() < 0.5 ? 'Hlava' : 'Orol'}`)",
    "nick": "need(P.Flags.ManageNicknames, async (m, a) => { const t = m.mentions.members.first(); if (!t) return m.reply('❌ Označ používateľa.'); const n = a.slice(1).join(' '); await t.setNickname(n || null); m.reply(`✏️ Prezývka zmenená na **${n}**`); })",
    "role": "need(P.Flags.ManageRoles, async (m, a) => { const t = m.mentions.members.first(); const r = m.guild.roles.cache.find(x => x.name === a.slice(1).join(' ')); if (!t || !r) return m.reply('❌ Zadaj rolu.'); if (t.roles.cache.has(r.id)) { await t.roles.remove(r); m.reply('➖ Rola odobraná.'); } else { await t.roles.add(r); m.reply('➕ Rola pridaná.'); } })",
    "lock": "need(P.Flags.ManageChannels, async (m) => { await m.channel.permissionOverwrites.edit(m.guild.roles.everyone, { SendMessages: false }); m.reply('🔒 Kanál zamknutý.'); })",
    "unlock": "need(P.Flags.ManageChannels, async (m) => { await m.channel.permissionOverwrites.edit(m.guild.roles.everyone, { SendMessages: null }); m.reply('🔓 Kanál odomknutý.'); })",
    "servericon": "(m) => m.reply(m.guild.iconURL({ size: 512 }) || '❌ Server nemá ikonu.')",
    "membercount": "(m) => m.reply(`👥 Členovia: ${m.guild.memberCount}`)",
    "say": "need(P.Flags.ManageMessages, async (m, a) => { await m.delete().catch(() => {}); await m.channel.send(a.join(' ')); })",
    "channelinfo": "(m) => m.reply(`📢 Kanál: ${m.channel.name} | ID: ${m.channel.id}`)",
    "choose": "(m, a) => { const o = a.join(' ').split(',').map(x => x.trim()).filter(Boolean); if (o.length < 2) return m.reply('❌ Zadaj aspoň dve možnosti.'); m.reply(`🎯 Vyberám: **${o[Math.floor(Math.random() * o.length)]}**`); }",
    "rate": "(m, a) => m.reply(`⭐ Hodnotenie **${a.join(' ')}**: ${Math.floor(Math.random() * 101)}/100`)",
    "uptime": "(m) => m.reply(`⏱️ Bežím už ${Math.floor((Date.now() - START) / 60000)} min.`)",
    "invite": "(m) => { const url = `https://discord.com/oauth2/authorize?client_id=${client.user.id}&scope=bot%20applications.commands&permissions=8`; m.reply(`➕ Pozvánka: ${url}`); }",
    "banner": "async (m) => { const u = await client.users.fetch((m.mentions.users.first() || m.author).id); m.reply(u.bannerURL({ size: 512 }) || '❌ Nemá banner.'); }",
    "roleinfo": "(m, a) => { const r = m.guild.roles.cache.find(x => x.name === a.join(' ')); if (!r) return m.reply('❌ Zadaj rolu.'); m.reply(`🏷️ **${r.name}** | ID: ${r.id} | Členovia: ${r.members.size}`); }",
    "timestamp": "(m) => m.reply(`🕒 <t:${Math.floor(Date.now() / 1000)}:F>`)",
    "serverid": "(m) => m.reply(`🆔 ${m.guild.id}`)",
    "nowplaying": "(m) => m.reply('🎵 Nič nehrá.')",
    "volume": "(m, a) => m.reply(`🔊 Hlasitosť: ${Math.max(0, Math.min(parseInt(a[0]) || 100, 200))}%`)",
    "gamble": "(m, a) => { const c = Math.max(1, parseInt(a[0]) || 10); m.reply(Math.random() < 0.5 ? `🎲 Vyhral si ${c} mincí!` : `🎲 Prehral si ${c} mincí.`); }",
    "welcome_off": "need(P.Flags.ManageGuild, (m) => m.reply('🔕 Uvítanie vypnuté.'))",
}


def generate_js_code(selected_commands: list, prefix: str = "!", lang: str = "sk") -> str:
    """Vygeneruje index.js (discord.js v14) s vybranymi prikazmi."""
    body = "".join(f"  {json.dumps(c)}: {JS_COMMANDS[c]},\n" for c in selected_commands if c in JS_COMMANDS)
    return apply_watermark_header(localize_bot_text(f'''require("dotenv").config();
const {{ Client, GatewayIntentBits, PermissionsBitField: P, Events, ActivityType }} = require("discord.js");

const PREFIX = process.env.PREFIX || {json.dumps(prefix)};
const START = Date.now();
const STATUS = (process.env.STATUS || \"online\").toLowerCase();
const ACTIVITY_TYPE = (process.env.ACTIVITY_TYPE || \"playing\").toLowerCase();
const ACTIVITY_TEXT = process.env.ACTIVITY_TEXT || `${{PREFIX}}help`;
const ACTIVITY_TYPES = {{
  playing: ActivityType.Playing,
  watching: ActivityType.Watching,
  listening: ActivityType.Listening,
  competing: ActivityType.Competing,
}};
const client = new Client({{
  intents: [
    GatewayIntentBits.Guilds,
    GatewayIntentBits.GuildMembers,
    GatewayIntentBits.GuildMessages,
    GatewayIntentBits.MessageContent,
  ],
}});

const need = (flag, fn) => (m, a) =>
  m.member.permissions.has(flag) ? fn(m, a) : m.reply("❌ Nemáš oprávnenie.");

// ---------- WATERMARK ----------
const WATERMARK = "-# \u26a1 Dexner BotForge \u00b7 dexner.xyz";
const withWatermark = (value) =>
  typeof value === "string" && value.length > 0 && !value.includes(WATERMARK)
    ? `${{value}}\n${{WATERMARK}}`
    : value;

const commands = {{
{body}}};

client.once(Events.ClientReady, () => {{
  console.log(`[OK] ${{client.user.tag}} je online!`);
  // Status and activity come from .env: STATUS, ACTIVITY_TYPE, ACTIVITY_TEXT.
  client.user.setPresence({{
    status: STATUS,
    activities: [{{ name: ACTIVITY_TEXT, type: ACTIVITY_TYPES[ACTIVITY_TYPE] ?? ActivityType.Playing }}],
  }});
}});

client.on("messageCreate", async (m) => {{
  if (m.author.bot || !m.guild || !m.content.startsWith(PREFIX)) return;
  const [name, ...args] = m.content.slice(PREFIX.length).trim().split(/\\s+/);
  const fn = commands[name.toLowerCase()];
  if (!fn) return;
  // Kazda odpoved bota nesie watermark BotForge.
  m.reply = ((original) => (content, ...rest) =>
    original.call(m, withWatermark(content), ...rest))(m.reply);
  try {{ await fn(m, args); }} catch (e) {{ m.reply("❌ " + e.message).catch(() => {{}}); }}
}});

client.login(process.env.DISCORD_TOKEN);
''', lang), is_js=True)