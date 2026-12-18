import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import discord
from discord import ui
from discord.ext import commands
from dotenv import load_dotenv

# ==============================
# إعدادات البوت
# ==============================

load_dotenv()

TOKEN = os.getenv("TOKEN")

BASE_DIR = Path(__file__).resolve().parent
IMAGE_PATH = BASE_DIR / "smh_panel (2).png"


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, format, *args):
        return


def start_keep_alive_server() -> None:
    port = int(os.getenv("PORT", "10000"))
    try:
        server = ReusableThreadingHTTPServer(("0.0.0.0", port), HealthHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        print(f"[KEEP-ALIVE] HTTP server listening on port {port}")
    except OSError as e:
        print(f"[KEEP-ALIVE] Port {port} busy/skipped ({e}) - continuing bot startup")


async def replace_panel_image(message: discord.Message) -> None:
    """يستبدل صورة اللوحة بالصورة المرفقة (للأدمن فقط)."""
    images = [
        a
        for a in message.attachments
        if (a.content_type or "").startswith("image/")
    ]

    if not images:
        await message.reply("أرفق الصورة مع الكلمة: صورة")
        return

    try:
        data = await images[0].read()
        IMAGE_PATH.write_bytes(data)
        print(f"[PANEL IMAGE] تم استبدال الصورة ({len(data)} بايت)")
        await message.reply(
            "تم تغيير صورة اللوحة ✅\nاكتب **smh** عشان تطلع اللوحة الجديدة."
        )
    except Exception as e:
        print(f"[PANEL IMAGE] خطأ في الاستبدال: {e}")
        await message.reply("صار خطأ وأنا أحفظ الصورة ❌")


IMAGE_COMMANDS = {"صورة", "تغيير الصورة", "غير الصورة", "صورة اللوحة"}


def is_image_command(text: str) -> bool:
    t = text.strip().casefold()
    if t.startswith("!"):
        t = t[1:].strip()
    return t in IMAGE_COMMANDS


intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
intents.members = True


async def safe_followup_send(interaction: discord.Interaction, *args, **kwargs) -> None:
    """إرسال followup بأمان."""
    try:
        await interaction.followup.send(*args, **kwargs)
    except Exception as e:
        print(f"[FOLLOWUP SEND ERROR] {e}")


# ==============================
# نافذة إدخال الآيدي
# ==============================

class UserIDModal(ui.Modal):
    def __init__(self, image_type: str, panel_message=None):
        super().__init__(title="SMH • البحث عن صورة")
        self.image_type = image_type
        self.panel_message = panel_message

        self.user_id = ui.TextInput(
            label="آيدي الشخص (اختياري)",
            placeholder="أدخل آيدي الشخص لعرض صورته، أو اتركه فارغًا لعرض صورتك",
            required=False,
            min_length=0,
            max_length=20,
        )
        self.add_item(self.user_id)

    async def on_submit(self, interaction: discord.Interaction):
        entered_id = self.user_id.value.strip()

        await interaction.response.defer(ephemeral=True, thinking=True)

        try:
            if entered_id:
                if not entered_id.isdigit() or not (17 <= len(entered_id) <= 20):
                    await safe_followup_send(
                        interaction,
                        "❌ الآيدي غير صحيح. تأكد من إدخال Discord ID صحيح.",
                        ephemeral=True,
                    )
                    return

                user = await interaction.client.fetch_user(int(entered_id))
            else:
                user = await interaction.client.fetch_user(interaction.user.id)

            if self.image_type == "avatar":
                avatar_url = user.display_avatar.with_size(4096).url

                embed = discord.Embed(
                    title="SMH • Avatar",
                    description=f"**الافتار الخاص بـ {user.name}**",
                    color=discord.Color.red(),
                )
                embed.set_image(url=avatar_url)
                embed.set_footer(text="SMH • Avatar System")

                await safe_followup_send(
                    interaction,
                    embed=embed,
                    ephemeral=True,
                )

            elif self.image_type == "banner":
                if user.banner is None:
                    await safe_followup_send(
                        interaction,
                        "❌ هذا الشخص لا يمتلك بنر في حسابه.",
                        ephemeral=True,
                    )
                    return

                banner_url = user.banner.with_size(4096).url

                embed = discord.Embed(
                    title="SMH • Banner",
                    description=f"**بنر الحساب: {user.name}**",
                    color=discord.Color.red(),
                )
                embed.set_image(url=banner_url)
                embed.set_footer(text="SMH • Banner System")

                await safe_followup_send(
                    interaction,
                    embed=embed,
                    ephemeral=True,
                )

        except discord.NotFound:
            await safe_followup_send(
                interaction,
                "❌ لم يتم العثور على هذا الحساب.",
                ephemeral=True,
            )

        except discord.Forbidden:
            await safe_followup_send(
                interaction,
                "❌ لا يمكن الوصول إلى هذا الحساب.",
                ephemeral=True,
            )

        except discord.HTTPException as e:
            print(f"[MODAL HTTP ERROR] {e}")
            await safe_followup_send(
                interaction,
                "❌ حدث خطأ أثناء التواصل مع ديسكورد. حاول مرة ثانية بعد قليل.",
                ephemeral=True,
            )

        except Exception as e:
            print(f"[MODAL ERROR] {e}")
            await safe_followup_send(
                interaction,
                "❌ حدث خطأ غير متوقع، حاول مرة ثانية.",
                ephemeral=True,
            )


# ==============================
# القائمة المنسدلة
# ==============================

class AvatarBannerSelect(ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label="Avatar",
                description="عرض افتار الحساب",
                value="avatar",
            ),
            discord.SelectOption(
                label="Banner",
                description="عرض بنر الحساب",
                value="banner",
            ),
        ]

        super().__init__(
            placeholder="اختر الصورة التي تريد...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="smh:avatar_banner_select",
        )

    async def callback(self, interaction: discord.Interaction):
        selected = self.values[0]

        try:
            await interaction.response.send_modal(
                UserIDModal(selected, interaction.message)
            )
            await interaction.message.edit(
                view=AvatarBannerView()
            )
        except Exception as e:
            print(f"[SELECT CALLBACK ERROR] {e}")
            try:
                if not interaction.response.is_done():
                    await interaction.response.send_message(
                        "❌ تعذر فتح النافذة، حاول مرة ثانية.",
                        ephemeral=True,
                    )
            except Exception:
                pass


# ==============================
# واجهة القائمة
# ==============================

class AvatarBannerView(ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(AvatarBannerSelect())


# ==============================
# إرسال لوحة SMH
# ==============================

async def send_panel(channel: discord.abc.Messageable):
    embed = discord.Embed(
        title="SMH",
        description=(
            "مرحباً بك في نظام Profile\n\n"
            "اختر من القائمة بالأسفل نوع الصورة التي تريد البحث عنها.\n\n"
            "يمكنك إدخال آيدي أي شخص لعرض صورته أو ترك الخانة فارغة لعرض صورتك."
        ),
        color=discord.Color.red(),
    )

    embed.set_footer(text="SMH • Avatar & Banner System")

    view = AvatarBannerView()

    try:
        if IMAGE_PATH.exists():
            file = discord.File(IMAGE_PATH, filename="smh_panel.png")
            embed.set_image(url="attachment://smh_panel.png")

            await channel.send(
                embed=embed,
                view=view,
                file=file,
            )
        else:
            print(f"[SEND PANEL ERROR] الملف غير موجود: {IMAGE_PATH}")
            await channel.send(
                embed=embed,
                view=view,
            )

    except Exception as e:
        print(f"[SEND PANEL ERROR] {e}")


# ==============================
# البوت مع تسجيل القائمة الدائمة
# ==============================

class AvatarBot(commands.Bot):
    async def setup_hook(self):
        self.add_view(AvatarBannerView())


bot = AvatarBot(
    command_prefix="!",
    intents=intents,
    help_command=None,
)


# ==============================
# أمر إرسال القائمة: SMH فقط
# ==============================

@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    if message.guild and is_image_command(message.content):
        if message.author.guild_permissions.administrator:
            await replace_panel_image(message)
        await bot.process_commands(message)
        return

    if message.guild and message.content.strip().casefold() == "smh":
        if message.author.guild_permissions.administrator:
            await send_panel(message.channel)

    await bot.process_commands(message)


# ==============================
# تشغيل البوت
# ==============================

@bot.event
async def on_ready():
    print("--------------------------------")
    print("تم تشغيل بوت SMH بنجاح")
    print(f"اسم البوت: {bot.user}")
    print(f"ID: {bot.user.id}")
    print("--------------------------------")


if __name__ == "__main__":
    if not TOKEN:
        raise RuntimeError("TOKEN غير موجود في متغيرات البيئة.")
    start_keep_alive_server()
    bot.run(TOKEN)
