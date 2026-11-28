"""Bubble Bloom - เกมบริหารร้านชาไข่มุกน่ารักด้วย Python และ Tkinter เท่านั้น."""

import json
import random
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

try:
    import winsound
except ImportError:
    winsound = None


APP_DIR = Path(__file__).resolve().parent
SAVE_FILE = APP_DIR / "bubble_bloom_save.json"
MUSIC_FILE = APP_DIR / "bubble_bloom_music.wav"

# สีหลักของเกม
SKY = "#F5F7FF"
WHITE = "#FFFFFF"
INK = "#453B61"
MUTED = "#958DAA"
PINK = "#FF8FB5"
PINK_DARK = "#E86E98"
PINK_PALE = "#FFE6F0"
PURPLE = "#8876E8"
PURPLE_PALE = "#ECE8FF"
MINT = "#8ED7C0"
MINT_PALE = "#E2F7F0"
YELLOW = "#FFD978"
YELLOW_PALE = "#FFF5D8"
BORDER = "#E9E5F3"
RED = "#F08098"

DAYS_TO_PLAY = 7
WIN_COINS = 500
DAILY_RENT = 25
SHELF_LIFE_DAYS = 2

INGREDIENTS = {
    "tea": {"name": "ชา", "icon": "🍵", "cost": 5, "color": MINT, "initial": 6},
    "milk": {"name": "นม", "icon": "🥛", "cost": 7, "color": "#BFC7F6", "initial": 6},
    "pearls": {"name": "ไข่มุก", "icon": "●", "cost": 4, "color": "#74553D", "initial": 5},
    "cups": {"name": "แก้ว", "icon": "🥤", "cost": 2, "color": PINK, "initial": 7},
}
CUP_BUNDLE_COST = sum(item["cost"] for item in INGREDIENTS.values())

EVENTS = [
    {"name": "วันปกติ", "icon": "☀", "text": "อากาศดี ลูกค้าแวะมาเรื่อย ๆ", "factor": 1.0, "rent": 25, "color": YELLOW, "background": "#E8E4FF"},
    {"name": "ฝนตกปรอย ๆ", "icon": "☂", "text": "คนออกจากบ้านน้อยลง แต่ยังมีลูกค้าแวะซื้อ", "factor": 0.72, "rent": 22, "color": "#98B7E7", "background": "#DDEBFA"},
    {"name": "รีวิวไวรัล!", "icon": "✦", "text": "ครีเอเตอร์รีวิวร้าน ลูกค้าแวะมามากขึ้นและค่าเช่าสูงขึ้น", "factor": 1.15, "rent": 34, "color": PINK, "background": "#FBE1EF"},
    {"name": "วันเงินเดือนออก", "icon": "♥", "text": "ลูกค้ามีกำลังซื้อเพิ่ม แวะมามากขึ้น แต่ค่าเช่าแพงเป็นพิเศษ", "factor": 1.1, "rent": 58, "color": PURPLE, "background": "#FFF0C9"},
    {"name": "โปรโมชันร้านข้าง ๆ", "icon": "!", "text": "คู่แข่งลดราคา ลูกค้าของเราลดลง", "factor": 0.78, "rent": 25, "color": RED, "background": "#FCE4E8"},
    {"name": "วันสิ้นเดือน (สิ้นใจ)", "icon": "◔", "text": "คนยังแวะร้านตามปกติ แต่จะลังเลถ้าราคาชานมแพง", "factor": 1.0, "price_sensitivity": 1.6, "rent": 18, "color": "#8390A8", "background": "#E4E8EF"},
]


def default_state():
    """คืนค่าสถานะเกมเริ่มต้นที่เล่นจบได้ภายใน 7 วัน."""
    return {
        "day": 1,
        "coins": 220,
        "price": 37,
        "inventory": {key: item["initial"] for key, item in INGREDIENTS.items()},
        "revenue": 0,
        "total_expenses": 0,
        "total_rent": 0,
        "total_sales": 0,
        "total_waste": 0,
        "stock_batches": {key: [{"quantity": item["initial"], "age": 0}]
                          for key, item in INGREDIENTS.items()},
        "reputation": 1,
        "history": [],
    }


def servings_available(inventory):
    """จำนวนแก้วสูงสุดที่ขายได้จากวัตถุดิบที่มี."""
    return min(inventory.get(key, 0) for key in INGREDIENTS)


def servings_with_order(inventory, order):
    """แก้วที่ร้านทำได้เมื่อบวกจำนวนวัตถุดิบในตะกร้าที่กำลังเลือก."""
    return min(inventory.get(key, 0) + order.get(key, 0) for key in INGREDIENTS)


def net_profit(state):
    """กำไรสุทธิจากรายรับ หักต้นทุนวัตถุดิบที่ขายและค่าเช่าแล้ว."""
    ingredient_cost = sum(item["cost"] for item in INGREDIENTS.values())
    return state["revenue"] - (state["total_sales"] * ingredient_cost) - state["total_rent"]


def reached_goal(coins):
    """ภารกิจสำเร็จเมื่อเงินคงเหลือรวมทุนเริ่มต้นถึง 500 เหรียญ."""
    return coins >= WIN_COINS


def sync_stock_batches(state):
    """ปรับล็อตวัตถุดิบให้ตรงกับสต็อกปัจจุบัน (รองรับสถานะที่มาจากชุดทดสอบด้วย)."""
    batches = state.setdefault("stock_batches", {})
    for key in INGREDIENTS:
        batches.setdefault(key, [])
        batch_count = sum(batch["quantity"] for batch in batches[key])
        difference = state["inventory"].get(key, 0) - batch_count
        if difference > 0:
            batches[key].append({"quantity": difference, "age": 0})
        elif difference < 0:
            remove = -difference
            for batch in sorted(batches[key], key=lambda item: item["age"]):
                taken = min(batch["quantity"], remove)
                batch["quantity"] -= taken
                remove -= taken
                if remove == 0:
                    break
            batches[key] = [batch for batch in batches[key] if batch["quantity"] > 0]


def age_and_expire_stock(state):
    """เพิ่มอายุสต็อกหนึ่งวันและทิ้งล็อตที่มีอายุครบสองวัน."""
    sync_stock_batches(state)
    expired = {}
    for key, batches in state["stock_batches"].items():
        retained = []
        discarded = 0
        for batch in batches:
            batch["age"] += 1
            if batch["age"] >= SHELF_LIFE_DAYS:
                discarded += batch["quantity"]
            else:
                retained.append(batch)
        state["stock_batches"][key] = retained
        state["inventory"][key] = sum(batch["quantity"] for batch in retained)
        if discarded:
            expired[key] = discarded
    expired_count = sum(expired.values())
    state["total_waste"] = state.get("total_waste", 0) + expired_count
    return expired


def consume_stock(state, key, quantity):
    """ใช้วัตถุดิบจากล็อตที่เก่าที่สุดก่อน."""
    sync_stock_batches(state)
    remaining = quantity
    for batch in sorted(state["stock_batches"][key], key=lambda item: item["age"], reverse=True):
        used = min(batch["quantity"], remaining)
        batch["quantity"] -= used
        remaining -= used
        if remaining == 0:
            break
    state["stock_batches"][key] = [batch for batch in state["stock_batches"][key] if batch["quantity"] > 0]
    state["inventory"][key] -= quantity


def price_multiplier(price, price_sensitivity=1.0):
    """ราคาไม่เกิน 37 ดึงดูดลูกค้า ส่วนราคาที่แพงกว่าจะลดกำลังซื้อ."""
    if price <= 37:
        return min(1.2, 1.0 + ((37 - price) * 0.012))
    premium = price - 37
    return max(0.05, 1.0 - (premium * 0.035 * price_sensitivity))


def calculate_customers(price, reputation, event_factor, base_customers,
                        capacity=None, price_sensitivity=1.0):
    """คำนวณคนที่มาโดยอิงจำนวนแก้วพร้อมขาย ราคา ชื่อเสียง และเหตุการณ์."""
    if capacity is None:
        capacity = base_customers
    if capacity <= 0:
        return 0
    random_traffic = max(3, min(9, base_customers))
    crowd_factor = 0.60 + ((random_traffic - 6) * 0.0065)
    reputation_factor = 0.9 + (max(0, min(5, reputation)) * 0.025)
    expected_customers = (
        capacity * crowd_factor * reputation_factor * event_factor
        * price_multiplier(price, price_sensitivity)
    )
    return max(0, round(expected_customers))


def resolve_day(state, event, base_customers):
    """ขายชานมหนึ่งวันและคืนข้อมูลผลลัพธ์ โดยแก้ไขสถานะเกมที่รับเข้ามา."""
    possible = servings_available(state["inventory"])
    demand = calculate_customers(
        state["price"], state["reputation"], event["factor"], base_customers,
        capacity=possible, price_sensitivity=event.get("price_sensitivity", 1.0),
    )
    sold = min(possible, demand)
    for key in INGREDIENTS:
        consume_stock(state, key, sold)
    income = sold * state["price"]
    unit_cost = sum(item["cost"] for item in INGREDIENTS.values())
    rent = event.get("rent", DAILY_RENT)
    daily_profit = income - (sold * unit_cost) - rent
    state["coins"] += income - rent
    state["revenue"] += income
    state["total_rent"] += rent
    state["total_sales"] += sold
    if sold >= demand and demand >= 8:
        state["reputation"] = min(5, state["reputation"] + 1)
    elif sold == 0:
        state["reputation"] = max(0, state["reputation"] - 1)
    expired = age_and_expire_stock(state)
    result = {"day": state["day"], "event": event["name"], "event_icon": event["icon"],
              "event_text": event["text"], "demand": demand, "sold": sold,
              "income": income, "price": state["price"], "rent": rent,
              "daily_profit": daily_profit, "stock_before": possible,
              "unsold_capacity": possible - sold,
              "expired": expired, "expired_total": sum(expired.values()),
              "remaining": servings_available(state["inventory"])}
    state["history"].append(result)
    state["day"] += 1
    return result


def purchase_ingredients(state, order):
    """ซื้อจำนวนที่เลือกไว้ หากเกินงบจะไม่เปลี่ยนข้อมูลเกม."""
    total = sum(INGREDIENTS[key]["cost"] * amount for key, amount in order.items())
    if total <= 0 or total > state["coins"]:
        return False, total
    sync_stock_batches(state)
    for key, amount in order.items():
        state["inventory"][key] += amount
        state["stock_batches"][key].append({"quantity": amount, "age": 0})
    state["coins"] -= total
    state["total_expenses"] += total
    return True, total


def purchase_one_cup_bundle(state):
    """ซื้อวัตถุดิบทุกชนิดอย่างละหนึ่งชิ้นสำหรับทำเพิ่มหนึ่งแก้ว."""
    return purchase_ingredients(state, {key: 1 for key in INGREDIENTS})


def stock_expiring_after_close(state):
    """สรุปวัตถุดิบที่จะหมดอายุเมื่อปิดร้านวันนี้."""
    sync_stock_batches(state)
    return {
        key: sum(batch["quantity"] for batch in state["stock_batches"][key]
                 if batch["age"] >= SHELF_LIFE_DAYS - 1)
        for key in INGREDIENTS
        if any(batch["age"] >= SHELF_LIFE_DAYS - 1 and batch["quantity"] > 0
               for batch in state["stock_batches"][key])
    }


def refund_ingredient(state, basket, key):
    """คืนวัตถุดิบที่เพิ่งซื้อวันนี้ แล้วคืนเงินเข้ากระเป๋าทันที."""
    if basket.get(key, 0) <= 0:
        return False
    sync_stock_batches(state)
    fresh_batch = None
    for batch in sorted(state["stock_batches"][key], key=lambda item: item["age"]):
        if batch["age"] == 0 and batch["quantity"] > 0:
            fresh_batch = batch
            break
    if fresh_batch is None:
        return False
    fresh_batch["quantity"] -= 1
    basket[key] -= 1
    state["inventory"][key] -= 1
    state["stock_batches"][key] = [batch for batch in state["stock_batches"][key] if batch["quantity"] > 0]
    refund = INGREDIENTS[key]["cost"]
    state["coins"] += refund
    state["total_expenses"] -= refund
    return True


def load_profile():
    """เก็บเฉพาะสถิติสูงสุด ไม่บันทึกเกมที่กำลังเล่นเพื่อให้เริ่มใหม่ง่าย."""
    try:
        with open(SAVE_FILE, "r", encoding="utf-8") as file:
            saved = json.load(file)
        return {"best_coins": int(saved.get("best_coins", 0)),
                "best_sales": int(saved.get("best_sales", 0))}
    except (OSError, ValueError, json.JSONDecodeError):
        return {"best_coins": 0, "best_sales": 0}


def save_profile(profile):
    with open(SAVE_FILE, "w", encoding="utf-8") as file:
        json.dump(profile, file, ensure_ascii=False, indent=2)


class BubbleBloomGame:
    def __init__(self, root):
        self.root = root
        self.root.title("Bubble Bloom | ร้านชาไข่มุกของฉัน")
        self.root.geometry("1180x860")
        self.root.minsize(1000, 790)
        self.root.configure(bg=SKY)
        self.root.option_add("*Font", ("Leelawadee UI", 10))
        self.state = default_state()
        self.profile = load_profile()
        self.music_enabled = True
        self.music_available = winsound is not None and MUSIC_FILE.is_file()
        self.game_started = False
        self.last_result = None
        self.selling_in_progress = False
        self.pending_after_ids = set()
        self.basket = {key: 0 for key in INGREDIENTS}
        self.day_event = random.choice(EVENTS)
        self.day_opened = False
        self.configure_styles()
        self.build_shell()
        self.show_title()
        self.update_music_button()
        self.start_background_music()
        self.root.protocol("WM_DELETE_WINDOW", self.close_app)

    def configure_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Game.Horizontal.TProgressbar", troughcolor="#EEEAF7", background=PINK,
                        bordercolor="#EEEAF7", lightcolor=PINK, darkcolor=PINK, thickness=9)

    def build_shell(self):
        self.shell = tk.Frame(self.root, bg=SKY)
        self.shell.pack(fill="both", expand=True, padx=22, pady=18)
        self.header = tk.Frame(self.shell, bg=SKY)
        self.header.pack(fill="x", pady=(0, 13))
        self.header.grid_columnconfigure(1, weight=1)

        logo = tk.Frame(self.header, bg=SKY)
        logo.grid(row=0, column=0, sticky="w")
        tk.Label(logo, text="●", bg=SKY, fg=PINK, font=("Leelawadee UI", 26, "bold")).pack(side="left")
        labels = tk.Frame(logo, bg=SKY)
        labels.pack(side="left", padx=6)
        tk.Label(labels, text="BUBBLE BLOOM", bg=SKY, fg=INK,
                 font=("Leelawadee UI", 16, "bold")).pack(anchor="w")
        tk.Label(labels, text="my little tea shop", bg=SKY, fg=MUTED,
                 font=("Leelawadee UI", 8, "bold")).pack(anchor="w")

        self.hud = tk.Frame(self.header, bg=SKY)
        self.hud.grid(row=0, column=2, sticky="e")
        self.day_badge = self.make_badge(self.hud, "DAY 1 / 7", PURPLE_PALE, PURPLE)
        self.day_badge.pack(side="left", padx=4)
        self.coin_badge = self.make_badge(self.hud, "✦ 220", YELLOW_PALE, "#B88928")
        self.coin_badge.pack(side="left", padx=4)
        self.music_button = tk.Button(self.hud, text="♫ ปิดเพลง", command=self.toggle_music,
                                      bg=PURPLE_PALE, fg=PURPLE, activebackground="#DED8FF",
                                      activeforeground=PURPLE, relief="flat", bd=0, padx=12, pady=6,
                                      highlightthickness=1, highlightbackground="#D9D2F5",
                                      font=("Leelawadee UI", 9, "bold"), cursor="hand2")
        self.music_button.pack(side="left", padx=(5, 0))
        self.restart_button = tk.Button(self.hud, text="↻ เริ่มใหม่", command=self.confirm_restart,
                                        bg=SKY, fg=MUTED, relief="flat", bd=0, padx=8,
                                        font=("Leelawadee UI", 9, "bold"), cursor="hand2")
        self.restart_button.pack(side="left", padx=(7, 0))
        self.home_button = tk.Button(self.hud, text="⌂ หน้าแรก", command=self.go_home,
                                     bg=SKY, fg=PINK_DARK, relief="flat", bd=0, padx=8,
                                     font=("Leelawadee UI", 9, "bold"), cursor="hand2")
        self.home_button.pack(side="left", padx=(5, 0))
        self.stage = tk.Frame(self.shell, bg=SKY)
        self.stage.pack(fill="both", expand=True)

    def make_badge(self, parent, text, bg, fg):
        return tk.Label(parent, text=text, bg=bg, fg=fg, padx=12, pady=7,
                        font=("Leelawadee UI", 9, "bold"))

    def clear_stage(self):
        for child in self.stage.winfo_children():
            child.destroy()

    def card(self, parent, background=WHITE, pad=16):
        outer = tk.Frame(parent, bg=background, highlightthickness=1, highlightbackground=BORDER)
        inner = tk.Frame(outer, bg=background)
        inner.pack(fill="both", expand=True, padx=pad, pady=pad)
        return outer, inner

    def label(self, parent, text, size=10, color=INK, bold=False, bg=WHITE, **kwargs):
        return tk.Label(parent, text=text, bg=bg, fg=color,
                        font=("Leelawadee UI", size, "bold" if bold else "normal"), **kwargs)

    def game_button(self, parent, text, command, kind="pink", **kwargs):
        colors = {
            "pink": (PINK, WHITE, PINK_DARK),
            "purple": (PURPLE, WHITE, "#7060D0"),
            "soft": (PINK_PALE, PINK_DARK, "#FFD6E5"),
            "mint": (MINT_PALE, "#2D8C77", "#D0F1E7"),
        }
        bg, fg, active = colors[kind]
        return tk.Button(parent, text=text, command=command, bg=bg, fg=fg,
                         activebackground=active, activeforeground=fg, relief="flat", bd=0,
                         padx=17, pady=9, font=("Leelawadee UI", 10, "bold"),
                         cursor="hand2", **kwargs)

    def update_hud(self):
        day_text = "RESULT" if self.state["day"] > DAYS_TO_PLAY else f"DAY {self.state['day']} / {DAYS_TO_PLAY}"
        self.day_badge.configure(text=day_text)
        self.coin_badge.configure(text=f"✦ {self.state['coins']}")

    def update_music_button(self):
        if not self.music_available:
            self.music_button.configure(text="♫ ไม่มีเสียง", state="disabled", fg=MUTED,
                                        bg="#F0EEF5", highlightbackground="#E5E1ED")
        elif self.music_enabled:
            self.music_button.configure(text="♫ ปิดเพลง", state="normal", fg=PURPLE,
                                        bg=PURPLE_PALE, highlightbackground="#D9D2F5")
        else:
            self.music_button.configure(text="♫ เปิดเพลง", state="normal", fg=INK,
                                        bg=YELLOW_PALE, highlightbackground="#F2E2B8")

    def start_background_music(self):
        if not self.music_available or winsound is None:
            return
        try:
            winsound.PlaySound(
                str(MUSIC_FILE),
                winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP,
            )
            self.music_enabled = True
        except (OSError, RuntimeError):
            self.music_available = False
            self.music_enabled = False
        self.update_music_button()

    def stop_background_music(self):
        if winsound is not None:
            try:
                winsound.PlaySound(None, 0)
            except RuntimeError:
                self.music_available = False
        self.music_enabled = False
        self.update_music_button()

    def toggle_music(self):
        if not self.music_available:
            return
        if self.music_enabled:
            self.stop_background_music()
        else:
            self.start_background_music()

    def close_app(self):
        if winsound is not None:
            try:
                winsound.PlaySound(None, 0)
            except RuntimeError:
                pass
        self.root.destroy()

    def show_title(self):
        self.game_started = False
        self.restart_button.pack_forget()
        self.home_button.pack_forget()
        self.clear_stage()
        holder = tk.Frame(self.stage, bg=SKY)
        holder.pack(fill="both", expand=True)
        holder.grid_columnconfigure(0, weight=3)
        holder.grid_columnconfigure(1, weight=2)
        holder.grid_rowconfigure(0, weight=1)
        art_card, art = self.card(holder, "#E8E4FF", 0)
        art_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        canvas = tk.Canvas(art, bg="#E8E4FF", highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        canvas.bind("<Configure>", lambda event: self.draw_title_scene(canvas))
        info_card, info = self.card(holder, WHITE, 28)
        info_card.grid(row=0, column=1, sticky="nsew")
        self.label(info, "ยินดีต้อนรับเจ้าของร้าน!", 10, PINK_DARK, True).pack(anchor="w", pady=(20, 10))
        self.label(info, "Bubble\nBloom", 30, INK, True).pack(anchor="w")
        self.label(info, "บริหารร้านชานมเล็ก ๆ ของคุณ\nให้ได้เงินถึงเป้าหมายภายใน 7 วัน", 11, MUTED,
                   wraplength=280, justify="left").pack(anchor="w", pady=(14, 24))
        goal = tk.Frame(info, bg=YELLOW_PALE)
        goal.pack(fill="x", pady=(0, 22))
        tk.Label(goal, text="🎯", bg=YELLOW_PALE, font=("Segoe UI Emoji", 18)).pack(side="left", padx=(12, 8), pady=10)
        tk.Label(goal, text=f"ภารกิจ: เก็บเงินในร้านให้ถึง {WIN_COINS} เหรียญ (เริ่มที่ 220)", bg=YELLOW_PALE, fg="#95702A",
                 font=("Leelawadee UI", 9, "bold")).pack(side="left")
        self.game_button(info, "เริ่มเปิดร้าน  →", self.start_new_game, "pink").pack(fill="x")
        self.label(info, "เล่นง่าย: ซื้อของ • ตั้งราคา • เปิดร้าน", 8, MUTED, bg=WHITE).pack(pady=(13, 0))
        self.label(info, f"สถิติสูงสุด: {self.profile['best_coins']} เหรียญ  |  {self.profile['best_sales']} แก้ว", 8,
                   PURPLE, True, bg=WHITE).pack(pady=(9, 0))
        self.update_hud()

    def draw_title_scene(self, canvas):
        canvas.delete("all")
        width, height = max(500, canvas.winfo_width()), max(500, canvas.winfo_height())
        canvas.create_oval(-120, -90, width + 80, height + 140, fill="#D6D2FC", outline="")
        self.draw_cloud(canvas, 80, 72, 1.05)
        self.draw_cloud(canvas, width - 190, 120, 0.75)
        self.draw_shop(canvas, width / 2, height / 2 + 55, 1.18)
        canvas.create_text(width / 2, 42, text="OPEN YOUR DREAM TEA SHOP", fill=PURPLE,
                           font=("Leelawadee UI", 11, "bold"))
        self.draw_boba_cup(canvas, width * 0.23, height * 0.77, 1.0, PINK)
        self.draw_boba_cup(canvas, width * 0.78, height * 0.76, 0.8, MINT)
        for x, y in [(100, height - 70), (width - 100, height - 90), (width * .3, height - 25)]:
            canvas.create_text(x, y, text="✦", fill=PINK, font=("Segoe UI Symbol", 16, "bold"))

    def start_new_game(self):
        self.cancel_pending_callbacks()
        self.state = default_state()
        self.last_result = None
        self.selling_in_progress = False
        self.basket = {key: 0 for key in INGREDIENTS}
        self.day_event = random.choice(EVENTS)
        self.day_opened = False
        self.game_started = True
        self.restart_button.pack(side="left", padx=(7, 0))
        self.home_button.pack(side="left", padx=(5, 0))
        self.show_game()

    def go_home(self):
        """กลับหน้าเริ่มเกม และหยุดแอนิเมชันที่กำลังทำงานอยู่ให้ปลอดภัย."""
        self.cancel_pending_callbacks()
        self.selling_in_progress = False
        self.day_opened = False
        self.state = default_state()
        self.last_result = None
        self.basket = {key: 0 for key in INGREDIENTS}
        self.day_event = random.choice(EVENTS)
        self.show_title()

    def schedule(self, delay, callback):
        """ตั้งเวลาแอนิเมชันและเก็บ ID ไว้ยกเลิกได้เมื่อกลับหน้าแรก."""
        after_id = None

        def run_callback():
            self.pending_after_ids.discard(after_id)
            callback()

        after_id = self.root.after(delay, run_callback)
        self.pending_after_ids.add(after_id)
        return after_id

    def cancel_pending_callbacks(self):
        for after_id in tuple(self.pending_after_ids):
            try:
                self.root.after_cancel(after_id)
            except tk.TclError:
                pass
        self.pending_after_ids.clear()

    def confirm_restart(self):
        if self.selling_in_progress:
            messagebox.showinfo("กำลังขายของ", "รอแอนิเมชันจบก่อน แล้วค่อยเริ่มรอบใหม่นะ")
            return
        if messagebox.askyesno("เริ่มเกมใหม่", "ต้องการเริ่มเกมใหม่ใช่ไหม? ผลรอบนี้จะไม่ถูกบันทึก"):
            self.start_new_game()

    def show_game(self):
        self.clear_stage()
        self.update_hud()
        layout = tk.Frame(self.stage, bg=SKY)
        layout.pack(fill="both", expand=True)
        layout.grid_columnconfigure(0, weight=3)
        layout.grid_columnconfigure(1, weight=2, minsize=365)
        layout.grid_rowconfigure(0, weight=1)
        left = tk.Frame(layout, bg=SKY)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        right = tk.Frame(layout, bg=SKY)
        right.grid(row=0, column=1, sticky="nsew")
        self.build_game_scene(left)
        self.build_control_panel(right)

    def build_game_scene(self, parent):
        scene_card, scene = self.card(parent, "#E8E4FF", 0)
        scene_card.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(scene, bg="#E8E4FF", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda event: self.draw_game_scene(self.day_event))
        self.message_box = tk.Label(scene, text="", bg=WHITE, fg=INK, justify="left",
                                    wraplength=490, font=("Leelawadee UI", 13, "bold"),
                                    padx=18, pady=13, highlightthickness=1, highlightbackground="#E3DFF3")
        self.message_box.place(relx=.5, rely=.86, anchor="center")
        self.show_scene_message()

    def show_scene_message(self):
        if self.last_result:
            result = self.last_result
            message = (f"{result['event_icon']} {result['event']} — ขายได้ {result['sold']} แก้ว  "
                       f"ได้รับ +{result['income']} เหรียญ")
        else:
            message = "วันนี้พร้อมเปิดร้านแล้ว! ซื้อวัตถุดิบให้พอ แล้วตั้งราคาที่ลูกค้าชอบนะ"
        self.message_box.configure(text=message)

    def draw_game_scene(self, event=None):
        if not hasattr(self, "canvas") or not self.canvas.winfo_exists():
            return
        event = event or self.day_event
        canvas = self.canvas
        canvas.delete("all")
        width, height = max(520, canvas.winfo_width()), max(480, canvas.winfo_height())
        background = event.get("background", "#E8E4FF")
        canvas.configure(bg=background)
        canvas.create_rectangle(0, 0, width, height, fill=background, outline="")
        ground = "#D4EFCF" if event["name"] != "วันสิ้นเดือน (สิ้นใจ)" else "#D5DBE5"
        canvas.create_oval(-100, height * .55, width + 120, height + 150, fill=ground, outline="")
        self.draw_cloud(canvas, 70, 62, .75)
        self.draw_cloud(canvas, width - 150, 105, .65)
        self.draw_shop(canvas, width * .52, height * .48, 1.02)
        self.draw_boba_cup(canvas, width * .16, height * .71, .72, PINK)
        self.draw_customer(canvas, width * .78, height * .70, "#FFD6AA", "#7865B9")
        canvas.create_text(28, 28, anchor="nw", text=f"DAY {min(self.state['day'], DAYS_TO_PLAY)}", fill=PURPLE,
                           font=("Leelawadee UI", 11, "bold"))
        hearts = "♥" * self.state["reputation"] + "♡" * (5 - self.state["reputation"])
        canvas.create_text(width - 26, 28, anchor="ne", text=hearts, fill=PINK_DARK,
                           font=("Leelawadee UI", 13, "bold"))

    def draw_cloud(self, canvas, x, y, scale):
        color = "#FFFFFF"
        canvas.create_oval(x, y, x + 55 * scale, y + 34 * scale, fill=color, outline="")
        canvas.create_oval(x + 30 * scale, y - 16 * scale, x + 89 * scale, y + 34 * scale, fill=color, outline="")
        canvas.create_oval(x + 69 * scale, y + 4 * scale, x + 120 * scale, y + 37 * scale, fill=color, outline="")
        canvas.create_rectangle(x + 19 * scale, y + 20 * scale, x + 99 * scale, y + 38 * scale, fill=color, outline="")

    def draw_shop(self, canvas, x, y, scale):
        w, h = 260 * scale, 205 * scale
        canvas.create_rectangle(x - w / 2, y - h / 2 + 35, x + w / 2, y + h / 2, fill="#FFF9F3", outline="#D8BDAF", width=2)
        canvas.create_polygon(x - w / 2 - 16, y - h / 2 + 38, x, y - h / 2 - 20, x + w / 2 + 16, y - h / 2 + 38,
                              fill="#FFB1C8", outline="#E887A8", width=2)
        canvas.create_rectangle(x - w / 2 - 6, y - h / 2 + 34, x + w / 2 + 6, y - h / 2 + 65,
                                fill="#FFD7E5", outline="#E887A8", width=2)
        for offset in range(-100, 101, 40):
            canvas.create_rectangle(x + offset * scale, y - h / 2 + 34, x + (offset + 20) * scale, y - h / 2 + 65,
                                    fill="#FFF9F3", outline="")
        canvas.create_rectangle(x - 80 * scale, y - 15 * scale, x + 80 * scale, y + 43 * scale,
                                fill="#9D7D66", outline="#745B4B", width=2)
        canvas.create_rectangle(x - 68 * scale, y - 50 * scale, x + 68 * scale, y - 15 * scale,
                                fill=PINK, outline=PINK_DARK, width=2)
        canvas.create_text(x, y - 33 * scale, text="BUBBLE BLOOM", fill=WHITE,
                           font=("Leelawadee UI", max(9, int(12 * scale)), "bold"))
        canvas.create_oval(x - 32 * scale, y + 1 * scale, x + 32 * scale, y + 47 * scale,
                           fill="#765333", outline="#594027", width=2)
        for dx in (-16, 0, 16):
            canvas.create_oval(x + dx * scale - 3, y + 31 * scale, x + dx * scale + 3, y + 37 * scale,
                               fill="#352316", outline="")

    def draw_boba_cup(self, canvas, x, y, scale, color):
        w, h = 58 * scale, 77 * scale
        canvas.create_polygon(x - w / 2, y - h / 2, x + w / 2, y - h / 2, x + w * .38, y + h / 2,
                              x - w * .38, y + h / 2, fill="#FFFDFD", outline="#D3B6C2", width=2)
        canvas.create_rectangle(x - w / 2 - 4, y - h / 2 - 6, x + w / 2 + 4, y - h / 2 + 4,
                                fill=color, outline="#D3B6C2", width=1)
        canvas.create_rectangle(x - w * .38, y - 5 * scale, x + w * .38, y + h / 2 - 2,
                                fill=color, outline="")
        canvas.create_line(x, y - h / 2 - 25 * scale, x + 5 * scale, y - h / 2, fill="#7D9C6E", width=max(2, int(4 * scale)))
        for dx in (-12, 0, 12):
            canvas.create_oval(x + dx * scale - 4, y + h * .20, x + dx * scale + 4, y + h * .20 + 8,
                               fill="#61432E", outline="")
        canvas.create_oval(x - 15 * scale, y - 15 * scale, x - 9 * scale, y - 8 * scale, fill=INK, outline="")
        canvas.create_oval(x + 9 * scale, y - 15 * scale, x + 15 * scale, y - 8 * scale, fill=INK, outline="")
        canvas.create_arc(x - 9 * scale, y - 8 * scale, x + 9 * scale, y + 8 * scale, start=200, extent=140,
                          style="arc", outline=INK, width=2)

    def draw_customer(self, canvas, x, y, skin, shirt):
        canvas.create_oval(x - 31, y - 52, x + 31, y + 9, fill=skin, outline="#D9A98B", width=2)
        canvas.create_arc(x - 35, y - 61, x + 35, y - 2, start=180, extent=180, fill="#5C455F", outline="")
        canvas.create_oval(x - 13, y - 28, x - 7, y - 21, fill=INK, outline="")
        canvas.create_oval(x + 7, y - 28, x + 13, y - 21, fill=INK, outline="")
        canvas.create_arc(x - 10, y - 21, x + 10, y - 7, start=200, extent=140, style="arc", outline=INK, width=2)
        canvas.create_polygon(x - 42, y + 76, x - 29, y + 3, x + 29, y + 3, x + 42, y + 76,
                              fill=shirt, outline="#645495", width=2)
        canvas.create_text(x, y + 91, text="ลูกค้ารอชานม!", fill=PURPLE,
                           font=("Leelawadee UI", 8, "bold"))

    def build_control_panel(self, parent):
        top, top_inner = self.card(parent, WHITE, 12)
        top.pack(fill="x", pady=(0, 6))
        self.label(top_inner, "ภารกิจของวันนี้", 11, INK, True).pack(anchor="w")
        progress = min(100, round(max(0, self.state["coins"]) * 100 / WIN_COINS))
        self.label(top_inner, f"เงินในร้าน {self.state['coins']} / {WIN_COINS} เหรียญ", 9, PINK_DARK, True).pack(anchor="w", pady=(6, 3))
        ttk.Progressbar(top_inner, style="Game.Horizontal.TProgressbar", maximum=100, value=progress).pack(fill="x")
        self.label(top_inner, "เก็บยอดเงินในร้านให้ถึงเป้าก่อนจบวันที่ 7", 8, MUTED).pack(anchor="w", pady=(4, 0))
        event_card = tk.Frame(top_inner, bg=self.day_event["background"])
        event_card.pack(fill="x", pady=(6, 0))
        tk.Label(event_card, text=f"{self.day_event['icon']}  วันนี้: {self.day_event['name']}",
                 bg=self.day_event["background"], fg=self.day_event["color"],
                 font=("Leelawadee UI", 11, "bold")).pack(anchor="w", padx=9, pady=(4, 1))
        tk.Label(event_card, text=f"{self.day_event['text']}\nค่าเช่าวันนี้ {self.day_event['rent']} เหรียญ",
                 bg=self.day_event["background"], fg=INK, justify="left", wraplength=320,
                 font=("Leelawadee UI", 8, "bold")).pack(anchor="w", padx=9, pady=(0, 4))

        stock, stock_inner = self.card(parent, WHITE, 12)
        stock.pack(fill="x", pady=(0, 6))
        head = tk.Frame(stock_inner, bg=WHITE)
        head.pack(fill="x", pady=(0, 4))
        self.label(head, "ตะกร้าวัตถุดิบ", 11, INK, True).pack(side="left")
        ready_cups = servings_available(self.state["inventory"])
        self.label(head, f"พร้อมทำ {ready_cups} แก้ว", 9, PURPLE, True).pack(side="right")
        self.label(stock_inner, "วัตถุดิบที่เหลือครบ 2 วันจะถูกทิ้งหลังปิดร้าน",
                   8, RED).pack(anchor="w", pady=(0, 3))
        expiring = stock_expiring_after_close(self.state)
        if expiring:
            expiring_text = ", ".join(
                f"{INGREDIENTS[key]['name']} {amount}" for key, amount in expiring.items()
            )
            warning = tk.Frame(stock_inner, bg="#FFF0DF")
            warning.pack(fill="x", pady=(0, 3))
            tk.Label(warning, text=f"⚠ หมดอายุหลังปิดร้านวันนี้: {expiring_text}",
                     bg="#FFF0DF", fg="#B84C2A", justify="left", wraplength=300,
                     font=("Leelawadee UI", 8, "bold")).pack(anchor="w", padx=8, pady=4)
        for key, item in INGREDIENTS.items():
            self.create_ingredient_row(stock_inner, key, item)
        if not self.day_opened:
            self.game_button(
                stock_inner,
                f"ซื้อชุดวัตถุดิบ +1 แก้ว  •  {CUP_BUNDLE_COST} เหรียญ",
                self.buy_one_cup_bundle,
                "mint",
            ).pack(fill="x", pady=(3, 1))
            self.label(stock_inner, "เพิ่มชา นม ไข่มุก และแก้วอย่างละ 1 • หักเงินทันที",
                       8, MUTED).pack(anchor="center", pady=(0, 2))
        basket_cost = sum(INGREDIENTS[key]["cost"] * amount for key, amount in self.basket.items())
        order_line = tk.Frame(stock_inner, bg=YELLOW_PALE)
        order_line.pack(fill="x", pady=(5, 3))
        tk.Label(order_line, text=f"ซื้อวันนี้ {sum(self.basket.values())} ชิ้น", bg=YELLOW_PALE,
                 fg=INK, font=("Leelawadee UI", 9, "bold")).pack(side="left", padx=9, pady=5)
        tk.Label(order_line, text=f"จ่ายแล้ว {basket_cost} เหรียญ", bg=YELLOW_PALE,
                 fg="#A9791E", font=("Leelawadee UI", 9, "bold")).pack(side="right", padx=9)
        tk.Label(stock_inner, text=f"ค่าเช่า {self.day_event['rent']} เหรียญ • หักเมื่อเปิดร้าน",
                 bg=WHITE, fg=RED, font=("Leelawadee UI", 8, "bold")).pack(anchor="w", pady=(0, 1))
        if not self.day_opened:
            controls = tk.Frame(stock_inner, bg=WHITE)
            controls.pack(fill="x", pady=(1, 0))
            tk.Label(controls, text=f"เงินคงเหลือ {self.state['coins']} เหรียญ • หักทันทีเมื่อซื้อ",
                     bg=WHITE, fg=INK, font=("Leelawadee UI", 8, "bold")).pack(anchor="center", pady=(0, 3))
            self.game_button(controls, f"ยืนยันสั่งซื้อ • ซื้อแล้ว {sum(self.basket.values())} ชิ้น",
                             self.checkout_basket, "purple").pack(fill="x", pady=(0, 3))
            self.game_button(controls, "ไม่ซื้อเพิ่มวันนี้", self.skip_buying, "soft").pack(fill="x")
        else:
            self.label(stock_inner, "เตรียมวัตถุดิบแล้ว พร้อมเปิดร้าน!", 8, "#2D8C77", True).pack(anchor="center", pady=(3, 0))

        price, price_inner = self.card(parent, "#FFF8FB", 12)
        price.pack(fill="x", pady=(0, 6))
        self.label(price_inner, "ราคาชานมต่อแก้ว", 10, PINK_DARK, True, bg="#FFF8FB").pack(anchor="w")
        line = tk.Frame(price_inner, bg="#FFF8FB")
        line.pack(fill="x", pady=(4, 0))
        minus = tk.Button(line, text="−", command=lambda: self.change_price(-5), bg=WHITE, fg=PINK_DARK,
                          activebackground=PINK_PALE, relief="flat", bd=0, width=3,
                          font=("Leelawadee UI", 14, "bold"), cursor="hand2")
        minus.pack(side="left")
        tk.Label(line, text=f"{self.state['price']} เหรียญ", bg="#FFF8FB", fg=INK,
                 font=("Leelawadee UI", 16, "bold"), width=11).pack(side="left", expand=True)
        plus = tk.Button(line, text="+", command=lambda: self.change_price(5), bg=WHITE, fg=PINK_DARK,
                         activebackground=PINK_PALE, relief="flat", bd=0, width=3,
                         font=("Leelawadee UI", 14, "bold"), cursor="hand2")
        plus.pack(side="right")
        hint = "ราคาน่ารัก ลูกค้าแวะบ่อย" if self.state["price"] <= 37 else "ราคาสูงขึ้น ลูกค้าอาจลังเล"
        self.label(price_inner, hint, 8, MUTED, bg="#FFF8FB").pack(anchor="w", pady=(2, 0))
        unit_cost = sum(item["cost"] for item in INGREDIENTS.values())
        margin = self.state["price"] - unit_cost
        margin_color = "#2D8C77" if margin >= 0 else RED
        self.label(price_inner, f"ต้นทุน {unit_cost}  •  กำไรขั้นต้น {margin} / แก้ว", 8, margin_color,
                   True, bg="#FFF8FB").pack(anchor="w", pady=(1, 0))

        self.game_button(parent, "เปิดร้านเลย!  ✦", self.open_shop, "pink",
                         state="disabled" if not self.day_opened else "normal").pack(fill="x", ipady=2)
        self.label(parent, "ยืนยันแล้วเลือกเปิดร้านได้เลย • ค่าเช่าหักตามอีเวนต์", 8, MUTED, bg=SKY).pack(pady=(5, 0))

    def create_ingredient_row(self, parent, key, item):
        row = tk.Frame(parent, bg=WHITE)
        row.pack(fill="x", pady=1)
        icon_color = item["color"]
        tk.Label(row, text=item["icon"], bg=WHITE, fg=icon_color, width=3,
                 font=("Segoe UI Emoji", 13, "bold")).pack(side="left")
        self.label(row, item["name"], 9, INK, True).pack(side="left", padx=(2, 0))
        self.label(row, f"ในร้าน {self.state['inventory'][key]}", 8, MUTED).pack(side="left", padx=(7, 0))
        self.label(row, f"{item['cost']} / ชิ้น", 8, PURPLE, True).pack(side="right", padx=(3, 7))
        if not self.day_opened:
            self.small_stepper(row, key)
            tk.Button(row, text="ซื้อ +1", command=lambda ingredient=key: self.quick_buy_ingredient(ingredient),
                      bg=MINT_PALE, fg="#2D8C77", activebackground="#D0F1E7", relief="flat", bd=0,
                      padx=6, pady=4, font=("Leelawadee UI", 8, "bold"), cursor="hand2").pack(side="right", padx=(1, 4))

    def small_stepper(self, row, key):
        stepper = tk.Frame(row, bg=WHITE)
        stepper.pack(side="right")
        for text, delta in (("−", -1), ("+", 1)):
            tk.Button(stepper, text=text, command=lambda k=key, d=delta: self.adjust_basket(k, d),
                      bg=PURPLE_PALE, fg=PURPLE, activebackground="#DED8FF", relief="flat", bd=0,
                      width=2, font=("Leelawadee UI", 9, "bold"), cursor="hand2").pack(side="left", padx=2)
        tk.Label(stepper, text=str(self.basket[key]), bg=WHITE, fg=INK,
                 width=2, font=("Leelawadee UI", 9, "bold")).pack(side="left")

    def adjust_basket(self, key, amount):
        if self.selling_in_progress or self.day_opened:
            return
        if amount > 0:
            success, _cost = purchase_ingredients(self.state, {key: 1})
            if not success:
                messagebox.showinfo("เหรียญไม่พอ", f"มีเงิน {self.state['coins']} เหรียญ แต่ {INGREDIENTS[key]['name']} ราคา {INGREDIENTS[key]['cost']} เหรียญ")
                return
            self.basket[key] += 1
        elif not refund_ingredient(self.state, self.basket, key):
            return
        self.show_game()

    def quick_buy_ingredient(self, key):
        self.adjust_basket(key, 1)

    def buy_one_cup_bundle(self):
        if self.selling_in_progress or self.day_opened:
            return
        success, cost = purchase_one_cup_bundle(self.state)
        if not success:
            messagebox.showinfo(
                "เหรียญไม่พอ",
                f"ชุดวัตถุดิบราคา {cost} เหรียญ แต่มีเงิน {self.state['coins']} เหรียญ",
            )
            return
        for key in INGREDIENTS:
            self.basket[key] += 1
        self.show_game()

    def checkout_basket(self):
        if self.selling_in_progress or self.day_opened:
            return
        # ปุ่มยืนยันปิดขั้นตอนซื้อของ รายการ + และ ซื้อ +1 หักเงินทันทีอยู่แล้ว
        self.day_opened = True
        self.show_game()

    def skip_buying(self):
        if self.selling_in_progress:
            return
        self.day_opened = True
        self.show_game()

    def change_price(self, amount):
        if self.selling_in_progress:
            return
        self.state["price"] = max(20, min(60, self.state["price"] + amount))
        self.show_game()

    def open_shop(self):
        if self.selling_in_progress:
            return
        if not self.day_opened:
            messagebox.showinfo("เตรียมร้านก่อน", "ยืนยันซื้อวัตถุดิบหรือกด “ไม่ซื้อวันนี้” ก่อนเปิดร้านนะ")
            return
        event = self.day_event
        self.selling_in_progress = True
        self.last_result = resolve_day(self.state, event, random.randint(3, 9))
        self.show_event_announcement(event)
        self.schedule(1800, lambda: self.animate_sale_result(event))

    def finish_sale(self):
        self.selling_in_progress = False
        self.day_opened = False
        self.basket = {key: 0 for key in INGREDIENTS}
        if self.state["day"] > DAYS_TO_PLAY:
            self.show_final_result()
        else:
            self.day_event = random.choice(EVENTS)
            self.show_game()

    def animate_sale_result(self, event):
        self.update_hud()
        self.draw_game_scene(event)
        result = self.last_result
        expired_items = [f"{INGREDIENTS[key]['name']} {amount}" for key, amount in result["expired"].items()]
        spoilage = ("ทิ้งของครบอายุ: " + ", ".join(expired_items)
                    if expired_items else "ไม่มีวัตถุดิบครบอายุวันนี้")
        if result["daily_profit"] >= 0:
            outcome = f"กำไรวันนี้ +{result['daily_profit']} เหรียญ"
        elif result["sold"] == 0 and result["stock_before"] == 0:
            outcome = f"ขาดทุน {-result['daily_profit']} เหรียญ — สต็อกหมด แต่ยังมีค่าเช่า"
        elif result["sold"] == 0:
            outcome = f"ขาดทุน {-result['daily_profit']} เหรียญ — ไม่มีคนซื้อ แต่ยังมีค่าเช่า"
        else:
            outcome = f"ขาดทุน {-result['daily_profit']} เหรียญ — รายรับไม่พอค่าวัตถุดิบและค่าเช่า"
        self.message_box.configure(text=(f"ขายได้ {result['sold']} / {result['demand']} แก้ว • ของเหลือทำได้อีก {result['unsold_capacity']} แก้ว\n"
                                         f"รายรับ +{result['income']}  •  ค่าเช่า −{result['rent']}\n{outcome}"),
                                   fg="#2D8C77" if result["daily_profit"] >= 0 else RED)
        if result["expired_total"]:
            expired_text = ", ".join(expired_items)
            spoilage = f"⚠ วัตถุดิบหมดอายุและถูกทิ้ง: {expired_text} ชิ้น"
            self.message_box.configure(bg="#FFF0DF", highlightbackground="#F3A579")
        else:
            spoilage = "วัตถุดิบยังไม่หมดอายุวันนี้"
            self.message_box.configure(bg=WHITE, highlightbackground="#E3DFF3")
        self.message_box.configure(text=self.message_box.cget("text") + f"\n{spoilage}")
        self.animate_served_cups(0, min(result["sold"], 4))
        self.float_coins(0)
        self.schedule(3600, self.finish_sale)

    def show_event_announcement(self, event):
        if not hasattr(self, "canvas") or not self.canvas.winfo_exists():
            return
        canvas = self.canvas
        self.draw_game_scene(event)
        if event["name"] == "ฝนตกปรอย ๆ":
            for offset in range(8):
                x = 40 + offset * 61
                canvas.create_line(x, 92, x - 14, 124, fill="#86A9DD", width=3, tags="weather")
                canvas.create_line(x + 19, 145, x + 5, 177, fill="#86A9DD", width=3, tags="weather")
        elif event["name"] == "วันเงินเดือนออก":
            for offset in range(5):
                x = 115 + offset * 74
                canvas.create_text(x, 120 + (offset % 2) * 24, text="✦", fill=YELLOW,
                                   font=("Leelawadee UI", 22, "bold"), tags="weather")
        title = f"{event['icon']}  วันนี้: {event['name']}"
        if event["name"] == "วันสิ้นเดือน (สิ้นใจ)" and self.state["price"] > 37:
            cue = "ลูกค้ายังมา แต่ราคาสูงทำให้ลังเลและซื้อน้อยลง"
        elif event["name"] == "วันสิ้นเดือน (สิ้นใจ)":
            cue = "คนมาได้ตามปกติ ถ้าตั้งราคาไม่แพงก็มีโอกาสขายได้เรื่อย ๆ"
        elif event["factor"] < 0.9:
            cue = "ลูกค้ามาน้อยกว่าวันปกติ"
        elif event["factor"] >= 1.1:
            cue = "วันนี้มีโอกาสได้ลูกค้าเพิ่ม!"
        else:
            cue = "วันนี้ลูกค้ามาตามปกติ"
        canvas.create_text(canvas.winfo_width() / 2, 34, text=title, fill=event["color"],
                           font=("Leelawadee UI", 19, "bold"), tags="weather")
        canvas.create_text(canvas.winfo_width() / 2, 65, text=event["text"], fill=INK,
                           font=("Leelawadee UI", 12, "bold"), tags="weather")
        self.message_box.configure(text=f"{cue}\nเตรียมดูว่าลูกค้าจะเข้าร้านกี่คนนะ!", fg=event["color"])
        self.animate_customer_wave(0, min(8, self.last_result["demand"]))

    def animate_customer_wave(self, index, total):
        if index >= total or not self.canvas.winfo_exists():
            return
        tag = f"walkin_{index}"
        height = self.canvas.winfo_height()
        y = height * .68 + (index % 3) * 16
        x = -45 - (index // 3) * 24
        shirt = ["#8976D9", "#65BFA7", "#F08FAF", "#E5AA54", "#80A5DA"][index % 5]
        self.canvas.create_oval(x - 14, y - 45, x + 14, y - 17, fill="#FFD6AA", outline="#D9A98B", tags=tag)
        self.canvas.create_arc(x - 16, y - 48, x + 16, y - 20, start=0, extent=180,
                               fill="#5C455F", outline="", tags=tag)
        self.canvas.create_polygon(x - 20, y + 23, x - 13, y - 17, x + 13, y - 17, x + 20, y + 23,
                                   fill=shirt, outline="", tags=tag)
        self.move_customer(tag, 0)
        self.schedule(300, lambda: self.animate_customer_wave(index + 1, total))

    def move_customer(self, tag, step):
        if not self.canvas.winfo_exists():
            return
        if step >= 15:
            return
        self.canvas.move(tag, 28, 0)
        self.schedule(80, lambda: self.move_customer(tag, step + 1))

    def animate_served_cups(self, index, total):
        if index >= total or not self.canvas.winfo_exists():
            return
        tag = f"served_cup_{index}"
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        x, y = width * .49, height * .48 + index * 8
        self.canvas.create_rectangle(x - 10, y - 13, x + 10, y + 12,
                                     fill="#FF9EBE", outline=WHITE, width=2, tags=tag)
        self.canvas.create_line(x, y - 13, x + 4, y - 23, fill=MINT, width=3, tags=tag)
        self.canvas.create_oval(x - 4, y + 4, x + 4, y + 10, fill="#61432E", outline="", tags=tag)
        self.move_cup_to_customer(tag, 0)
        self.schedule(450, lambda: self.animate_served_cups(index + 1, total))

    def move_cup_to_customer(self, tag, step):
        if not self.canvas.winfo_exists():
            return
        if step >= 12:
            self.canvas.delete(tag)
            return
        self.canvas.move(tag, 16, 0)
        self.schedule(75, lambda: self.move_cup_to_customer(tag, step + 1))

    def float_coins(self, step):
        if not hasattr(self, "canvas") or not self.canvas.winfo_exists():
            return
        if step >= 14:
            return
        x = 385 + (step % 3) * 35
        y = 250 - step * 8
        item = self.canvas.create_text(x, y, text="+✦", fill=YELLOW,
                                       font=("Leelawadee UI", 14, "bold"))
        self.schedule(100, lambda: self.canvas.delete(item))
        self.schedule(110, lambda: self.float_coins(step + 1))

    def show_final_result(self):
        self.clear_stage()
        self.update_hud()
        frame, inner = self.card(self.stage, WHITE, 30)
        frame.pack(fill="both", expand=True)
        current_profit = net_profit(self.state)
        won = reached_goal(self.state["coins"])
        color = MINT if won else PINK
        icon = "★" if won else "✦"
        self.label(inner, icon, 34, color, True).pack(pady=(24, 4))
        title = "ร้านของคุณโด่งดังแล้ว!" if won else "ร้านกำลังเติบโตอย่างสวยงาม"
        self.label(inner, title, 24, INK, True).pack()
        subtitle = ("คุณเก็บเงินในร้านถึงเป้าหมายภายใน 7 วัน เยี่ยมมาก!" if won
                    else f"อีก {max(0, WIN_COINS - self.state['coins'])} เหรียญในร้าน ก็ถึงเป้าหมายแล้ว ลองวางแผนใหม่อีกครั้งนะ")
        self.label(inner, subtitle, 10, MUTED, bg=WHITE, wraplength=500, justify="center").pack(pady=(8, 22))
        stats = tk.Frame(inner, bg=WHITE)
        stats.pack()
        for heading, value, tint, tint_text in [
            ("เงินสุดท้าย", f"✦ {self.state['coins']}", YELLOW_PALE, "#A9791E"),
            ("ขายได้", f"{self.state['total_sales']} แก้ว", MINT_PALE, "#2D8C77"),
            ("รายรับรวม", f"{self.state['revenue']} เหรียญ", PURPLE_PALE, PURPLE),
        ]:
            box = tk.Frame(stats, bg=tint)
            box.pack(side="left", padx=5)
            tk.Label(box, text=heading, bg=tint, fg=tint_text, font=("Leelawadee UI", 8, "bold")).pack(padx=19, pady=(13, 1))
            tk.Label(box, text=value, bg=tint, fg=INK, font=("Leelawadee UI", 13, "bold")).pack(padx=19, pady=(1, 13))
        self.label(inner, f"ซื้อของ {self.state['total_expenses']} • ค่าเช่า {self.state['total_rent']} • กำไรสุทธิ {current_profit} เหรียญ",
                   9, INK, True, bg=WHITE).pack(pady=(12, 0))
        self.label(inner, f"วัตถุดิบที่ทิ้งเพราะครบอายุ: {self.state['total_waste']} ชิ้น",
                   9, RED, True, bg=WHITE).pack(pady=(5, 0))
        self.save_record()
        self.label(inner, "บันทึกรายวัน", 11, INK, True).pack(anchor="w", pady=(25, 8))
        history = tk.Frame(inner, bg=WHITE)
        history.pack(fill="x")
        for record in self.state["history"]:
            profit_text = f"กำไร +{record['daily_profit']}" if record["daily_profit"] >= 0 else f"ขาดทุน {record['daily_profit']}"
            waste_text = f"• ทิ้ง {record['expired_total']} ชิ้น" if record["expired_total"] else ""
            text = (f"Day {record['day']}  {record['event_icon']} {record['event']}   •   "
                    f"{record['sold']} แก้ว  •  รายรับ +{record['income']}  •  {profit_text} {waste_text}")
            color = "#2D8C77" if record["daily_profit"] >= 0 else RED
            self.label(history, text, 9, color, bg=WHITE).pack(anchor="w", pady=2)
        actions = tk.Frame(inner, bg=WHITE)
        actions.pack(fill="x", pady=(22, 8))
        self.game_button(actions, "เล่นรอบใหม่  ↻", self.start_new_game, "pink").pack(
            side="left", fill="x", expand=True, padx=(0, 5)
        )
        self.game_button(actions, "กลับหน้าแรก  ⌂", self.go_home, "soft").pack(
            side="left", fill="x", expand=True, padx=(5, 0)
        )
        self.label(inner, f"สถิติสูงสุด: {self.profile['best_coins']} เหรียญ | {self.profile['best_sales']} แก้ว", 8,
                   PURPLE, True, bg=WHITE).pack()

    def save_record(self):
        self.profile["best_coins"] = max(self.profile["best_coins"], self.state["coins"])
        self.profile["best_sales"] = max(self.profile["best_sales"], self.state["total_sales"])
        try:
            save_profile(self.profile)
        except OSError:
            pass


def main():
    root = tk.Tk()
    BubbleBloomGame(root)
    root.mainloop()


if __name__ == "__main__":
    main()
