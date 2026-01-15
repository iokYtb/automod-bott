# -*- coding: utf-8 -*-
import discord
from discord.ext import commands
from discord import app_commands
import asyncio
import re
import json
import os

# =========================
# CONFIG GLOBALE
# =========================

# ⚠️ IMPORTANT : mets ton token via variable d'environnement si possible
# Exemple Windows (CMD) : set DISCORD_TOKEN=ton_token
# Exemple Linux/Mac : export DISCORD_TOKEN=ton_token
TOKEN = os.getenv("DISCORD_TOKEN", "MTE1OTQ1Njk4OTE3MzI2NDQ2NA.Gic503.y3YimFclsZI97wceZEBElhQ6VflCWHa0so5BGE")  # ⬅️ remplace si tu veux en dur (pas recommandé)

# IDs serveurs / salons / owner
OWNER_ID            = 1115026650216796181  # toi
VOUCH_CHANNEL_ID    = 1193626352520278107  # salon /rep (vouch)
PVP_CHANNEL_ID      = 1435677881492705383  # salon /pvp
TRADE_CHANNEL_ID    = 1435700727149498428  # salon /trade
LOG_CHANNEL_ID      = 1447006046567530707  # logs des blocages
RULES_CHANNEL_ID    = 1193626335956967475  # règlement (pour les messages privés)

# Fichier où on stocke les exceptions (persistant même si le bot restart)
EXCEPTIONS_FILE = "exceptions.json"

# Emojis serveur
EMO_WARN = "<a:warnn:1185659356621062245>"
EMO_OK   = "<a:oui:1183170232026681404>"
EMO_NO   = "<a:non:1183164586497683556>"

# Icône TRC
TRC_ICON_URL = "https://media.discordapp.net/attachments/1204881465590939648/1437177037100941402/standard.gif?width=282&height=282"

# =========================
# INTENTS & BOT
# =========================

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True

bot = commands.Bot(command_prefix="-", intents=intents)

# =========================
# EMBED TRC (SYSTEME FILTRES)
# =========================

def trc_sys_embed(title: str, desc: str, color: discord.Color) -> discord.Embed:
    e = discord.Embed(title=title, description=desc, color=color)
    e.set_author(name="TRC - System", icon_url=TRC_ICON_URL)
    e.set_thumbnail(url=TRC_ICON_URL)
    e.set_footer(text="Équipe TRC", icon_url=TRC_ICON_URL)
    return e

# =========================
# GESTION DES EXCEPTIONS
# =========================

# Structure en JSON :
# {
#   "global": ["user_id_str", ...],
#   "channels": {
#       "channel_id_str": ["user_id_str", ...]
#   }
# }

if os.path.exists(EXCEPTIONS_FILE):
    try:
        with open(EXCEPTIONS_FILE, "r", encoding="utf-8") as f:
            exceptions_db = json.load(f)
    except Exception:
        exceptions_db = {"global": [], "channels": {}}
else:
    exceptions_db = {"global": [], "channels": {}}


def save_exceptions():
    with open(EXCEPTIONS_FILE, "w", encoding="utf-8") as f:
        json.dump(exceptions_db, f, indent=4)


def add_exception_global(user_id: int):
    uid = str(user_id)
    if uid not in exceptions_db.setdefault("global", []):
        exceptions_db["global"].append(uid)
        save_exceptions()


def add_exception_channel(user_id: int, channel_id: int):
    uid = str(user_id)
    cid = str(channel_id)
    chan_dict = exceptions_db.setdefault("channels", {})
    user_list = chan_dict.setdefault(cid, [])
    if uid not in user_list:
        user_list.append(uid)
        save_exceptions()


def is_exempt(user_id: int, channel_id: int) -> bool:
    uid = str(user_id)
    cid = str(channel_id)

    # Global
    if uid in exceptions_db.get("global", []):
        return True

    # Par salon
    chan_dict = exceptions_db.get("channels", {})
    if cid in chan_dict and uid in chan_dict[cid]:
        return True

    return False


# =========================
# EVENTS
# =========================

@bot.event
async def on_ready():
    print("✅ Bot TRC /rep-/trade-/pvp bien démarré.")
    try:
        activity = discord.Streaming(name="TRC Security System", url="https://www.twitch.tv/w4rt0xx")
        await bot.change_presence(activity=activity)
    except Exception:
        pass

    # 🔹 Sync des commandes slash
    try:
        synced = await bot.tree.sync()
        print(f"✅ Slash commands synchronisées ({len(synced)} commandes).")
    except Exception as e:
        print(f"❌ Erreur lors du sync des slash commands : {e}")


@bot.event
async def on_message(message: discord.Message):
    # Ignorer les bots
    if message.author.bot:
        return

    # ✅ éviter les cas chelous (message vide / system)
    if not message.content:
        return

    channel_id = message.channel.id
    author_id = message.author.id

    # 1) ✔️ Exceptions → ignorent les filtres 300 caractères + salon format
    if is_exempt(author_id, channel_id):
        await bot.process_commands(message)
        return

    # 2) ✔️ Filtre global 300 caractères (pour non-exemptés)
    if len(message.content) > 300:
        try:
            await message.delete()
        except Exception:
            pass

        # DM à l'utilisateur
        try:
            await message.author.send(
                embed=trc_sys_embed(
                    f"{EMO_WARN} Message trop long",
                    (
                        "Ton message a été **supprimé** car il dépassait **300 caractères**.\n\n"
                        f"📌 Merci de respecter les règles.\n"
                        f"📘 Règlement : <#{RULES_CHANNEL_ID}>"
                    ),
                    discord.Color.orange()
                )
            )
        except Exception:
            pass

        # Log
        log_ch = bot.get_channel(LOG_CHANNEL_ID)
        if isinstance(log_ch, discord.TextChannel):
            try:
                await log_ch.send(
                    embed=trc_sys_embed(
                        f"{EMO_WARN} Message supprimé (+300 caractères)",
                        (
                            f"**Utilisateur :** {message.author.mention} (`{message.author.id}`)\n"
                            f"**Salon :** {message.channel.mention}\n"
                            f"**Longueur :** `{len(message.content)}` caractères"
                        ),
                        discord.Color.red()
                    )
                )
            except Exception:
                pass

        return  # stop ici

    # 3) ✔️ Restrictions /rep /pvp /trade (pour non-exemptés)

    # VOUCH /rep
    if channel_id == VOUCH_CHANNEL_ID:
        if not message.content.strip().startswith("/rep"):
            await handle_blocked_message(message, allowed_hint="/rep @user raison")
            return

    # PVP /pvp
    if channel_id == PVP_CHANNEL_ID:
        if not message.content.strip().startswith("/pvp"):
            await handle_blocked_message(message, allowed_hint="/pvp @user brainrot")
            return

    # TRADE /trade
    if channel_id == TRADE_CHANNEL_ID:
        if not message.content.strip().startswith("/trade"):
            await handle_blocked_message(message, allowed_hint="/trade @user brainrot")
            return

    # 4) ✔️ Laisser les commandes / prefix fonctionner
    await bot.process_commands(message)


async def handle_blocked_message(message: discord.Message, allowed_hint: str):
    """
    Supprime le message, DM l'utilisateur et log dans LOG_CHANNEL_ID
    """
    try:
        content_preview = message.content
        if len(content_preview) > 1800:
            content_preview = content_preview[:1800] + "..."
    except Exception:
        content_preview = "(impossible de récupérer le contenu)"

    # Supprimer le message
    try:
        await message.delete()
    except Exception:
        pass

    # DM à l'user
    try:
        await message.author.send(
            embed=trc_sys_embed(
                f"{EMO_WARN} Message supprimé",
                (
                    f"Ton message dans {message.channel.mention} a été supprimé car ce salon est réservé à :\n"
                    f"```{allowed_hint}```\n\n"
                    f"Merci de respecter le format attendu.\n"
                    f"📘 Règlement : <#{RULES_CHANNEL_ID}>"
                ),
                discord.Color.orange()
            )
        )
    except Exception:
        pass

    # Logs
    log_ch = bot.get_channel(LOG_CHANNEL_ID)
    if isinstance(log_ch, discord.TextChannel):
        try:
            await log_ch.send(
                embed=trc_sys_embed(
                    f"{EMO_WARN} Message bloqué",
                    (
                        f"**Utilisateur :** {message.author.mention} (`{message.author.id}`)\n"
                        f"**Salon :** {message.channel.mention}\n"
                        f"**Format attendu :** `{allowed_hint}`\n\n"
                        f"**Contenu bloqué :**\n```{content_preview}```"
                    ),
                    discord.Color.red()
                )
            )
        except Exception:
            pass

EXCEPTIONS_FILE = "exceptions.json"

# ---------- LOAD EXCEPTIONS ----------
def load_exceptions():
    try:
        with open(EXCEPTIONS_FILE, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []  # fichier vide ou inexistant

# ---------- MESSAGE FILTER ----------
@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    exceptions = load_exceptions()  # liste d'user IDs autorisés
    user_id = str(message.author.id)

    # Si l'utilisateur est dans les exceptions, il peut écrire librement
    if user_id in exceptions:
        return

    # --- Salon /prices ---
    if message.channel.id == 1461066778355695893:
        if not message.content.startswith("/prices"):
            try:
                await message.delete()
            except discord.Forbidden:
                pass
            try:
                await message.author.send(
                    f"⚠️ Your message in <#{message.channel.id}> was removed. "
                    "Only the `/prices` command is allowed here."
                )
            except discord.Forbidden:
                pass
        return

    # --- Salon /stock ---
    if message.channel.id == 1461057318627053680:
        if not message.content.startswith("/stock"):
            try:
                await message.delete()
            except discord.Forbidden:
                pass
            try:
                await message.author.send(
                    f"⚠️ Your message in <#{message.channel.id}> was removed. "
                    "Only the `/stock` command is allowed here."
                )
            except discord.Forbidden:
                pass
        return

# =========================
# COMMANDES SLASH (EXCEPTIONS)
# =========================

@bot.tree.command(name="except", description="Autoriser un utilisateur à ignorer les filtres /rep /trade /pvp.")
@app_commands.describe(
    user="Utilisateur à exempter des filtres",
    scope="all = partout, channel = seulement ce salon"
)
@app_commands.choices(scope=[
    app_commands.Choice(name="all", value="all"),
    app_commands.Choice(name="channel", value="channel"),
])
async def except_cmd(
    interaction: discord.Interaction,
    user: discord.Member,
    scope: app_commands.Choice[str]
):
    # Uniquement toi
    if interaction.user.id != OWNER_ID:
        await interaction.response.send_message(
            embed=trc_sys_embed(
                f"{EMO_NO} Accès refusé",
                "Cette commande est **réservée au propriétaire TRC**.",
                discord.Color.red()
            ),
            ephemeral=True
        )
        return

    if scope.value == "all":
        add_exception_global(user.id)
        txt = (
            f"{user.mention} a été ajouté à la **whitelist globale**.\n"
            "Il ne sera plus impacté par les filtres /rep /trade /pvp."
        )
    else:
        add_exception_channel(user.id, interaction.channel_id)
        txt = (
            f"{user.mention} a été ajouté à la **whitelist de ce salon**.\n"
            "Il ne sera plus impacté par les filtres **dans ce salon uniquement**."
        )

    await interaction.response.send_message(
        embed=trc_sys_embed(
            f"{EMO_OK} Exception ajoutée",
            txt,
            discord.Color.green()
        ),
        ephemeral=True
    )


def remove_exception_global(user_id: int):
    uid = str(user_id)
    global_list = exceptions_db.setdefault("global", [])
    if uid in global_list:
        global_list.remove(uid)
        save_exceptions()


def remove_exception_channel(user_id: int, channel_id: int):
    uid = str(user_id)
    cid = str(channel_id)
    chan_dict = exceptions_db.setdefault("channels", {})
    user_list = chan_dict.get(cid, [])
    if uid in user_list:
        user_list.remove(uid)
        if not user_list:
            chan_dict.pop(cid, None)
        save_exceptions()


def remove_exception_from_all_channels(user_id: int):
    uid = str(user_id)
    chan_dict = exceptions_db.setdefault("channels", {})
    changed = False

    for cid, user_list in list(chan_dict.items()):
        if uid in user_list:
            user_list.remove(uid)
            changed = True
            if not user_list:
                chan_dict.pop(cid, None)

    if changed:
        save_exceptions()


@bot.tree.command(name="rexcept", description="Retirer un utilisateur de la whitelist des filtres.")
@app_commands.describe(
    user="Utilisateur à retirer des exceptions",
    scope="all = partout, channel = seulement ce salon"
)
@app_commands.choices(scope=[
    app_commands.Choice(name="all", value="all"),
    app_commands.Choice(name="channel", value="channel"),
])
async def rexcept_cmd(
    interaction: discord.Interaction,
    user: discord.Member,
    scope: app_commands.Choice[str]
):
    if interaction.user.id != OWNER_ID:
        await interaction.response.send_message(
            embed=trc_sys_embed(
                f"{EMO_NO} Accès refusé",
                "Cette commande est **réservée au propriétaire TRC**.",
                discord.Color.red()
            ),
            ephemeral=True
        )
        return

    if scope.value == "all":
        remove_exception_global(user.id)
        remove_exception_from_all_channels(user.id)
        txt = (
            f"{user.mention} a été retiré de **toutes les whitelists**.\n"
            "Il est à nouveau affecté par les filtres /rep /trade /pvp et la limite des 300 caractères."
        )
    else:
        remove_exception_channel(user.id, interaction.channel_id)
        txt = (
            f"{user.mention} a été retiré de la **whitelist de ce salon**.\n"
            "Il est à nouveau affecté par les filtres **dans ce salon uniquement**."
        )

    await interaction.response.send_message(
        embed=trc_sys_embed(
            f"{EMO_OK} Exception retirée",
            txt,
            discord.Color.green()
        ),
        ephemeral=True
    )


@bot.tree.command(name="listexcept", description="Voir la liste des utilisateurs exemptés des filtres.")
async def listexcept_cmd(interaction: discord.Interaction):
    if interaction.user.id != OWNER_ID:
        await interaction.response.send_message(
            embed=trc_sys_embed(
                f"{EMO_NO} Accès refusé",
                "Cette commande est **réservée au propriétaire TRC**.",
                discord.Color.red()
            ),
            ephemeral=True
        )
        return

    guild = interaction.guild

    global_list = exceptions_db.get("global", [])
    if global_list:
        global_lines = []
        for uid in global_list:
            member = guild.get_member(int(uid)) if guild else None
            global_lines.append(f"- {member.mention} (`{uid}`)" if member else f"- `ID: {uid}`")
        global_text = "\n".join(global_lines)
    else:
        global_text = "*Aucun utilisateur en whitelist globale.*"

    channels_dict = exceptions_db.get("channels", {})
    channel_blocks = []
    for cid, uids in channels_dict.items():
        if not uids:
            continue
        ch = guild.get_channel(int(cid)) if guild else None
        ch_name = ch.mention if ch else f"`Salon ID: {cid}`"

        lines = []
        for uid in uids:
            member = guild.get_member(int(uid)) if guild else None
            lines.append(f"- {member.mention} (`{uid}`)" if member else f"- `ID: {uid}`")

        channel_blocks.append(f"**Salon :** {ch_name}\n" + "\n".join(lines))

    channels_text = "\n\n".join(channel_blocks) if channel_blocks else "*Aucune exception par salon.*"

    desc = (
        f"**🌍 Whitelist globale :**\n{global_text}\n\n"
        f"**📡 Whitelist par salon :**\n{channels_text}"
    )

    await interaction.response.send_message(
        embed=trc_sys_embed(
            f"{EMO_OK} Liste des exceptions",
            desc,
            discord.Color.blurple()
        ),
        ephemeral=True
    )

# =========================
# SYSTEME TEMP VOICE + PANEL
# =========================

TRIGGER_VC_ID = 1450147193016160410
TEMP_VC_CATEGORY_ID = 1450149606544375910
PANEL_TEXT_ID = 1450149712786231436

TRC_AUTHOR_ICON = "https://media.discordapp.net/attachments/1204881465590939648/1437177037100941402/standard.gif?width=282&height=282"

# vc_id -> {"owner_id": int, "panel_msg_id": int|None, "locked": bool}
temp_vcs: dict[int, dict] = {}

def trc_vc_embed(title: str, desc: str, member: discord.Member | None = None) -> discord.Embed:
    e = discord.Embed(title=title, description=desc, color=discord.Color.blurple())
    e.set_footer(text="TRC • Vocal System")
    e.set_author(name="TRC", icon_url=TRC_AUTHOR_ICON)
    if member:
        e.set_thumbnail(url=member.display_avatar.url)
    return e


def _mention_to_id(s: str) -> int | None:
    s = s.strip()
    m = re.match(r"<@!?(\d+)>$", s)
    if m:
        return int(m.group(1))
    if s.isdigit():
        return int(s)
    return None


async def _delete_panel_message(guild: discord.Guild, vc_id: int):
    data = temp_vcs.get(vc_id)
    if not data:
        return

    msg_id = data.get("panel_msg_id")
    if not msg_id:
        return

    ch = guild.get_channel(PANEL_TEXT_ID)
    if not isinstance(ch, discord.TextChannel):
        return

    try:
        msg = await ch.fetch_message(msg_id)
        await msg.delete()
    except Exception:
        pass

    data["panel_msg_id"] = None


async def _post_panel(interaction_or_guild, owner: discord.Member, vc: discord.VoiceChannel):
    guild = vc.guild
    panel_ch = guild.get_channel(PANEL_TEXT_ID)
    if not isinstance(panel_ch, discord.TextChannel):
        return

    await _delete_panel_message(guild, vc.id)

    view = TempVCView(vc.id)
    bot.add_view(view)

    msg = await panel_ch.send(
        content=owner.mention,
        embed=trc_vc_embed(
            "🎧 Panel de gestion du vocal",
            f"Salon : **{vc.name}**\nUtilise les boutons ci-dessous 👇",
            owner
        ),
        view=view
    )

    temp_vcs.setdefault(vc.id, {})
    temp_vcs[vc.id]["owner_id"] = owner.id
    temp_vcs[vc.id]["panel_msg_id"] = msg.id
    temp_vcs[vc.id]["locked"] = bool(temp_vcs[vc.id].get("locked", False))


async def _ask_target_member(interaction: discord.Interaction, prompt: str, timeout_s: int = 20) -> discord.Member | None:
    if interaction.response.is_done():
        await interaction.followup.send(prompt, ephemeral=True)
    else:
        await interaction.response.send_message(prompt, ephemeral=True)

    def check(m: discord.Message):
        return m.author.id == interaction.user.id and m.channel.id == interaction.channel_id

    try:
        msg = await bot.wait_for("message", check=check, timeout=timeout_s)
    except asyncio.TimeoutError:
        return None

    tid = _mention_to_id(msg.content)
    if not tid:
        return None

    return interaction.guild.get_member(tid) if interaction.guild else None


class RenameVCModal(discord.ui.Modal, title="Renommer ton vocal"):
    new_name = discord.ui.TextInput(
        label="Nouveau nom",
        placeholder="Ex: 🔊・Voc Chill",
        min_length=1,
        max_length=100,
        required=True
    )

    def __init__(self, vc_id: int):
        super().__init__()
        self.vc_id = vc_id

    async def on_submit(self, interaction: discord.Interaction):
        data = temp_vcs.get(self.vc_id)
        if not data or data.get("owner_id") != interaction.user.id:
            return await interaction.response.send_message("⛔ Pas ton vocal.", ephemeral=True)

        vc = interaction.guild.get_channel(self.vc_id) if interaction.guild else None
        if not isinstance(vc, discord.VoiceChannel):
            return await interaction.response.send_message("❌ Vocal introuvable.", ephemeral=True)

        name = str(self.new_name.value).strip()
        if "\n" in name or "\r" in name:
            return await interaction.response.send_message("❌ Nom invalide.", ephemeral=True)

        try:
            await vc.edit(name=name)
        except Exception:
            return await interaction.response.send_message("❌ Impossible de renommer.", ephemeral=True)

        await interaction.response.send_message("✅ Vocal renommé.", ephemeral=True)


class LimitVCModal(discord.ui.Modal, title="Changer la limite"):
    limit_value = discord.ui.TextInput(
        label="Limite (0 = illimité)",
        placeholder="Ex: 5",
        min_length=1,
        max_length=3,
        required=True
    )

    def __init__(self, vc_id: int):
        super().__init__()
        self.vc_id = vc_id

    async def on_submit(self, interaction: discord.Interaction):
        data = temp_vcs.get(self.vc_id)
        if not data or data.get("owner_id") != interaction.user.id:
            return await interaction.response.send_message("⛔ Pas ton vocal.", ephemeral=True)

        vc = interaction.guild.get_channel(self.vc_id) if interaction.guild else None
        if not isinstance(vc, discord.VoiceChannel):
            return await interaction.response.send_message("❌ Vocal introuvable.", ephemeral=True)

        raw = str(self.limit_value.value).strip()
        if not raw.isdigit():
            return await interaction.response.send_message("❌ Mets un nombre (0-99).", ephemeral=True)

        n = int(raw)
        if n < 0 or n > 99:
            return await interaction.response.send_message("❌ Limite invalide (0-99).", ephemeral=True)

        try:
            await vc.edit(user_limit=n)
        except Exception:
            return await interaction.response.send_message("❌ Impossible de changer la limite.", ephemeral=True)

        await interaction.response.send_message(f"✅ Limite mise à **{n}**.", ephemeral=True)


class TempVCView(discord.ui.View):
    def __init__(self, vc_id: int):
        super().__init__(timeout=None)
        self.vc_id = vc_id

        locked = bool(temp_vcs.get(vc_id, {}).get("locked", False))
        lock_label = "Déverrouiller" if locked else "Verrouiller"
        lock_emoji = "🔓" if locked else "🔒"

        self._btn_lock = discord.ui.Button(
            label=lock_label, emoji=lock_emoji, style=discord.ButtonStyle.secondary,
            custom_id=f"trc_vc_lock:{vc_id}"
        )
        self._btn_limit = discord.ui.Button(
            label="Limite", emoji="👥", style=discord.ButtonStyle.primary,
            custom_id=f"trc_vc_limit:{vc_id}"
        )
        self._btn_rename = discord.ui.Button(
            label="Renommer", emoji="✏️", style=discord.ButtonStyle.primary,
            custom_id=f"trc_vc_rename:{vc_id}"
        )
        self._btn_kick = discord.ui.Button(
            label="Kick", emoji="👢", style=discord.ButtonStyle.secondary,
            custom_id=f"trc_vc_kick:{vc_id}"
        )
        self._btn_addperm = discord.ui.Button(
            label="Ajouter", emoji="➕", style=discord.ButtonStyle.secondary,
            custom_id=f"trc_vc_addperm:{vc_id}"
        )
        self._btn_transfer = discord.ui.Button(
            label="Transférer", emoji="👑", style=discord.ButtonStyle.secondary,
            custom_id=f"trc_vc_transfer:{vc_id}"
        )
        self._btn_delete = discord.ui.Button(
            label="Delete", emoji="🗑️", style=discord.ButtonStyle.danger,
            custom_id=f"trc_vc_delete:{vc_id}"
        )

        self._btn_lock.callback = self.lock_btn
        self._btn_limit.callback = self.limit_btn
        self._btn_rename.callback = self.rename_btn
        self._btn_kick.callback = self.kick_btn
        self._btn_addperm.callback = self.addperm_btn
        self._btn_transfer.callback = self.transfer_btn
        self._btn_delete.callback = self.delete_btn

        for b in (
            self._btn_lock, self._btn_limit, self._btn_rename,
            self._btn_kick, self._btn_addperm, self._btn_transfer, self._btn_delete
        ):
            self.add_item(b)

    def _is_owner(self, interaction: discord.Interaction) -> bool:
        data = temp_vcs.get(self.vc_id)
        return bool(data) and data.get("owner_id") == interaction.user.id

    async def _get_vc(self, interaction: discord.Interaction) -> discord.VoiceChannel | None:
        ch = interaction.guild.get_channel(self.vc_id) if interaction.guild else None
        return ch if isinstance(ch, discord.VoiceChannel) else None

    async def _deny(self, interaction: discord.Interaction):
        if interaction.response.is_done():
            return await interaction.followup.send("⛔ Pas ton vocal.", ephemeral=True)
        return await interaction.response.send_message("⛔ Pas ton vocal.", ephemeral=True)

    async def _update_lock_button(self, interaction: discord.Interaction, locked: bool):
        self._btn_lock.label = "Déverrouiller" if locked else "Verrouiller"
        self._btn_lock.emoji = "🔓" if locked else "🔒"
        try:
            if interaction.message:
                await interaction.message.edit(view=self)
        except Exception:
            pass

    async def lock_btn(self, interaction: discord.Interaction):
        if not self._is_owner(interaction):
            return await self._deny(interaction)

        vc = await self._get_vc(interaction)
        if not vc:
            return await interaction.response.send_message("❌ Vocal introuvable.", ephemeral=True)

        data = temp_vcs.get(self.vc_id, {})
        locked = bool(data.get("locked", False))

        everyone = vc.guild.default_role
        if not locked:
            await vc.set_permissions(everyone, connect=False)
            data["locked"] = True
            temp_vcs[self.vc_id] = data
            await self._update_lock_button(interaction, True)
            await interaction.response.send_message("🔒 Vocal verrouillé.", ephemeral=True)
        else:
            await vc.set_permissions(everyone, connect=None)
            data["locked"] = False
            temp_vcs[self.vc_id] = data
            await self._update_lock_button(interaction, False)
            await interaction.response.send_message("🔓 Vocal déverrouillé.", ephemeral=True)

    async def limit_btn(self, interaction: discord.Interaction):
        if not self._is_owner(interaction):
            return await self._deny(interaction)
        await interaction.response.send_modal(LimitVCModal(self.vc_id))

    async def rename_btn(self, interaction: discord.Interaction):
        if not self._is_owner(interaction):
            return await self._deny(interaction)
        await interaction.response.send_modal(RenameVCModal(self.vc_id))

    async def kick_btn(self, interaction: discord.Interaction):
        if not self._is_owner(interaction):
            return await self._deny(interaction)

        vc = await self._get_vc(interaction)
        if not vc:
            return await interaction.response.send_message("❌ Vocal introuvable.", ephemeral=True)

        member = await _ask_target_member(
            interaction,
            "Envoie la mention/ID de la personne à kick **dans ce chat** (tu as 20s)."
        )
        if not member or not member.voice or member.voice.channel != vc:
            return

        try:
            await member.move_to(None)
        except Exception:
            pass

    async def addperm_btn(self, interaction: discord.Interaction):
        if not self._is_owner(interaction):
            return await self._deny(interaction)

        vc = await self._get_vc(interaction)
        if not vc:
            return await interaction.response.send_message("❌ Vocal introuvable.", ephemeral=True)

        data = temp_vcs.get(self.vc_id, {})
        if not bool(data.get("locked", False)):
            return await interaction.response.send_message("⚠️ Tu dois lock le vocal avant d’ajouter une exception.", ephemeral=True)

        member = await _ask_target_member(
            interaction,
            "Envoie la mention/ID de la personne à autoriser **dans ce chat** (tu as 20s)."
        )
        if not member:
            return

        try:
            await vc.set_permissions(member, connect=True, view_channel=True)
        except Exception:
            pass

    async def transfer_btn(self, interaction: discord.Interaction):
        if not self._is_owner(interaction):
            return await self._deny(interaction)

        vc = await self._get_vc(interaction)
        if not vc:
            return await interaction.response.send_message("❌ Vocal introuvable.", ephemeral=True)

        new_owner = await _ask_target_member(
            interaction,
            "Envoie la mention/ID du **nouveau propriétaire** (tu as 20s)."
        )
        if not new_owner:
            return

        if new_owner.id == interaction.user.id:
            return await interaction.followup.send("⚠️ Tu es déjà le propriétaire.", ephemeral=True)

        temp_vcs.setdefault(vc.id, {})
        temp_vcs[vc.id]["owner_id"] = new_owner.id

        try:
            await vc.set_permissions(
                new_owner,
                view_channel=True,
                connect=True,
                manage_channels=True,
                move_members=True
            )
        except Exception:
            pass

        try:
            await vc.set_permissions(
                interaction.user,
                manage_channels=None,
                move_members=None,
                view_channel=True,
                connect=True
            )
        except Exception:
            pass

        await _post_panel(interaction.guild, new_owner, vc)

        try:
            await new_owner.send(
                embed=trc_vc_embed(
                    "👑 Ownership transféré",
                    f"Tu es maintenant le propriétaire du vocal : **{vc.name}**\n"
                    f"📍 Ton panel est dans <#{PANEL_TEXT_ID}>.\n"
                    "👉 Pour le réafficher : **/panel** (dans ce salon).",
                    new_owner
                )
            )
        except Exception:
            pass

        await interaction.followup.send(f"✅ Ownership transféré à {new_owner.mention}.", ephemeral=True)

    async def delete_btn(self, interaction: discord.Interaction):
        if not self._is_owner(interaction):
            return await self._deny(interaction)

        vc = await self._get_vc(interaction)
        if not vc:
            await _delete_panel_message(interaction.guild, self.vc_id)
            temp_vcs.pop(self.vc_id, None)
            return await interaction.response.send_message("✅ Déjà supprimé.", ephemeral=True)

        await _delete_panel_message(interaction.guild, vc.id)

        try:
            await vc.delete(reason="TRC Temp VC deleted by owner")
        except Exception:
            pass

        temp_vcs.pop(vc.id, None)
        await interaction.response.send_message("🗑️ Vocal supprimé.", ephemeral=True)


@bot.event
async def on_voice_state_update(member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
    guild = member.guild

    # 1) Création quand join le trigger
    if after.channel and after.channel.id == TRIGGER_VC_ID:
        category = guild.get_channel(TEMP_VC_CATEGORY_ID)
        if not isinstance(category, discord.CategoryChannel):
            category = None

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=True, connect=True),
            member: discord.PermissionOverwrite(view_channel=True, connect=True, manage_channels=True, move_members=True),
        }

        vc = await guild.create_voice_channel(
            name=f"🔊・Voc de {member.display_name}",
            category=category,
            overwrites=overwrites,
            reason="TRC Temp VC create",
        )

        temp_vcs[vc.id] = {"owner_id": member.id, "panel_msg_id": None, "locked": False}

        try:
            await member.move_to(vc)
        except Exception:
            pass

        await _post_panel(guild, member, vc)

        try:
            await member.send(
                embed=trc_vc_embed(
                    "🎧 Système de vocal TRC",
                    "Ton vocal a été créé automatiquement.\n\n"
                    f"📍 Ton panel est dans <#{PANEL_TEXT_ID}>.\n"
                    "👉 Pour le réafficher : **/panel** (dans ce salon).",
                    member
                )
            )
        except Exception:
            pass

        return

    # 2) Auto-delete si le temp voc devient vide
    if before.channel and before.channel.id in temp_vcs:
        await asyncio.sleep(1.0)
        ch = guild.get_channel(before.channel.id)
        if isinstance(ch, discord.VoiceChannel) and len(ch.members) == 0:
            await _delete_panel_message(guild, ch.id)

            try:
                await ch.delete(reason="TRC Temp VC auto-delete (empty)")
            except Exception:
                pass

            temp_vcs.pop(ch.id, None)


@bot.tree.command(name="panel", description="Réafficher le panel de gestion de ton vocal (TRC)")
async def panel_cmd(interaction: discord.Interaction):
    if interaction.channel_id != PANEL_TEXT_ID:
        return await interaction.response.send_message(
            f"❌ Utilise **/panel** uniquement dans <#{PANEL_TEXT_ID}>.",
            ephemeral=True
        )

    if not interaction.user.voice or not interaction.user.voice.channel:
        return await interaction.response.send_message(
            "❌ Tu dois être **dans ton vocal** pour récupérer le panel.",
            ephemeral=True
        )

    vc = interaction.user.voice.channel
    data = temp_vcs.get(vc.id)

    if not data:
        return await interaction.response.send_message(
            "❌ Ce vocal n’est pas géré par le système TRC.",
            ephemeral=True
        )

    if data.get("owner_id") != interaction.user.id:
        return await interaction.response.send_message(
            "⛔ Tu n’es pas le créateur/propriétaire de ce vocal.",
            ephemeral=True
        )

    await interaction.response.defer(ephemeral=True)
    await _post_panel(interaction.guild, interaction.user, vc)
    await interaction.followup.send("✅ Panel réaffiché dans le salon.", ephemeral=True)

@bot.command(name="reactall")
@commands.has_permissions(manage_messages=True)
async def reactall(ctx, emoji: str, limit: int = 100):
    """
    Réagit à tous les messages d'un salon avec l'emoji donné.
    - emoji : emoji standard ou custom
    - limit : nombre max de messages à parcourir (défaut 100)
    """
    await ctx.send(f"🔄 Reacting to the last {limit} messages in {ctx.channel.mention} with {emoji}...")

    counter = 0
    async for message in ctx.channel.history(limit=limit):
        if message.author.bot:
            continue  # ignore les bots
        try:
            # Support emoji standard et custom (<:name:id> ou <:name:id>)
            await message.add_reaction(emoji)
            counter += 1
            await asyncio.sleep(0.5)  # délai de 0.5 sec pour éviter ratelimit
        except discord.HTTPException:
            continue  # ignore erreurs

    await ctx.send(f"✅ Added {emoji} reaction to {counter} messages.")

# =========================
# LANCEMENT
# =========================

async def main():
    async with bot:
        await bot.start(TOKEN)

if __name__ == "__main__":
    asyncio.run(main())
