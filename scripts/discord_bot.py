from __future__ import annotations

import os

import discord
import httpx
from discord import app_commands

from app.time_utils import local_today
from scripts.discord_common import NUTRIENT_LABELS

API_URL = os.getenv("NUTRIFLOW_API_URL", "http://nutriflow-api:8000").rstrip("/")
API_KEY = os.getenv("NUTRIFLOW_API_KEY", "")
BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "")
GUILD_ID = os.getenv("DISCORD_GUILD_ID", "")


class NutriFlowAPI:
    def __init__(self) -> None:
        headers = {"X-API-Key": API_KEY} if API_KEY else {}
        timeout = httpx.Timeout(150.0, connect=10.0)
        self.client = httpx.AsyncClient(
            base_url=API_URL,
            headers=headers,
            timeout=timeout,
        )

    async def get(self, path: str, params: dict | None = None):  # type: ignore[no-untyped-def]
        response = await self.client.get(path, params=params)
        response.raise_for_status()
        return response.json()

    async def post(self, path: str, payload: dict):  # type: ignore[no-untyped-def]
        response = await self.client.post(path, json=payload)
        response.raise_for_status()
        return response.json()

    async def put(self, path: str, payload: dict):  # type: ignore[no-untyped-def]
        response = await self.client.put(path, json=payload)
        response.raise_for_status()
        return response.json()

    async def close(self) -> None:
        await self.client.aclose()


api = NutriFlowAPI()


class NutriFlowDiscordClient(discord.Client):
    async def close(self) -> None:
        if not api.client.is_closed:
            await api.close()
        await super().close()


intents = discord.Intents.default()
intents.message_content = False
intents.members = False
client = NutriFlowDiscordClient(intents=intents)
tree = app_commands.CommandTree(client)
commands_synced = False


def summary_embed(summary: dict) -> discord.Embed:
    embed = discord.Embed(
        title=f"今日營養摘要｜{summary['date']}",
        color=discord.Color.from_rgb(32, 117, 78),
        description=("今天尚未建立飲食紀錄。" if not summary["items"] else None),
    )
    for nutrient, (label, unit) in NUTRIENT_LABELS.items():
        consumed = summary["estimated_totals"].get(nutrient, 0)
        goal = summary["nutrient_targets"].get(nutrient)
        remaining = summary["remaining_nutrients"].get(nutrient)
        if goal is None:
            value = f"已食用 **{consumed:g} {unit}**\n尚未設定目標"
        elif remaining >= 0:
            value = f"已食用 **{consumed:g} / {goal:g} {unit}**\n剩餘 {remaining:g} {unit}"
        else:
            value = f"已食用 **{consumed:g} / {goal:g} {unit}**\n⚠ 已超過 {abs(remaining):g} {unit}"
        embed.add_field(name=label, value=value, inline=True)
    embed.set_footer(text="依食物代換表估算，不取代醫師或營養師建議。")
    return embed


async def exact_food(name: str) -> dict | None:
    foods = await api.get("/api/foods", {"query": name})
    normalized = name.strip().lower()
    for food in foods:
        candidates = [food["name"], *food["aliases"]]
        if any(candidate.lower() == normalized for candidate in candidates):
            return food
    return foods[0] if len(foods) == 1 else None


class MealConfirmation(discord.ui.View):
    def __init__(self, owner_id: int, meal_name: str, raw_text: str, items: list[dict]):
        super().__init__(timeout=300)
        self.owner_id = owner_id
        self.meal_name = meal_name
        self.raw_text = raw_text
        self.items = items
        self.finished = False

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("只有發起這筆紀錄的人可以確認。", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="確認保存", style=discord.ButtonStyle.success, emoji="✅")
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.finished:
            await interaction.response.send_message("這筆紀錄已處理。", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        payload = {
            "eaten_at": local_today().isoformat(),
            "meal_name": self.meal_name,
            "raw_text": self.raw_text,
            "items": [
                {"food_name": item["food_name"], "amount": item["amount"]}
                for item in self.items
            ],
        }
        await api.post("/api/meals", payload)
        self.finished = True
        for child in self.children:
            child.disabled = True  # type: ignore[attr-defined]
        await interaction.edit_original_response(content="✅ 已保存飲食紀錄。", view=self)

    @discord.ui.button(label="取消", style=discord.ButtonStyle.secondary, emoji="✖️")
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.finished = True
        for child in self.children:
            child.disabled = True  # type: ignore[attr-defined]
        await interaction.response.edit_message(content="已取消，不會寫入飲食紀錄。", view=self)

    async def on_error(
        self,
        interaction: discord.Interaction,
        error: Exception,
        item: discord.ui.Item,
    ) -> None:
        await send_interaction_error(interaction, friendly_error(error))
        print(f"Discord meal confirmation error: {error!r}")


@client.event
async def on_ready() -> None:
    global commands_synced
    if not commands_synced:
        if GUILD_ID:
            guild = discord.Object(id=int(GUILD_ID))
            tree.copy_global_to(guild=guild)
            await tree.sync(guild=guild)
        else:
            await tree.sync()
        commands_synced = True
    # Warm Discord's REST session before the first interaction. Discord requires
    # an acknowledgement within three seconds, so the first command should not
    # pay DNS/TLS setup costs.
    await client.application_info()
    await client.change_presence(activity=discord.Game(name="/nutriflow_help"))
    print(f"NutriFlow Discord bot ready as {client.user}")


@client.event
async def on_interaction(interaction: discord.Interaction) -> None:
    age = (discord.utils.utcnow() - interaction.created_at).total_seconds()
    command_name = interaction.command.name if interaction.command else "component"
    print(f"Discord interaction received: {command_name}, age={age:.3f}s")


@tree.command(name="today", description="查看今天的營養攝取、剩餘量與超標狀態")
async def today(interaction: discord.Interaction) -> None:
    await interaction.response.defer(ephemeral=True)
    summary = await api.get("/api/meals/daily", {"day": local_today().isoformat()})
    await interaction.followup.send(embed=summary_embed(summary), ephemeral=True)


@tree.command(name="goal", description="設定或查看每日營養目標")
@app_commands.describe(
    calories="每日熱量 kcal",
    protein="每日蛋白質 g",
    carbs="每日碳水化合物 g",
    fat="每日脂肪 g",
)
async def goal(
    interaction: discord.Interaction,
    calories: float | None = None,
    protein: float | None = None,
    carbs: float | None = None,
    fat: float | None = None,
) -> None:
    await interaction.response.defer(ephemeral=True)
    current = (await api.get("/api/settings/nutrient-targets"))["targets"]
    updates = {
        key: value
        for key, value in {
            "calories": calories,
            "protein_g": protein,
            "carbs_g": carbs,
            "fat_g": fat,
        }.items()
        if value is not None
    }
    if updates:
        current.update(updates)
        current = (await api.put("/api/settings/nutrient-targets", {"targets": current}))[
            "targets"
        ]
    lines = []
    for nutrient, (label, unit) in NUTRIENT_LABELS.items():
        value = current.get(nutrient)
        lines.append(f"• {label}：{value:g} {unit}" if value is not None else f"• {label}：未設定")
    prefix = "✅ 已更新目標\n" if updates else "目前的每日目標\n"
    await interaction.followup.send(prefix + "\n".join(lines), ephemeral=True)


MEAL_CHOICES = [
    app_commands.Choice(name="早餐", value="早餐"),
    app_commands.Choice(name="午餐", value="午餐"),
    app_commands.Choice(name="晚餐", value="晚餐"),
    app_commands.Choice(name="點心", value="點心"),
]


@tree.command(name="log", description="用自然語言解析餐點，確認後才保存")
@app_commands.describe(meal="餐別", text="例如：80克白飯和60克雞胸肉")
@app_commands.choices(meal=MEAL_CHOICES)
async def log_meal(
    interaction: discord.Interaction,
    meal: app_commands.Choice[str],
    text: str,
) -> None:
    await interaction.response.defer(ephemeral=True)
    parsed = await api.post("/api/meals/parse", {"text": text})
    if not parsed["items"]:
        await interaction.followup.send("目前無法辨識食物，請使用食物表中的名稱。", ephemeral=True)
        return
    lines = [
        f"• {item['food_name']}：{item['amount']:g}{item['unit']}（約 {item['servings']:g} 份）"
        + (f"\n  ⚠ {item['warning']}" if item["warning"] else "")
        for item in parsed["items"]
    ]
    view = MealConfirmation(interaction.user.id, meal.value, text, parsed["items"])
    await interaction.followup.send(
        "請確認這筆餐點：\n" + "\n".join(lines), view=view, ephemeral=True
    )


@tree.command(name="recommend", description="依今天剩餘營養與你的常吃食物推薦")
async def recommend(interaction: discord.Interaction) -> None:
    await interaction.response.defer(ephemeral=True)
    foods = await api.get(
        "/api/foods/smart-recommendations",
        {"day": local_today().isoformat(), "limit": 5},
    )
    lines = [
        f"**{index}. {food['name']}**｜{food['serving_amount']:g}{food['serving_unit']}／份\n"
        f"{food['reason']}；約 {food['calories']:g} kcal、蛋白質 {food['protein_g']:g} g"
        for index, food in enumerate(foods, 1)
    ]
    await interaction.followup.send(
        "依今天剩餘目標與使用習慣排序：\n\n" + "\n\n".join(lines)
        + "\n\n僅供飲食安排參考。",
        ephemeral=True,
    )


@tree.command(name="favorite", description="加入或移除常吃食物")
@app_commands.describe(food="食物名稱", remove="勾選後從常吃移除")
async def favorite(
    interaction: discord.Interaction, food: str, remove: bool = False
) -> None:
    await interaction.response.defer(ephemeral=True)
    matched = await exact_food(food)
    if matched is None:
        await interaction.followup.send("找不到唯一符合的食物，請輸入完整名稱。", ephemeral=True)
        return
    updated = await api.put(
        f"/api/foods/{matched['id']}/favorite", {"is_favorite": not remove}
    )
    action = "移除常吃" if remove else "加入常吃"
    await interaction.followup.send(f"✅ {updated['name']}已{action}。", ephemeral=True)


@tree.command(name="ask", description="查詢已匯入的飲食文件，回答會附來源頁碼")
@app_commands.describe(question="想查詢的飲食問題")
async def ask(interaction: discord.Interaction, question: str) -> None:
    await interaction.response.defer(ephemeral=True)
    result = await api.post(
        "/api/knowledge/query",
        {
            "question": question,
            "top_k": 4,
            "use_llm": True,
            "conversation_id": f"discord:{interaction.user.id}",
        },
    )
    citations = "\n".join(
        f"• {item['source_name']} 第 {item['page_number']} 頁"
        for item in result["citations"][:4]
    )
    message = f"{result['answer']}\n\n**來源**\n{citations or '沒有找到來源'}"
    await interaction.followup.send(message[:1900], ephemeral=True)


@tree.command(name="nutriflow_help", description="顯示 NutriFlow Bot 可使用的指令")
async def help_command(interaction: discord.Interaction) -> None:
    message = (
        "**NutriFlow Bot 指令**\n"
        "`/today` 今日營養摘要\n"
        "`/goal` 查看或設定營養目標\n"
        "`/log` 解析餐點，按鈕確認後保存\n"
        "`/recommend` 依剩餘營養與常吃食物推薦\n"
        "`/favorite` 管理常吃食物\n"
        "`/ask` 查詢有來源的飲食文件"
    )
    await interaction.response.send_message(message, ephemeral=True)


@tree.error
async def command_error(
    interaction: discord.Interaction, error: app_commands.AppCommandError
) -> None:
    await send_interaction_error(interaction, friendly_error(error))
    print(f"Discord command error: {error!r}")


def friendly_error(error: Exception) -> str:
    original = error.original if isinstance(error, app_commands.CommandInvokeError) else error
    if isinstance(original, httpx.HTTPStatusError):
        try:
            detail = original.response.json().get("detail")
            if detail:
                return str(detail)
        except (AttributeError, ValueError):
            pass
    if isinstance(original, httpx.RequestError):
        return "目前無法連線到飲食服務，請稍後再試。"
    return "操作失敗，請稍後再試。"


async def send_interaction_error(
    interaction: discord.Interaction, message: str
) -> None:
    try:
        if interaction.response.is_done():
            await interaction.followup.send(message, ephemeral=True)
        else:
            await interaction.response.send_message(message, ephemeral=True)
    except discord.HTTPException as response_error:
        print(f"Unable to deliver Discord error response: {response_error!r}")


def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("DISCORD_BOT_TOKEN is required")
    client.run(BOT_TOKEN)


if __name__ == "__main__":
    main()

