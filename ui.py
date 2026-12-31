"""Shared positions for controller prompts, pointer hit tests and rendering."""
from artwork import WHITE, ICE, BLUE, GOLD, box, dot, glyph, haze, line, text, lit_title
from demo import NAMES
from effects import MODES
from kinetics import smooth
from render import framing

TITLES = tuple(name.upper() for name in NAMES)
VIDEO_TITLES = ('VIBRATION', 'ADAPTIVE TRIGGERS', 'TOUCH PAD', 'MOTION SENSOR', 'MICROPHONE')
ACTIONS = ('Повторить', 'Перезапустить', 'Очистить', 'Выровнять')
HINTS = ('Почувствуй волну в рукоятках',
         'Плавно нажимай L2 и R2',
         'Рисуй одним или двумя пальцами',
         'Наклоняй и поворачивай геймпад')
KEYBOARD = ('Удерживай Q или E для проверки вибрации',
            'Удерживай Q или E для запуска двигателей',
            'Рисуй мышью на сенсорной панели',
            'Перетаскивай модель мышью')
PANEL_Y = 631
STEP = 36


def button_at(d, x, y):
    if d.outro is not None:
        return None
    if 23 < y < 75:
        if abs(x-640) < STEP*2.5:
            return round((x-640)/STEP)+2
        if x > 1174-d.inset:
            return 'quit'
        if x < 198+d.inset:
            return 'help'
    if d.stage == 4 and 531 < y < 599 and abs(x-640) < 232:
        return 'source'
    if abs(y-PANEL_Y) < 29:
        if d.stage == 4 and 412 < x < 569:
            return 'action'
        if d.stage != 4 and x > 1029-d.inset:
            return 'action'
        if x < 251+d.inset:
            return 'audio'
        center = 721 if d.stage == 4 else 640
        if abs(x-center) < (117 if d.cinema and d.stage != 4 else 148):
            return 'next' if x >= center else 'back'
    return None


def keycap(c, x, y, label, opacity, w=35, color=ICE):
    box(c, x-w/2, y-11, w, 22, 6, color, opacity*.62, 1.15)
    text(c, x, y, label, 13.5, color, a=opacity, weight=520)


def progress(c, stage, alpha, hover):
    for i in range(5):
        x = 640+(i-2)*STEP
        if i < 4:
            line(c, (x+11, 49), (x+STEP-11, 49), ICE, 1., .32*alpha)
        if i == stage or hover == i:
            haze(c, x, 49, 26, 23, '5a92ff', .52*alpha)
            dot(c, x, 49, 9.5, WHITE, alpha*.86, 1.35)
        dot(c, x, 49, 3.65 if i == stage else 2.85, WHITE if i <= stage else ICE,
            alpha*(1. if i <= stage else .62))


def mic_info(c, d, alpha):
    mic = d.mic
    col = GOLD if mic.status in ('muted', 'silent', 'error') else BLUE if mic.proc else ICE
    box(c, 410, 539, 460, 51, 26, '080f27', alpha*.86)
    box(c, 410, 539, 460, 51, 26, col, alpha*(.59 if d.hover == 'source' else .23), 1.15)
    if mic.count > 1:
        keycap(c, 447, 565, 'R1', alpha, color=col)
    else:
        dot(c, 447, 565, 4.5, col, alpha)
    name = mic.name if mic.count or mic.source else 'Системный микрофон'
    if not mic.controller and mic.source:
        name = 'ПК · '+name
    text(c, 481, 564, name, 17.5, WHITE, 'left', alpha, limit=243)


def hint(d):
    if d.stage == 4:
        m = d.mic
        if m.message:
            return m.message, GOLD
        if m.proc:
            if m.status == 'starting':
                return 'Подключаю микрофон…', ICE
            if m.controller:
                return 'Подуй в микрофон DualSense', ICE
            return 'Подуй в микрофон компьютера', ICE
        if d.pulls[1] > .1:
            return 'Проверка турбины с помощью R2', ICE
        return 'Включи микрофон и подуй, чтобы раскрутить турбину', ICE
    if d.center_age < 1.27 and d.stage == 3:
        return 'Нейтральное положение задано', BLUE
    if d.offline:
        return KEYBOARD[d.stage], ICE
    return HINTS[d.stage], ICE


def prompt(c, x, label, button, active, opacity, size=17, col=WHITE):
    if active:
        box(c, x-23, PANEL_Y-21, 129, 42, 21, '4275c8', .43*opacity)
    dot(c, x, PANEL_Y, 11., col, .96*opacity, 1.2)
    glyph(c, button, x, PANEL_Y, 6.8, col, 1.6, opacity)
    text(c, x+21, PANEL_Y, label, size, col, 'left', opacity, 440, .24)


def navigation(c, d, alpha):
    if d.cinema and d.stage != 4:
        box(c, 523, PANEL_Y-22, 234, 44, 22, '010318', .83*alpha)
        for i, button in enumerate(('back', 'next')):
            if d.hover == button:
                box(c, 526+114*i, PANEL_Y-19, 111, 38, 19, '335698', alpha*.63)
        prompt(c, 559, 'BACK' if d.stage else 'EXIT', 1, False, alpha, 17., 'b4c6ff')
        prompt(c, 664, 'NEXT', 2, False, alpha, 17., 'b4c6ff')
        return
    if d.stage == 4:
        x = 721
        box(c, 412, PANEL_Y-26, 455, 52, 26, '02061a', .82*alpha)
        prompt(c, 440, 'Выключить' if d.mic.proc else 'Включить', 0,
               d.hover == 'action', alpha)
        line(c, (569, PANEL_Y-10), (569, PANEL_Y+10), ICE, 1., alpha*.27)
    else:
        x = 640
        box(c, x-146, PANEL_Y-26, 292, 52, 26, '02061a', .77*alpha)
    line(c, (x, PANEL_Y-10), (x, PANEL_Y+10), ICE, 1., alpha*.27)
    prompt(c, x-113, 'НАЗАД' if d.stage else 'ВЫЙТИ', 1, d.hover == 'back', alpha)
    prompt(c, x+30, 'ДАЛЕЕ' if d.stage < 4 else 'ГОТОВО', 2, d.hover == 'next', alpha)


def controls(c, d, alpha, aux):
    navigation(c, d, alpha)
    if aux <= 0:
        return
    mode = ('Звук · '+MODES[d.mode]) if d.mode < 2 else MODES[d.mode]
    for side, label, icon, key in ((0, mode, 3, 'audio'),
                                   (1, ACTIONS[d.stage] if d.stage != 4 else '', 0, 'action')):
        if not label:
            continue
        left = 1037-d.inset if side else 43+d.inset
        box(c, left, PANEL_Y-22, 200, 44, 22, '030821', aux*.68)
        if d.hover == key:
            box(c, left, PANEL_Y-22, 200, 44, 22, ICE, aux*.65, 1.1)
        prompt(c, left+26, label, icon, False, aux, size=16)


def hud(overlay, d):
    # Quantize only labels and their fades. 3D motion always follows the device clock.
    alpha = round(smooth((d.t-.06)/.32)*24)/24 if d.outro is None else 0
    ages = (d.info_age, d.action_age) if d.cinema and not d.offline else (d.t, d.info_age, d.action_age)
    info = 1.-smooth((min(ages)-2.4)/.62)
    aux = 1 if d.help or d.hover is not None else round(info*16)/16
    message, color = hint(d)
    if d.stage == 4 or d.center_age < 1.27 or d.offline:
        guide = 1.
    else:
        guide = aux
    overlay.meter_opacity = alpha if d.stage == 4 else 0.
    key = (d.stage, d.hover, d.mode, d.pad_name, d.offline, d.help, d.inset, d.cinema, d.mic.status,
           d.mic.name, d.mic.count, alpha, aux, guide, message)
    if key == overlay.key:
        return
    overlay.key = key
    c = overlay.begin()
    if alpha:
        progress(c, d.stage, alpha, d.hover)
        if d.cinema:
            y = (134 if d.stage == 2 else 108)+(1.-alpha)*7
            lit_title(c, y, VIDEO_TITLES[d.stage], alpha)
        else:
            y = 110+(1.-alpha)*7
            title = TITLES[d.stage]
            haze(c, 640, y, 122+len(title)*10, 52, '323d86', .21*alpha)
            text(c, 640, y+1.6, title, 36., '010624', a=alpha*.94, weight=450, spacing=.7)
            text(c, 640, y, title, 36., WHITE, a=alpha, weight=440, spacing=.7)
        if guide:
            text(c, 640, y+43, message, 17.5, color, a=alpha*guide)
        if d.stage == 4:
            mic_info(c, d, alpha)
        controls(c, d, alpha, aux*alpha)
        if aux or d.offline:
            opacity = alpha*max(.85 if d.offline else 0, aux)
            note = d.offline or d.pad_name
            text(c, 1146-d.inset, 49, note, 16., GOLD if d.offline else ICE,
                 'right', opacity, limit=390-d.inset)
            keycap(c, 1207-d.inset, 49, 'Esc', opacity, 49, WHITE if d.hover == 'quit' else ICE)
            keycap(c, 62+d.inset, 49, 'F1', opacity)
            text(c, 92+d.inset, 49, 'Подсказки', 16., ICE, 'left', opacity)
        if d.help:
            hints = ('Q / E   Рукоятки', 'Q / E   Курки', 'Мышь   Рисовать',
                     'Пробел   Выровнять', 'M   Сменить вход   ·   R2   Проверить турбину')[d.stage]
            box(c, 158, 672, 964, 37, 18, '040a1c', .86*alpha)
            text(c, 640, 690, hints+'   ·   1–5   Этапы   ·   Пробел   Действие   ·   S   Звук   ·   Tab   Стиль   ·   F11   Экран',
                 16., ICE, a=alpha, limit=930)
    overlay.upload()


def draw(scene, target, d):
    _, d.inset = framing(*target.size)
    hud(scene.hud, d)
    scene.draw(target, d)
