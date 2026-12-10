"""Dexner BotForge - knižnica hotových modulov pre botov.

Moduly sú hotový kód (discord.py 2.x), ktorý sa vloží do projektu bota bez AI.
Nič sa nezapisuje samo: `modules_window` najprv ukáže diff a až po potvrdení
prejde zápis cez `project_write` (validácia + snapshot + možnosť vrátenia).

Texty, ktoré bot posiela na Discord, sú v angličtine, aby modul fungoval
v každom serveri. Uvítaciu správu a názov ticket panelu nastaví používateľ
v okne knižnice.
"""

import json

from bot_commands import apply_watermark_header

MODULES = (
    {
        "id": "moderation",
        "emoji": "🛡️",
        "name": "Moderácia",
        "description": "kick, ban, unban, timeout, clear a varovania",
        "files": ("cogs/moderation.py",),
        "commands": ("clear", "kick", "ban", "unban", "timeout", "warn", "warnings"),
        "permissions": "Kick Members, Ban Members, Moderate Members, Manage Messages",
        "placeholder": "",
    },
    {
        "id": "welcome",
        "emoji": "👋",
        "name": "Uvítanie",
        "description": "privítanie nových členov s embedom a vlastným textom",
        "files": ("cogs/welcome.py",),
        "commands": ("welcome_set", "welcome_test"),
        "permissions": "Manage Server",
        "placeholder": "welcome_text",
    },
    {
        "id": "tickets",
        "emoji": "🎫",
        "name": "Tickety",
        "description": "panel s tlačidlom, súkromný kanál a zatvorenie",
        "files": ("cogs/tickets.py",),
        "commands": ("ticket_setup", "ticket_close", "ticket_add", "ticket_remove"),
        "permissions": "Manage Channels, Manage Server",
        "placeholder": "ticket_title",
    },
)

MODULE_IDS = tuple(module["id"] for module in MODULES)

_MODERATION = '''import json
import os
from datetime import timedelta

import discord
from discord.ext import commands

DATA_DIR = "data"
WARNINGS_FILE = os.path.join(DATA_DIR, "warnings.json")


def _load_warnings():
    try:
        with open(WARNINGS_FILE, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_warnings(data):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(WARNINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)


class Moderation(commands.Cog):
    """Kick, ban, timeout, purge and warnings."""

    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(description="Delete the last messages in this channel.")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True)
    async def clear(self, ctx, amount: int = 10):
        amount = max(1, min(amount, 100))
        deleted = await ctx.channel.purge(limit=amount + 1)
        await ctx.send(f"Deleted {max(0, len(deleted) - 1)} messages.", delete_after=5)

    @commands.hybrid_command(description="Kick a member from the server.")
    @commands.guild_only()
    @commands.has_permissions(kick_members=True)
    @commands.bot_has_permissions(kick_members=True)
    async def kick(self, ctx, member: discord.Member, *, reason: str = "No reason given"):
        if member == ctx.author:
            return await ctx.send("You cannot kick yourself.")
        if ctx.author != ctx.guild.owner and member.top_role >= ctx.author.top_role:
            return await ctx.send("That member has an equal or higher role.")
        await member.kick(reason=f"{ctx.author}: {reason}"[:450])
        await ctx.send(f"Kicked {member}. Reason: {reason}")

    @commands.hybrid_command(description="Ban a member from the server.")
    @commands.guild_only()
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def ban(self, ctx, member: discord.Member, *, reason: str = "No reason given"):
        if member == ctx.author:
            return await ctx.send("You cannot ban yourself.")
        if ctx.author != ctx.guild.owner and member.top_role >= ctx.author.top_role:
            return await ctx.send("That member has an equal or higher role.")
        await member.ban(reason=f"{ctx.author}: {reason}"[:450], delete_message_days=0)
        await ctx.send(f"Banned {member}. Reason: {reason}")

    @commands.hybrid_command(description="Remove a ban by user ID.")
    @commands.guild_only()
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def unban(self, ctx, user_id: str, *, reason: str = "No reason given"):
        try:
            user = discord.Object(id=int(user_id.strip("<@!>")))
        except ValueError:
            return await ctx.send("Use the numeric user ID, for example 123456789012345678.")
        try:
            await ctx.guild.unban(user, reason=f"{ctx.author}: {reason}"[:450])
        except discord.NotFound:
            return await ctx.send("That user is not banned.")
        await ctx.send(f"Unbanned {user_id}.")

    @commands.hybrid_command(description="Timeout a member for a number of minutes.")
    @commands.guild_only()
    @commands.has_permissions(moderate_members=True)
    @commands.bot_has_permissions(moderate_members=True)
    async def timeout(self, ctx, member: discord.Member, minutes: int = 10,
                      *, reason: str = "No reason given"):
        minutes = max(1, min(minutes, 40320))
        await member.timeout(timedelta(minutes=minutes), reason=f"{ctx.author}: {reason}"[:450])
        await ctx.send(f"{member} is timed out for {minutes} minutes.")

    @commands.hybrid_command(description="Give a warning to a member.")
    @commands.guild_only()
    @commands.has_permissions(moderate_members=True)
    async def warn(self, ctx, member: discord.Member, *, reason: str = "No reason given"):
        data = _load_warnings()
        guild = data.setdefault(str(ctx.guild.id), {})
        rows = guild.setdefault(str(member.id), [])
        rows.append({"by": str(ctx.author), "reason": reason, "at": str(ctx.message.created_at)})
        _save_warnings(data)
        await ctx.send(f"{member} has {len(rows)} warning(s). Reason: {reason}")

    @commands.hybrid_command(description="Show the warnings of a member.")
    @commands.guild_only()
    async def warnings(self, ctx, member: discord.Member = None):
        member = member or ctx.author
        rows = _load_warnings().get(str(ctx.guild.id), {}).get(str(member.id), [])
        if not rows:
            return await ctx.send(f"{member} has no warnings.")
        lines = [f"{index + 1}. {row.get('reason', '')} ({row.get('by', '')})"
                 for index, row in enumerate(rows[-10:])]
        embed = discord.Embed(title=f"Warnings for {member}", description="\\n".join(lines),
                              color=discord.Color.orange())
        await ctx.send(embed=embed)

    async def cog_command_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("You need this permission: " + ", ".join(error.missing_permissions))
        elif isinstance(error, commands.BotMissingPermissions):
            await ctx.send("The bot is missing: " + ", ".join(error.missing_permissions))
        elif isinstance(error, commands.MemberNotFound):
            await ctx.send("Member not found.")
        elif isinstance(error, commands.BadArgument):
            await ctx.send(f"Wrong argument: {error}")
        else:
            raise error


async def setup(bot):
    await bot.add_cog(Moderation(bot))
'''

_WELCOME = '''import json
import os

import discord
from discord.ext import commands

DATA_DIR = "data"
WELCOME_FILE = os.path.join(DATA_DIR, "welcome.json")
DEFAULT_TEXT = __WELCOME_TEXT__


def _load():
    try:
        with open(WELCOME_FILE, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(data):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(WELCOME_FILE, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)


def _render(template, member, guild):
    values = {"member": member.mention, "name": member.name,
              "server": guild.name, "count": guild.member_count}
    try:
        return template.format(**values)
    except (KeyError, IndexError, ValueError):
        return template


def _embed(text, member, guild):
    embed = discord.Embed(description=text, color=discord.Color.blurple())
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.set_footer(text=f"{guild.name} · {guild.member_count} members")
    return embed


class Welcome(commands.Cog):
    """Greets new members with an embed."""

    def __init__(self, bot):
        self.bot = bot

    def _config(self, guild_id):
        return _load().get(str(guild_id), {})

    @commands.Cog.listener()
    async def on_member_join(self, member):
        config = self._config(member.guild.id)
        channel_id = config.get("channel")
        if not channel_id:
            return
        channel = member.guild.get_channel(int(channel_id))
        if channel is None:
            return
        text = _render(config.get("text") or DEFAULT_TEXT, member, member.guild)
        try:
            await channel.send(content=member.mention, embed=_embed(text, member, member.guild))
        except discord.HTTPException:
            pass

    @commands.hybrid_command(description="Set the welcome channel and the text.")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def welcome_set(self, ctx, channel: discord.TextChannel, *, text: str = ""):
        data = _load()
        entry = data.get(str(ctx.guild.id), {})
        entry["channel"] = str(channel.id)
        if text.strip():
            entry["text"] = text.strip()
        data[str(ctx.guild.id)] = entry
        _save(data)
        await ctx.send(f"New members are greeted in {channel.mention}.")

    @commands.hybrid_command(description="Send the welcome message here as a test.")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    async def welcome_test(self, ctx):
        config = self._config(ctx.guild.id)
        text = _render(config.get("text") or DEFAULT_TEXT, ctx.author, ctx.guild)
        await ctx.send(content=ctx.author.mention, embed=_embed(text, ctx.author, ctx.guild))

    async def cog_command_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("You need this permission: " + ", ".join(error.missing_permissions))
        elif isinstance(error, commands.BadArgument):
            await ctx.send(f"Wrong argument: {error}")
        else:
            raise error


async def setup(bot):
    await bot.add_cog(Welcome(bot))
'''

_TICKETS = '''import asyncio
import json
import os

import discord
from discord.ext import commands

DATA_DIR = "data"
TICKETS_FILE = os.path.join(DATA_DIR, "tickets.json")
PANEL_TITLE = __TICKET_TITLE__
PANEL_TEXT = "Click the button below. A private channel opens for you and the staff."


def _load():
    try:
        with open(TICKETS_FILE, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(data):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(TICKETS_FILE, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)


def _config(guild_id):
    return _load().get(str(guild_id), {})


def _panel_embed(guild):
    embed = discord.Embed(title=PANEL_TITLE, description=PANEL_TEXT,
                          color=discord.Color.blurple())
    if guild is not None:
        embed.set_footer(text=guild.name)
    return embed


class TicketPanel(discord.ui.View):
    """Persistent panel: the button opens a private ticket channel."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Open ticket", style=discord.ButtonStyle.primary,
                       custom_id="bf:ticket:open")
    async def open_ticket(self, interaction: discord.Interaction,
                          button: discord.ui.Button):
        guild = interaction.guild
        member = interaction.user
        if guild is None or not isinstance(member, discord.Member):
            await interaction.response.send_message("Tickets work only on a server.",
                                                    ephemeral=True)
            return

        name = f"ticket-{member.name}"[:100]
        existing = discord.utils.get(guild.text_channels, name=name)
        if existing is not None:
            await interaction.response.send_message(
                f"You already have a ticket: {existing.mention}", ephemeral=True)
            return

        config = _config(guild.id)
        category = guild.get_channel(int(config["category"])) if config.get("category") else None
        if not isinstance(category, discord.CategoryChannel):
            category = None
        staff = guild.get_role(int(config["staff_role"])) if config.get("staff_role") else None

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            member: discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                               read_message_history=True, attach_files=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                  manage_channels=True),
        }
        if staff is not None:
            overwrites[staff] = discord.PermissionOverwrite(view_channel=True,
                                                           send_messages=True)

        try:
            channel = await guild.create_text_channel(
                name, category=category, overwrites=overwrites,
                reason=f"Ticket by {member}")
        except discord.HTTPException as error:
            await interaction.response.send_message(
                f"The channel could not be created: {error}", ephemeral=True)
            return

        await interaction.response.send_message(
            f"Your ticket is ready: {channel.mention}", ephemeral=True)
        await channel.send(content=staff.mention if staff else None,
                           embed=_panel_embed(guild))


class Tickets(commands.Cog):
    """Ticket panel, private channels and closing."""

    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(description="Post the ticket panel in this channel.")
    @commands.guild_only()
    @commands.has_permissions(manage_guild=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def ticket_setup(self, ctx, category: discord.CategoryChannel = None,
                           staff_role: discord.Role = None):
        data = _load()
        entry = data.get(str(ctx.guild.id), {})
        entry["panel"] = str(ctx.channel.id)
        if category is not None:
            entry["category"] = str(category.id)
        if staff_role is not None:
            entry["staff_role"] = str(staff_role.id)
        data[str(ctx.guild.id)] = entry
        _save(data)
        await ctx.send(embed=_panel_embed(ctx.guild), view=TicketPanel())

    @commands.hybrid_command(description="Close the current ticket channel.")
    @commands.guild_only()
    @commands.has_permissions(manage_channels=True)
    async def ticket_close(self, ctx):
        if not ctx.channel.name.startswith("ticket-"):
            return await ctx.send("This is not a ticket channel.")
        await ctx.send("Closing this ticket in 5 seconds.")
        await asyncio.sleep(5)
        try:
            await ctx.channel.delete(reason=f"Ticket closed by {ctx.author}")
        except discord.HTTPException:
            await ctx.send("The channel could not be deleted. Check my permissions.")

    @commands.hybrid_command(description="Add a member to this ticket.")
    @commands.guild_only()
    @commands.has_permissions(manage_channels=True)
    async def ticket_add(self, ctx, member: discord.Member):
        if not ctx.channel.name.startswith("ticket-"):
            return await ctx.send("This is not a ticket channel.")
        await ctx.channel.set_permissions(member, view_channel=True,
                                          send_messages=True,
                                          read_message_history=True)
        await ctx.send(f"{member.mention} was added to this ticket.")

    @commands.hybrid_command(description="Remove a member from this ticket.")
    @commands.guild_only()
    @commands.has_permissions(manage_channels=True)
    async def ticket_remove(self, ctx, member: discord.Member):
        if not ctx.channel.name.startswith("ticket-"):
            return await ctx.send("This is not a ticket channel.")
        await ctx.channel.set_permissions(member, view_channel=False)
        await ctx.send(f"{member.mention} was removed from this ticket.")

    async def cog_load(self):
        self.bot.add_view(TicketPanel())

    async def cog_command_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("You need this permission: " + ", ".join(error.missing_permissions))
        elif isinstance(error, commands.BotMissingPermissions):
            await ctx.send("The bot is missing: " + ", ".join(error.missing_permissions))
        elif isinstance(error, commands.MemberNotFound):
            await ctx.send("Member not found.")
        elif isinstance(error, commands.BadArgument):
            await ctx.send(f"Wrong argument: {error}")
        else:
            raise error


async def setup(bot):
    await bot.add_cog(Tickets(bot))
'''

_MODERATION_JS = '''const { SlashCommandBuilder, PermissionFlagsBits } = require("discord.js");

const commands = [
  new SlashCommandBuilder()
    .setName("clear")
    .setDescription("Delete the last messages in this channel.")
    .addIntegerOption(option => option
      .setName("amount")
      .setDescription("How many messages (1-100)")
      .setMinValue(1)
      .setMaxValue(100))
    .setDefaultMemberPermissions(PermissionFlagsBits.ManageMessages)
    .setDMPermission(false),
  new SlashCommandBuilder()
    .setName("kick")
    .setDescription("Kick a member from the server.")
    .addUserOption(option => option.setName("member").setDescription("Who to kick").setRequired(true))
    .addStringOption(option => option.setName("reason").setDescription("Why"))
    .setDefaultMemberPermissions(PermissionFlagsBits.KickMembers)
    .setDMPermission(false),
  new SlashCommandBuilder()
    .setName("ban")
    .setDescription("Ban a member from the server.")
    .addUserOption(option => option.setName("member").setDescription("Who to ban").setRequired(true))
    .addStringOption(option => option.setName("reason").setDescription("Why"))
    .setDefaultMemberPermissions(PermissionFlagsBits.BanMembers)
    .setDMPermission(false),
  new SlashCommandBuilder()
    .setName("timeout")
    .setDescription("Timeout a member for a number of minutes.")
    .addUserOption(option => option.setName("member").setDescription("Who to timeout").setRequired(true))
    .addIntegerOption(option => option.setName("minutes").setDescription("Minutes (1-1440)").setMinValue(1).setMaxValue(1440))
    .addStringOption(option => option.setName("reason").setDescription("Why"))
    .setDefaultMemberPermissions(PermissionFlagsBits.ModerateMembers)
    .setDMPermission(false),
];

module.exports = {
  name: "moderation",
  setup(client) {
    client.once("ready", async () => {
      try {
        await client.application.commands.set(commands);
      } catch (error) {
        console.error("[moderation] command registration failed:", error.message);
      }
    });
    client.on("interactionCreate", async (interaction) => {
      if (!interaction.isChatInputCommand()) return;
      if (!commands.some(command => command.name === interaction.commandName)) return;
      try {
        if (interaction.commandName === "clear") {
          const amount = interaction.options.getInteger("amount") ?? 10;
          const deleted = await interaction.channel.bulkDelete(amount, true);
          return interaction.reply({ content: `Deleted ${deleted.size} messages.`, ephemeral: true });
        }
        const user = interaction.options.getUser("member", true);
        const reason = interaction.options.getString("reason") ?? "No reason given";
        const member = await interaction.guild.members.fetch(user.id);
        if (!member) {
          return interaction.reply({ content: "Member not found.", ephemeral: true });
        }
        if (member.id === interaction.user.id) {
          return interaction.reply({ content: "You cannot do that to yourself.", ephemeral: true });
        }
        if (interaction.commandName !== "timeout" && !member.bannable) {
          return interaction.reply({ content: "That member has an equal or higher role.", ephemeral: true });
        }
        if (interaction.commandName === "kick") {
          await member.kick(`${interaction.user.username}: ${reason}`.slice(0, 450));
        } else if (interaction.commandName === "ban") {
          await member.ban({ reason: `${interaction.user.username}: ${reason}`.slice(0, 450) });
        } else {
          const minutes = interaction.options.getInteger("minutes") ?? 10;
          await member.timeout(minutes * 60 * 1000, `${interaction.user.username}: ${reason}`.slice(0, 450));
        }
        return interaction.reply({ content: `Done: ${interaction.commandName} ${member.user.tag}. Reason: ${reason}`, ephemeral: true });
      } catch (error) {
        console.error("[moderation]", error.message);
        if (!interaction.replied) {
          await interaction.reply({ content: `Error: ${error.message}`, ephemeral: true }).catch(() => {});
        }
      }
    });
  },
};
'''

_WELCOME_JS = '''const fs = require("fs");
const path = require("path");
const { SlashCommandBuilder, PermissionFlagsBits, EmbedBuilder } = require("discord.js");

const TEXT = __WELCOME_TEXT__;
const FILE = path.join("data", "welcome.json");

function load() {
  try {
    return JSON.parse(fs.readFileSync(FILE, "utf8"));
  } catch (error) {
    return {};
  }
}

function save(data) {
  fs.mkdirSync("data", { recursive: true });
  fs.writeFileSync(FILE, JSON.stringify(data, null, 2));
}

const commands = [
  new SlashCommandBuilder()
    .setName("welcome_set")
    .setDescription("Set the channel for welcome messages.")
    .addChannelOption(option => option.setName("channel").setDescription("Welcome channel").setRequired(true))
    .setDefaultMemberPermissions(PermissionFlagsBits.ManageGuild)
    .setDMPermission(false),
  new SlashCommandBuilder()
    .setName("welcome_test")
    .setDescription("Send a test welcome message.")
    .setDefaultMemberPermissions(PermissionFlagsBits.ManageGuild)
    .setDMPermission(false),
];

function embed(member) {
  const text = TEXT.replace("{member}", `<@${member.id}>`).replace("{server}", member.guild.name);
  return new EmbedBuilder()
    .setTitle("Welcome!")
    .setDescription(text)
    .setColor(0x5865f2)
    .setThumbnail(member.user.displayAvatarURL());
}

module.exports = {
  name: "welcome",
  setup(client) {
    client.once("ready", async () => {
      try {
        await client.application.commands.set(commands);
      } catch (error) {
        console.error("[welcome] command registration failed:", error.message);
      }
    });
    client.on("guildMemberAdd", async (member) => {
      const data = load();
      if (!data.channel_id || data.guild_id !== member.guild.id) return;
      const channel = member.guild.channels.cache.get(data.channel_id);
      if (!channel || !channel.isTextBased()) return;
      await channel.send({ embeds: [embed(member)] }).catch(() => {});
    });
    client.on("interactionCreate", async (interaction) => {
      if (!interaction.isChatInputCommand()) return;
      if (interaction.commandName === "welcome_set") {
        const channel = interaction.options.getChannel("channel", true);
        save({ guild_id: interaction.guildId, channel_id: channel.id });
        return interaction.reply({ content: `Welcome messages will go to <#${channel.id}>.`, ephemeral: true });
      }
      if (interaction.commandName === "welcome_test") {
        return interaction.reply({ embeds: [embed(interaction.member)] });
      }
    });
  },
};
'''

_TICKETS_JS = '''const { SlashCommandBuilder, PermissionFlagsBits, EmbedBuilder, ActionRowBuilder, ButtonBuilder, ButtonStyle, ChannelType } = require("discord.js");

const TITLE = __TICKET_TITLE__;

const commands = [
  new SlashCommandBuilder()
    .setName("ticket_setup")
    .setDescription("Send the ticket panel to this channel.")
    .setDefaultMemberPermissions(PermissionFlagsBits.ManageChannels)
    .setDMPermission(false),
];

function panel() {
  const embed = new EmbedBuilder()
    .setTitle(TITLE)
    .setDescription("Click the button to open a private ticket.")
    .setColor(0x5865f2);
  const row = new ActionRowBuilder().addComponents(
    new ButtonBuilder()
      .setCustomId("ticket:open")
      .setLabel("Open ticket")
      .setStyle(ButtonStyle.Primary));
  return { embeds: [embed], components: [row] };
}

function channelName(user) {
  return `ticket-${user.username}`.toLowerCase().replace(/[^a-z0-9-]/g, "").slice(0, 90);
}

module.exports = {
  name: "tickets",
  setup(client) {
    client.once("ready", async () => {
      try {
        await client.application.commands.set(commands);
      } catch (error) {
        console.error("[tickets] command registration failed:", error.message);
      }
    });
    client.on("interactionCreate", async (interaction) => {
      try {
        if (interaction.isChatInputCommand() && interaction.commandName === "ticket_setup") {
          return interaction.reply(panel());
        }
        if (!interaction.isButton() || interaction.customId !== "ticket:open") return;
        const name = channelName(interaction.user);
        const existing = interaction.guild.channels.cache.find(channel => channel.name === name);
        if (existing) {
          return interaction.reply({ content: `You already have a ticket: <#${existing.id}>`, ephemeral: true });
        }
        const channel = await interaction.guild.channels.create({
          name,
          type: ChannelType.GuildText,
          permissionOverwrites: [
            { id: interaction.guild.id, deny: [PermissionFlagsBits.ViewChannel] },
            { id: interaction.user.id, allow: [PermissionFlagsBits.ViewChannel, PermissionFlagsBits.SendMessages, PermissionFlagsBits.ReadMessageHistory] },
            { id: client.user.id, allow: [PermissionFlagsBits.ViewChannel, PermissionFlagsBits.SendMessages] },
          ],
        });
        await channel.send({
          content: `<@${interaction.user.id}>`,
          embeds: [new EmbedBuilder().setTitle(TITLE).setDescription("Describe your problem and a helper will answer.").setColor(0x5865f2)],
        });
        return interaction.reply({ content: `Ticket created: <#${channel.id}>`, ephemeral: true });
      } catch (error) {
        console.error("[tickets]", error.message);
        if (!interaction.replied) {
          await interaction.reply({ content: `Error: ${error.message}`, ephemeral: true }).catch(() => {});
        }
      }
    });
  },
};
'''

_JS_INDEX = '''const fs = require("fs");
const path = require("path");

function setup(client) {
  for (const file of fs.readdirSync(__dirname)) {
    if (!file.endsWith(".js") || file === "index.js") continue;
    try {
      const module = require(path.join(__dirname, file));
      if (module && typeof module.setup === "function") {
        module.setup(client);
      }
    } catch (error) {
      console.error(`[modules] ${file}:`, error.message);
    }
  }
}

module.exports = { setup };
'''

_JS_README = '''Dexner BotForge modules (discord.js 14)

Add these two lines to your bot entry file (index.js or bot.js), after you
create the client:

    const modules = require("./modules");
    modules.setup(client);

Each module registers its slash commands and its event listeners.
Enable the Guild Members intent for the welcome module.
'''

_TEMPLATES = {
    "moderation": _MODERATION,
    "welcome": _WELCOME,
    "tickets": _TICKETS,
}

_JS_TEMPLATES = {
    "moderation": _MODERATION_JS,
    "welcome": _WELCOME_JS,
    "tickets": _TICKETS_JS,
}

_MAIN_SCRIPT = "bot.py"


def module_ids() -> list:
    return list(MODULE_IDS)


def get_module(module_id: str):
    for module in MODULES:
        if module["id"] == module_id:
            return module
    return None


def _literal(text: str) -> str:
    """Bezpečný Python literál pre vloženie textu do generovaného kódu."""
    return json.dumps(str(text or ""), ensure_ascii=False)


def bot_language(project_dir: str) -> str:
    """``py`` alebo ``js`` podľa hlavného súboru bota."""
    name = main_script_name(project_dir)
    return "js" if name.endswith(".js") else "py"


def _build_js_files(selected, welcome_text: str,
                    ticket_title: str) -> dict:
    files = {}
    for module_id in selected or ():
        template = _JS_TEMPLATES.get(module_id)
        if template is None:
            continue
        code = template
        if module_id == "welcome":
            code = code.replace("__WELCOME_TEXT__",
                                _literal(welcome_text or "Welcome, {member}!"))
        elif module_id == "tickets":
            code = code.replace("__TICKET_TITLE__",
                                _literal(ticket_title or "Support"))
        files[f"modules/{module_id}.js"] = apply_watermark_header(code, is_js=True)
    if files:
        files["modules/index.js"] = apply_watermark_header(_JS_INDEX, is_js=True)
        files["modules/README.txt"] = _JS_README
    return files


def build_files(selected, welcome_text: str = "",
                ticket_title: str = "", language: str = "py") -> dict:
    """Vráti {relatívna cesta: obsah} pre vybrané moduly."""
    if str(language or "py").lower() == "js":
        return _build_js_files(selected, welcome_text, ticket_title)
    files = {}
    for module_id in selected or ():
        template = _TEMPLATES.get(module_id)
        if template is None:
            continue
        code = template
        if module_id == "welcome":
            code = code.replace("__WELCOME_TEXT__",
                                _literal(welcome_text or "Welcome, {member}!"))
        elif module_id == "tickets":
            code = code.replace("__TICKET_TITLE__",
                                _literal(ticket_title or "Support"))
        files[f"cogs/{module_id}.py"] = apply_watermark_header(code)
    return files


def main_script_name(project_dir: str) -> str:
    """Hlavný skript bota, ak ho v projekte vidno ('' keď nie)."""
    import os

    for name in ("bot.py", "index.js", "bot.js", "main.py"):
        if os.path.isfile(os.path.join(project_dir, name)):
            return name
    return ""


def is_python_bot(project_dir: str) -> bool:
    """Moduly sú len pre Python (discord.py)."""
    name = main_script_name(project_dir)
    if not name:
        return True
    return name.endswith(".py")


def needs_cogs_dir(files: dict) -> bool:
    return any(path.startswith("cogs/") for path in files or ())


MAIN_SCRIPT = _MAIN_SCRIPT
