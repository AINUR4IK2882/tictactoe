from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.core.window import Window
from kivy.storage.jsonstore import JsonStore
from kivy.animation import Animation
from kivy.graphics import Color, Line
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
import random, socket, threading, struct, wave, os, math

# ===== ПЕРСОНАЖИ =====
DEFAULT_CHARS = [
    {"name": "Гоку", "emoji": "🔥", "color": [1, 0.4, 0], "line_style": "zigzag"},
    {"name": "Наруто", "emoji": "🍥", "color": [1, 0.6, 0], "line_style": "spiral"},
    {"name": "Пикачу", "emoji": "⚡", "color": [1, 0.9, 0], "line_style": "zigzag"},
    {"name": "Бэтмен", "emoji": "🦇", "color": [0.2, 0.2, 0.2], "line_style": "solid"},
    {"name": "Человек-паук", "emoji": "🕷️", "color": [0.8, 0.1, 0.1], "line_style": "dashed"},
    {"name": "Гэндальф", "emoji": "🧙", "color": [0.6, 0.6, 0.6], "line_style": "solid"},
]
STORE = JsonStore("characters.json")
PORT = 5555

def load_characters():
    return STORE.get("chars")["list"] if STORE.exists("chars") else DEFAULT_CHARS.copy()

def save_characters(chars):
    STORE.put("chars", list=chars)

# ===== ГЕНЕРАЦИЯ ЗВУКОВ =====
def generate_sounds():
    if not os.path.exists("sounds"):
        os.makedirs("sounds")
    # ход — короткий "клик"
    if not os.path.exists("sounds/move.wav"):
        with wave.open("sounds/move.wav", "w") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
            frames = bytearray()
            for i in range(2205):
                val = int(8000 * math.sin(2 * math.pi * 880 * i / 22050) * (1 - i / 2205))
                frames += struct.pack("<h", val)
            w.writeframes(frames)
    # победа — восходящий тон
    if not os.path.exists("sounds/win.wav"):
        with wave.open("sounds/win.wav", "w") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
            frames = bytearray()
            for i in range(11025):
                freq = 440 + 440 * (i / 11025)
                val = int(6000 * math.sin(2 * math.pi * freq * i / 22050) * (1 - i / 11025))
                frames += struct.pack("<h", val)
            w.writeframes(frames)

# ===== СЕТЬ =====
class Network:
    def __init__(self, callback):
        self.sock = None
        self.callback = callback
        self.connected = False
        self.is_host = False

    def host(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("0.0.0.0", PORT))
        self.sock.listen(1)
        self.is_host = True
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        conn, addr = self.sock.accept()
        self.sock = conn
        self.connected = True
        threading.Thread(target=self._listen, daemon=True).start()

    def connect(self, ip):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.connect((ip, PORT))
        self.connected = True
        self.is_host = False
        threading.Thread(target=self._listen, daemon=True).start()

    def _listen(self):
        while self.connected:
            try:
                data = self.sock.recv(4)
                if not data:
                    break
                idx = struct.unpack("i", data)[0]
                Clock.schedule_once(lambda dt, i=idx: self.callback(i))
            except Exception:
                break

    def send(self, idx):
        if self.connected and self.sock:
            try:
                self.sock.sendall(struct.pack("i", idx))
            except Exception:
                pass

    def close(self):
        self.connected = False
        if self.sock:
            try: self.sock.close()
            except: pass

# ===== ЭКРАНЫ =====
class MenuScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        layout = BoxLayout(orientation="vertical", padding=20, spacing=12)
        layout.add_widget(Label(text="Битва Героев", font_size="32sp"))
        self.p1_btn = Button(text="Игрок 1", font_size="18sp",
                             on_press=lambda x: self.go_select(1))
        layout.add_widget(self.p1_btn)
        self.p2_btn = Button(text="Игрок 2", font_size="18sp",
                             on_press=lambda x: self.go_select(2))
        layout.add_widget(self.p2_btn)
        self.mode_btn = Button(text="Режим: 2 игрока", font_size="18sp",
                               on_press=self.toggle_mode)
        layout.add_widget(self.mode_btn)
        layout.add_widget(Button(text="Начать игру", font_size="22sp",
                                 background_color=(0.2,0.7,0.2,1),
                                 on_press=self.start_game))
        layout.add_widget(Button(text="Сетевая игра", font_size="18sp",
                                 background_color=(0.2,0.4,0.8,1),
                                 on_press=lambda x: setattr(self.manager,"current","net")))
        layout.add_widget(Button(text="Добавить персонажа", font_size="16sp",
                                 on_press=self.open_add_popup))
        self.add_widget(layout)
        self.p1 = DEFAULT_CHARS[0]; self.p2 = DEFAULT_CHARS[1]; self.vs_bot = False
        self.update_labels()

    def on_pre_enter(self): self.update_labels()
    def update_labels(self):
        self.p1_btn.text = f"Игрок 1: {self.p1['name']} {self.p1['emoji']}"
        self.p2_btn.text = f"Игрок 2: {self.p2['name']} {self.p2['emoji']}"
    def go_select(self, player):
        self.manager.current = "select"; self.manager.get_screen("select").set_player(player)
    def toggle_mode(self, instance):
        self.vs_bot = not self.vs_bot
        self.mode_btn.text = "Режим: с ботом" if self.vs_bot else "Режим: 2 игрока"
    def start_game(self):
        self.manager.get_screen("game").setup(self.p1, self.p2, self.vs_bot, None)
        self.manager.current = "game"
    def open_add_popup(self):
        pl = BoxLayout(orientation="vertical", padding=10, spacing=10)
        name_input = TextInput(hint_text="Имя", multiline=False)
        emoji_input = TextInput(hint_text="Эмодзи", multiline=False)
        pl.add_widget(name_input); pl.add_widget(emoji_input)
        row = BoxLayout(spacing=10)
        save_btn = Button(text="Сохранить"); cancel_btn = Button(text="Отмена")
        row.add_widget(save_btn); row.add_widget(cancel_btn); pl.add_widget(row)
        popup = Popup(title="Новый персонаж", content=pl, size_hint=(0.9,0.5))
        def save(inst):
            n = name_input.text.strip(); e = emoji_input.text.strip() or "❓"
            if not n: return
            chars = load_characters()
            chars.append({"name":n,"emoji":e,
                          "color":[random.random(),random.random(),random.random()],
                          "line_style":random.choice(["solid","dashed","zigzag","spiral"])})
            save_characters(chars); popup.dismiss()
        save_btn.bind(on_press=save); cancel_btn.bind(on_press=popup.dismiss); popup.open()

class SelectScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.player = 1
        layout = BoxLayout(orientation="vertical", padding=10, spacing=10)
        layout.add_widget(Label(text="Выберите персонажа", font_size="24sp"))
        self.grid = GridLayout(cols=2, spacing=10, size_hint_y=0.85)
        layout.add_widget(self.grid)
        layout.add_widget(Button(text="Назад", size_hint_y=0.1,
                                 on_press=lambda x: setattr(self.manager,"current","menu")))
        self.add_widget(layout)
    def set_player(self, p): self.player = p; self.refresh()
    def refresh(self):
        self.grid.clear_widgets()
        for i, ch in enumerate(load_characters()):
            b = Button(text=f"{ch['name']} {ch['emoji']}", font_size="18sp")
            b.bind(on_press=lambda inst, idx=i: self.choose(idx))
            self.grid.add_widget(b)
    def choose(self, idx):
        ch = load_characters()[idx]
        m = self.manager.get_screen("menu")
        if self.player == 1: m.p1 = ch
        else: m.p2 = ch
        m.update_labels(); self.manager.current = "menu"

class NetScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        layout = BoxLayout(orientation="vertical", padding=20, spacing=12)
        layout.add_widget(Label(text="Сетевая игра", font_size="28sp"))
        self.ip_input = TextInput(hint_text="IP хоста (для клиента)", multiline=False)
        layout.add_widget(self.ip_input)
        layout.add_widget(Button(text="Создать игру (хост)", font_size="18sp",
                                 on_press=self.host_game))
        layout.add_widget(Button(text="Подключиться", font_size="18sp",
                                 on_press=self.join_game))
        self.info = Label(text="", font_size="16sp")
        layout.add_widget(self.info)
        layout.add_widget(Button(text="Назад", on_press=self.back))
        self.add_widget(layout)
        self.network = None

    def host_game(self, instance):
        self.network = Network(self.on_remote_move)
        try:
            self.network.host()
            ip = self.get_ip()
            self.info.text = f"Хост запущен!\nВаш IP: {ip}\nЖдём подключения..."
            # начинаем игру, когда подключится клиент
            threading.Thread(target=self._wait_client, daemon=True).start()
        except Exception as e:
            self.info.text = f"Ошибка: {e}"

    def _wait_client(self):
        while not self.network.connected:
            Clock.sleep(0.1)
        Clock.schedule_once(lambda dt: self._start_net_game(host=True))

    def join_game(self, instance):
        ip = self.ip_input.text.strip()
        if not ip:
            self.info.text = "Введите IP хоста"; return
        self.network = Network(self.on_remote_move)
        try:
            self.network.connect(ip)
            self.info.text = "Подключено!"
            self._start_net_game(host=False)
        except Exception as e:
            self.info.text = f"Ошибка: {e}"

    def _start_net_game(self, host):
        menu = self.manager.get_screen("menu")
        game = self.manager.get_screen("game")
        # хост — X (первый), клиент — O
        game.setup(menu.p1, menu.p2, False, self.network, is_host=host)
        self.manager.current = "game"

    def on_remote_move(self, idx):
        game = self.manager.get_screen("game")
        if self.manager.current == "game":
            game.remote_move(idx)

    def get_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return "не определён"

    def back(self, instance):
        if self.network: self.network.close()
        self.manager.current = "menu"

class GameScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        layout = BoxLayout(orientation="vertical", padding=10, spacing=10)
        self.status = Label(text="", font_size="22sp")
        layout.add_widget(self.status)
        self.grid = GridLayout(cols=3, spacing=5, size_hint_y=0.7)
        self.buttons = []
        for i in range(9):
            b = Button(text="", font_size="40sp", on_press=lambda i=i: self.on_click(i))
            self.buttons.append(b); self.grid.add_widget(b)
        layout.add_widget(self.grid)
        ctrl = BoxLayout(size_hint_y=0.15, spacing=10)
        ctrl.add_widget(Button(text="Заново", on_press=self.reset))
        ctrl.add_widget(Button(text="В меню",
                               on_press=lambda x: setattr(self.manager,"current","menu")))
        layout.add_widget(ctrl)
        self.add_widget(layout)
        self.board = [""] * 9
        self.turn = "X"; self.game_over = False; self.vs_bot = False
        self.p1 = DEFAULT_CHARS[0]; self.p2 = DEFAULT_CHARS[1]
        self.network = None; self.is_host = True; self.my_symbol = "X"
        # звуки
        self.snd_move = SoundLoader.load("sounds/move.wav") if os.path.exists("sounds/move.wav") else None
        self.snd_win = SoundLoader.load("sounds/win.wav") if os.path.exists("sounds/win.wav") else None

    def setup(self, p1, p2, vs_bot, network=None, is_host=True):
        self.p1 = p1; self.p2 = p2; self.vs_bot = vs_bot
        self.network = network
        self.is_host = is_host
        self.my_symbol = "X" if is_host else "O"
        self.reset(None)

    def on_click(self, i):
        if self.board[i] != "" or self.game_over: return
        if self.vs_bot and self.turn == "O": return
        if self.network and self.turn != self.my_symbol: return  # не мой ход
        self.make_move(i, self.turn)
        if self.network and self.turn == self.my_symbol:
            self.network.send(i)

    def remote_move(self, idx):
        if self.board[idx] != "" or self.game_over: return
        self.make_move(idx, self.turn)
        if self.game_over: return
        self.turn = "O" if self.turn == "X" else "X"
        self.update_status()

    def make_move(self, i, symbol):
        self.board[i] = symbol
        ch = self.p1 if symbol == "X" else self.p2
        btn = self.buttons[i]
        btn.text = ch["emoji"]; btn.disabled = True
        # анимация фишки
        btn.opacity = 0; btn.scale = 0.3
        Animation(opacity=1, scale=1, duration=0.25, t="out_back").start(btn)
        # звук хода
        if self.snd_move: self.snd_move.play()
        # проверка победы
        line = self.check_win(symbol)
        if line:
            self.game_over = True
            self.animate_win_line(line, ch)
            if self.snd_win: self.snd_win.play()
            Clock.schedule_once(lambda dt: self.show_popup(
                f"{ch['name']} {ch['emoji']} победил!"), 0.8)
        elif "" not in self.board:
            self.game_over = True
            self.show_popup("Ничья!")
        else:
            self.turn = "O" if symbol == "X" else "X"
            self.update_status()

    # ===== АНИМАЦИЯ ПРОРИСОВКИ ЛИНИИ =====
    def animate_win_line(self, line, ch):
        a, b, c = line
        p1 = self.buttons[a].to_window(self.buttons[a].center_x, self.buttons[a].center_y)
        p2 = self.buttons[c].to_window(self.buttons[c].center_x, self.buttons[c].center_y)
        color = ch.get("color", [0.2, 0.2, 0.2])
        style = ch.get("line_style", "solid")
        # общая длина для анимации
        length = math.hypot(p2[0]-p1[0], p2[1]-p1[1])
        self._win_line = {"p1": p1, "p2": p2, "color": color, "style": style, "len": length}
        self._progress = 0.0
        Clock.schedule_interval(self._line_step, 1/60)

    def _line_step(self, dt):
        d = self._win_line
        self._progress += dt * 2.5  # ~0.4 с на линию
        if self._progress >= 1:
            self._progress = 1
            Clock.unschedule(self._line_step)
        self.grid.canvas.after.clear()
        with self.grid.canvas.after:
            Color(*d["color"], 1)
            self._draw_partial(d["p1"], d["p2"], d["style"], self._progress)

    def _draw_partial(self, p1, p2, style, t):
        dx, dy = p2[0]-p1[0], p2[1]-p1[1]
        L = math.hypot(dx, dy)
        if L == 0: return
        ux, uy = dx/L, dy/L
        nx, ny = -uy, ux
        if style == "dashed":
            pos = 0; step = 18; seg = 10
            while pos < L * t:
                x1 = p1[0] + ux*pos; y1 = p1[1] + uy*pos
                x2 = p1[0] + ux*min(pos+seg, L*t); y2 = p1[1] + uy*min(pos+seg, L*t)
                Line(points=[x1,y1,x2,y2], width=6); pos += step
        elif style == "zigzag":
            amp = 8; steps = int(12 * t)
            pts = []
            for i in range(steps+1):
                tt = i/12
                x = p1[0]+dx*tt; y = p1[1]+dy*tt
                off = amp if i%2==0 else -amp
                pts.extend([x+nx*off, y+ny*off])
            if len(pts) >= 4: Line(points=pts, width=6)
        elif style == "spiral":
            cx, cy = (p1[0]+p2[0])/2, (p1[1]+p2[1])/2
            radius = L/2
            pts = []; n = int(60*t)
            for i in range(n):
                ang = i*0.5; r = radius*i/60
                pts.extend([cx+r*math.cos(ang), cy+r*math.sin(ang)])
            if len(pts) >= 4: Line(points=pts, width=4)
        else:
            x2 = p1[0]+dx*t; y2 = p1[1]+dy*t
            Line(points=[p1[0], p1[1], x2, y2], width=6)

    def check_win(self, symbol):
        wins = [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]
        for line in wins:
            a,b,c = line
            if self.board[a]==self.board[b]==self.board[c]==symbol: return line
        return None

    def bot_move(self):
        if self.game_over: return
        m = self.find_best_move("O") or self.find_best_move("X")
        if m is None:
            m = random.choice([i for i in range(9) if self.board[i]==""])
        self.make_move(m, "O")

    def find_best_move(self, symbol):
        wins = [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]
        for a,b,c in wins:
            line = [self.board[a],self.board[b],self.board[c]]
            if line.count(symbol)==2 and line.count("")==1:
                return [a,b,c][line.index("")]
        return None

    def update_status(self):
        ch = self.p1 if self.turn=="X" else self.p2
        self.status.text = f"Ход: {ch['name']} {ch['emoji']}"

    def show_popup(self, message):
        Popup(title="Результат", content=Label(text=message, font_size="20sp"),
              size_hint=(0.8,0.4)).open()

    def reset(self, instance):
        self.board = [""]*9; self.turn = "X"; self.game_over = False
        self.grid.canvas.after.clear()
        Clock.unschedule(self._line_step)
        for b in self.buttons:
            b.text=""; b.disabled=False; b.opacity=1; b.scale=1
        self.update_status()

class TicTacToeApp(App):
    def build(self):
        generate_sounds()
        Window.size = (400, 700)
        sm = ScreenManager()
        sm.add_widget(MenuScreen(name="menu"))
        sm.add_widget(SelectScreen(name="select"))
        sm.add_widget(NetScreen(name="net"))
        sm.add_widget(GameScreen(name="game"))
        return sm

if __name__ == "__main__":
    TicTacToeApp().run()
