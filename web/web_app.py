# web/web_app.py
# -------------------------------------------------------------
# SmartHome Couple Planner (NiceGUI)
# - Login por código+PIN, criação de casal
# - Perfis (Pessoa A/B) por sessão
# - Sidebar fixa + Header
# - Tarefas (criar/atribuir/concluir, filtros/pesquisa, editar/apagar)
# - Configurações de disponibilidade (domingo -> sábado), só do perfil ativo
# - Estatísticas e export JSON/CSV
# -------------------------------------------------------------

from __future__ import annotations

import sys
import os
import secrets
import csv
import json
import datetime as dt
from plotly_reports import gerar_relatorio_html




ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from nicegui import ui, app  # noqa

# tema
ui.colors(primary="#2563EB")
ui.dark_mode().disable()

# domínio e infra
from domain.model import Tarefa, Utilizador, PRIORIDADES  # noqa
from domain.services import Organizador  # noqa
from infra.repo import JsonRepo, CouplesRepo  # noqa


# ------------------------
# Paths / repos
# ------------------------
BASE_DATA = os.path.join(ROOT, "data")
os.makedirs(BASE_DATA, exist_ok=True)

REPO = JsonRepo(BASE_DATA)          # tarefas por casal -> data/<CODIGO>.json
COUPLES = CouplesRepo(BASE_DATA)    # perfis -> data/CASAL-TESTE01.json

EXPORT_DIR = os.path.join(BASE_DATA, "exports")
os.makedirs(EXPORT_DIR, exist_ok=True)


# ------------------------
# Sessão: "quem sou eu"
# ------------------------
def set_me(name: str | None) -> None:
    if name:
        app.storage.user["me"] = name
    else:
        app.storage.user.pop("me", None)


def get_me() -> str | None:
    return app.storage.user.get("me")


# ------------------------
# Sessão: casal
# ------------------------
def get_couple_code() -> str | None:
    return app.storage.user.get("codigo")


def set_couple_code(codigo: str | None) -> None:
    if codigo is None:
        app.storage.user.pop("codigo", None)
    else:
        app.storage.user["codigo"] = codigo


def _clean_name(s: str | None) -> str:
    s = (s or "").strip()
    if len(s) >= 2 and ((s[0] == s[-1] == '"') or (s[0] == s[-1] == "'")):
        s = s[1:-1].strip()
    return s.strip('"').strip("'").strip()


def get_profile() -> dict | None:
    code = get_couple_code()
    return COUPLES.get_profile(code) if code else None


def get_profile_mutable() -> dict:
    """Garante estrutura mínima do perfil e devolve um dicionário mutável."""
    code = get_couple_code()
    prof = COUPLES.get_profile(code) if code else None
    prof = prof or {}
    prof.setdefault("members", [None, None])
    prof.setdefault("work_hours", {})  # {nome: {DIA: [[ini,fim], ...]}}
    if code:
        COUPLES.set_profile(code, prof)
    return prof


def couple_names() -> tuple[str, str]:
    prof = get_profile() or {}
    members = prof.get("members") or []
    n1 = _clean_name(members[0]) if len(members) > 0 else "Pessoa 1"
    n2 = _clean_name(members[1]) if len(members) > 1 else "Pessoa 2"
    return n1 or "Pessoa 1", n2 or "Pessoa 2"


def couple_badge() -> str:
    n1, n2 = couple_names()
    return f"Casal {n1} e {n2}"


# ------------------------
# Users / tarefas
# ------------------------
def get_users() -> list[Utilizador]:
    """Cria os 2 utilizadores a partir do perfil do casal.
    NOTA: Mantive o teu exemplo de ocupado/preferências (podes evoluir depois).
    """
    n1, n2 = couple_names()
    u1 = Utilizador(n1, ocupado=["SEG-09:00-17:00"], preferencias={"cozinhar": "GOSTA"})
    u2 = Utilizador(n2, preferencias={"limpar": "GOSTA"})
    return [u1, u2]


def load_tasks() -> list[Tarefa]:
    code = get_couple_code()
    return REPO.load(code) if code else []


def save_tasks(tarefas: list[Tarefa]) -> None:
    code = get_couple_code()
    if code:
        REPO.save(code, tarefas)


# ------------------------
# Horários (Configurações)
# ------------------------
DAYS = ["DOM", "SEG", "TER", "QUA", "QUI", "SEX", "SAB"]


def get_work_hours() -> dict:
    return get_profile_mutable()["work_hours"]


def set_work_hours(name: str, day: str, blocks: list[list[str]]) -> None:
    """Só permite editar o horário do perfil ATIVO (me)."""
    me = get_me()
    if not me or _clean_name(name) != _clean_name(me):
        raise ValueError("Só podes alterar a tua própria disponibilidade.")

    prof = get_profile_mutable()
    wh = prof["work_hours"]
    wh.setdefault(me, {})
    wh[me][day] = blocks

    code = get_couple_code()
    if code:
        COUPLES.set_profile(code, prof)


def _to_hhmm(total_min: int) -> str:
    h = max(0, min(23, total_min // 60))
    m = max(0, min(59, total_min % 60))
    return f"{h:02d}:{m:02d}"


def _from_hhmm(s: str) -> int:
    h, m = map(int, s.split(":"))
    return h * 60 + m


def todays_unavailability() -> tuple[str, dict]:
    # weekday(): 0=Seg..6=Dom -> converter para índice DOM=0..SAB=6
    idx_py = dt.date.today().weekday()  # 0 seg..6 dom
    idx_dom0 = (idx_py + 1) % 7
    day = DAYS[idx_dom0]
    wh = get_work_hours()

    out = {}
    for u in get_users():
        out[u.nome] = wh.get(u.nome, {}).get(day, [])
    return day, out


# ------------------------
# Export
# ------------------------
def export_json(tarefas: list[Tarefa]) -> str:
    code = get_couple_code() or "SEM_CODIGO"
    path = os.path.join(
        EXPORT_DIR,
        f"{code}_tarefas_{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}.json",
    )
    payload = [
        {
            "descricao": t.descricao,
            "duracao_min": t.duracao_min,
            "prioridade": t.prioridade,
            "estado": t.estado,
            "utilizador": t.utilizador.nome if t.utilizador else None,
            "slot": t.slot,
        }
        for t in tarefas
    ]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path


def export_csv(tarefas: list[Tarefa]) -> str:
    code = get_couple_code() or "SEM_CODIGO"
    path = os.path.join(
        EXPORT_DIR,
        f"{code}_tarefas_{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}.csv",
    )
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["descricao", "duracao_min", "prioridade", "estado", "utilizador", "slot"])
        for t in tarefas:
            w.writerow(
                [
                    t.descricao,
                    t.duracao_min,
                    t.prioridade,
                    t.estado,
                    t.utilizador.nome if t.utilizador else "",
                    t.slot or "",
                ]
            )
    return path


# ------------------------
# Slot Picker (dialog)
# ------------------------
def make_slot_picker(bind_to_input):
    dialog = ui.dialog()
    with dialog, ui.card().classes("w-96"):
        ui.label("Escolher slot").classes("text-lg font-medium mb-2")
        dia = ui.select(DAYS, value="SEG", label="Dia").props("outlined dense")
        start = ui.time(value="19:00").props("outlined format=24h")
        end = ui.time(value="20:00").props("outlined format=24h")
        with ui.row().classes("justify-end w-full mt-3"):
            ui.button("Cancelar", on_click=dialog.close).props("flat")

            def aplicar():
                s = f"{dia.value}-{start.value}-{end.value}"
                bind_to_input.value = s
                ui.notify(f"Slot: {s}", type="positive")
                dialog.close()

            ui.button("Aplicar", on_click=aplicar).props("unelevated color=primary")
    return lambda: dialog.open()


# ------------------------
# UI helpers
# ------------------------
def stat_card(title, value):
    with ui.card().style("min-width: 200px"):
        ui.label(title).classes("text-gray-500")
        ui.label(str(value)).classes("text-3xl font-bold")


def render_stats(box, tarefas: list[Tarefa]):
    total = len(tarefas)
    pend = sum(1 for t in tarefas if t.estado == "PENDENTE")
    atr = sum(1 for t in tarefas if t.estado == "ATRIBUIDA")
    con = sum(1 for t in tarefas if t.estado == "CONCLUIDA")
    box.clear()
    with box:
        with ui.row().classes("gap-4"):
            stat_card("Total", total)
            stat_card("Pendentes", pend)
            stat_card("Atribuídas", atr)
            stat_card("Concluídas", con)


def render_list(box, tarefas: list[Tarefa], estado_filtro: str | None = None, texto: str = "", on_change=None):
    box.clear()
    with box:
        lista = tarefas

        if estado_filtro and estado_filtro != "TODAS":
            lista = [t for t in lista if t.estado == estado_filtro]

        if texto:
            txt = (texto or "").strip().lower()
            lista = [t for t in lista if txt in (t.descricao or "").lower()]

        if not lista:
            ui.label("Sem tarefas").classes("text-gray-500")
            return

        for i, t in enumerate(lista):
            who = t.utilizador.nome if t.utilizador else ""
            sub = " • ".join([v for v in [who, t.slot, f"{t.duracao_min}min", t.prioridade] if v])

            with ui.row().classes("items-center justify-between w-full"):
                ui.label(t.descricao + (f" ({sub})" if sub else ""))

                with ui.row().classes("items-center gap-2"):
                    ui.label(t.estado).classes("text-sm text-gray-500")

                    def make_edit(idx_filtered: int):
                        def _open():
                            obj = lista[idx_filtered]
                            dlg = ui.dialog()
                            with dlg, ui.card().classes("w-[520px]"):
                                ui.label("Editar tarefa").classes("text-lg font-medium")
                                ed_desc = ui.input("Descrição").props("outlined").classes("w-full")
                                ed_desc.value = obj.descricao
                                ed_dur = ui.input("Duração (min)").props("outlined").classes("w-40")
                                ed_dur.value = str(obj.duracao_min)
                                ed_pri = ui.select(PRIORIDADES, value=obj.prioridade, label="Prioridade").props("outlined").classes("w-48")
                                ed_slot = ui.input("Slot").props("outlined").classes("w-full")
                                ed_slot.value = obj.slot or ""
                                ui.button("Escolher slot", on_click=make_slot_picker(ed_slot)).props("outline").classes("mt-2")

                                with ui.row().classes("justify-end w-full mt-3 gap-2"):
                                    ui.button("Cancelar", on_click=dlg.close).props("flat")

                                    def guardar():
                                        try:
                                            org = Organizador(get_users())
                                            desc = (ed_desc.value or "").strip()
                                            if not desc:
                                                raise ValueError("Descrição obrigatória.")
                                            dur = int(ed_dur.value or 0)
                                            if dur <= 0:
                                                raise ValueError("Duração deve ser positiva.")
                                            pri = ed_pri.value
                                            if pri not in PRIORIDADES:
                                                raise ValueError("Prioridade inválida.")

                                            obj.descricao = desc
                                            obj.duracao_min = dur
                                            obj.prioridade = pri

                                            if ed_slot.value:
                                                org.reagendar(obj, ed_slot.value.strip())

                                            save_tasks(tarefas)
                                            if on_change:
                                                on_change()
                                            ui.notify("Alterado.", type="positive")
                                            dlg.close()
                                        except Exception as e:
                                            ui.notify(str(e), type="warning")

                                    ui.button("Guardar", on_click=guardar).props("unelevated color=primary")
                            dlg.open()

                        return _open

                    ui.button(icon="edit", on_click=make_edit(i)).props("flat round dense")

                    def make_delete(idx_filtered: int):
                        def _act():
                            try:
                                obj = lista[idx_filtered]
                                tarefas.remove(obj)
                                save_tasks(tarefas)
                                ui.notify("Removida.", type="positive")
                                if on_change:
                                    on_change()
                            except Exception as e:
                                ui.notify(str(e), type="warning")

                        return _act

                    ui.button(icon="delete", on_click=make_delete(i)).props("flat round dense")


# ------------------------
# Layout comum: Drawer + Header
# ------------------------
def make_drawer():
    with ui.left_drawer(value=True, fixed=True).classes("w-72 bg-gray-50"):
        with ui.row().classes("items-center gap-2 p-4"):
            ui.icon("favorite").classes("text-primary text-2xl")
            ui.label(couple_badge()).classes("text-base font-semibold")

        with ui.column().classes("p-2 gap-1"):
            ui.button("Dashboard", icon="space_dashboard", on_click=lambda: ui.navigate.to("/")).props("flat align=left color=primary")
            ui.button("Tarefas", icon="format_list_bulleted", on_click=lambda: ui.navigate.to("/tasks")).props("flat align=left")
            ui.button("Configurações", icon="settings", on_click=lambda: ui.navigate.to("/settings")).props("flat align=left")
            ui.button("Troca", icon="swap_horiz", on_click=lambda: ui.navigate.to("/swap")).props("flat align=left")
            ui.button("Estatísticas", icon="insights", on_click=lambda: ui.navigate.to("/stats")).props("flat align=left")

            ui.separator()

            ui.button("Mudar utilizador", icon="person", on_click=lambda: ui.navigate.to("/who")).props("flat align=left")
            ui.button(
                "Sair",
                icon="logout",
                on_click=lambda: (set_me(None), set_couple_code(None), ui.navigate.to("/login")),
            ).props("flat align=left color=negative")


def make_header(active_label: str = ""):
    make_drawer()
    with ui.header().classes("items-center justify-between"):
        with ui.row().classes("items-center gap-3"):
            ui.icon("space_dashboard").classes("text-primary text-3xl")
            who = get_me()
            titulo = (active_label or couple_badge()) + (f" — Eu: {who}" if who else " — Eu: —")
            ui.label(titulo).classes("text-xl font-semibold")

        with ui.row():
            ui.button("Tarefas", icon="format_list_bulleted", on_click=lambda: ui.navigate.to("/tasks")).props("flat")
            ui.button("Configurações", icon="settings", on_click=lambda: ui.navigate.to("/settings")).props("flat")
            ui.button("Troca", icon="swap_horiz", on_click=lambda: ui.navigate.to("/swap")).props("flat")
            ui.button("Estatísticas", icon="insights", on_click=lambda: ui.navigate.to("/stats")).props("flat")
            ui.button(
                "Sair",
                icon="logout",
                on_click=lambda: (set_me(None), set_couple_code(None), ui.navigate.to("/login")),
            ).props("flat color=negative")


# ------------------------
# Pages
# ------------------------
@ui.page("/who")
def who_page():
    if not get_couple_code():
        ui.navigate.to("/login")
        return

    ui.page_title("Escolher utilizador")
    make_header("Escolher utilizador")

    n1, n2 = couple_names()

    ui.label("Escolhe com quem estás a usar esta sessão:").classes("mt-4 text-gray-600")
    with ui.row().classes("gap-3 mt-3"):
        ui.button(n1, on_click=lambda: (set_me(n1), ui.navigate.to("/"))).props("unelevated color=primary")
        ui.button(n2, on_click=lambda: (set_me(n2), ui.navigate.to("/"))).props("unelevated color=primary")


@ui.page("/signup")
def signup():
    ui.page_title("Criar casal")
    with ui.card().classes("w-[560px] mt-16"):
        ui.label("Criar casal").classes("text-xl font-semibold")
        nome1 = ui.input("Nome 1").props("outlined").classes("w-full")
        nome2 = ui.input("Nome 2").props("outlined").classes("w-full")
        email = ui.input("Email (opcional)").props("outlined").classes("w-full")
        pin = ui.input("PIN (4-6 dígitos)").props("outlined type=password").classes("w-48")
        result = ui.label().classes("mt-2 text-gray-600")

        def criar():
            try:
                n1 = _clean_name(nome1.value or "")
                n2 = _clean_name(nome2.value or "")
                if not n1 or not n2:
                    raise ValueError("Indica os dois nomes.")
                em = (email.value or "").strip()
                pn = (pin.value or "").strip()
                if len(pn) < 4:
                    raise ValueError("PIN deve ter pelo menos 4 dígitos.")

                code = COUPLES.create_couple(n1, n2, em, pn)
                result.set_text(f"Código do casal: {code}")
                ui.notify("Casal criado com sucesso!", type="positive")
            except Exception as e:
                ui.notify(str(e), type="warning")

        with ui.row().classes("justify-end w-full mt-3 gap-2"):
            ui.button("Voltar ao Login", on_click=lambda: ui.navigate.to("/login")).props("flat")
            ui.button("Criar casal", on_click=criar).props("unelevated color=primary")


@ui.page("/login")
def login():
    ui.page_title("Entrar")

    with ui.card().classes("w-[520px] mt-16"):
        ui.label("Entrar no casal").classes("text-xl font-semibold")
        codigo = ui.input("Código do casal (ex.: CASAL-XXXXXX)").props("outlined").classes("w-full")
        pin = ui.input("PIN").props("outlined type=password").classes("w-48")

        def entrar():
            c = (codigo.value or "").strip().upper()
            p = (pin.value or "").strip()
            if not c or not p:
                ui.notify("Indica código e PIN.", type="warning")
                return
            if not COUPLES.validate_code_pin(c, p):
                ui.notify("Código ou PIN inválidos.", type="warning")
                return
            set_couple_code(c)
            ui.navigate.to("/who")  # obriga a escolher Pessoa A/B

        with ui.row().classes("justify-between w-full mt-3"):
            ui.button("Criar casal", on_click=lambda: ui.navigate.to("/signup")).props("flat")
            ui.button("Entrar", on_click=entrar).props("unelevated color=primary")


@ui.page("/")
def dashboard():
    if not get_couple_code():
        ui.navigate.to("/login")
        return

    ui.page_title("SmartHome Couple Planner")
    make_header("Dashboard")

    ui.label("Bem-vindo!").classes("text-2xl mt-6")
    ui.label("Distribui tarefas com justiça — lógica POO separada da UI.").classes("text-gray-600")
    ui.button("Abrir Tarefas", on_click=lambda: ui.navigate.to("/tasks")).classes("mt-4")
    ui.button("Mudar utilizador", on_click=lambda: ui.navigate.to("/who")).props("outline")

    day, slots = todays_unavailability()
    ui.label(f"Indisponibilidade hoje ({day}):").classes("text-lg mt-8")
    with ui.row().classes("gap-2"):
        for name, blocks in slots.items():
            if not blocks:
                ui.chip(f"{name}: livre").props("color=positive")
            else:
                for (a, b) in blocks:
                    ui.chip(f"{name}: {a}–{b} (trabalho)").props("color=grey-7 text-white")


@ui.page("/settings")
def settings_page():
    if not get_couple_code():
        ui.navigate.to("/login")
        return

    me = get_me()
    if not me:
        ui.navigate.to("/who")
        return

    ui.page_title("Configurações (minhas)")
    make_header("Configurações (minhas)")

    ui.label(f"Disponibilidade de trabalho — {me}").classes("text-lg mt-2 font-medium")
    ui.label("Liga/desliga por dia e escolhe hora de início/fim (passos de 30 min).").classes("text-gray-600")

    time_opts = [f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 30)]

    wh_all = get_work_hours()
    wh_me = wh_all.get(me, {})

    cont = ui.column().classes("mt-4 w-full max-w-3xl")

    def render():
        cont.clear()
        with cont:
            for d in DAYS:
                blocks = wh_me.get(d, [])
                a0, b0 = (blocks[0] if blocks else ["09:00", "17:00"])

                with ui.card().classes("w-full"):
                    with ui.row().classes("items-center justify-between w-full"):
                        ui.label(d).classes("w-16 font-medium")

                        enabled = ui.switch("Trabalho neste dia", value=bool(blocks))
                        start_sel = ui.select(time_opts, value=a0, label="Início").props("outlined dense").classes("w-32")
                        end_sel = ui.select(time_opts, value=b0, label="Fim").props("outlined dense").classes("w-32")

                        def sync_enabled(_=None, s=start_sel, e=end_sel, sw=enabled):
                            if sw.value:
                                s.enable()
                                e.enable()
                            else:
                                s.disable()
                                e.disable()

                        # estado inicial + evento
                        sync_enabled()
                        enabled.on("update:model-value", sync_enabled)

                        def guardar(dia=d, sw=enabled, s=start_sel, e=end_sel):
                            try:
                                if not sw.value:
                                    set_work_hours(me, dia, [])
                                    wh_me[dia] = []
                                    ui.notify(f"{dia}: livre", type="positive")
                                    return

                                a, b = s.value, e.value
                                if _from_hhmm(a) >= _from_hhmm(b):
                                    raise ValueError("Fim deve ser depois do início.")

                                set_work_hours(me, dia, [[a, b]])
                                wh_me[dia] = [[a, b]]
                                ui.notify(f"{dia}: {a}–{b} gravado", type="positive")
                            except Exception as ex:
                                ui.notify(str(ex), type="warning")

                        ui.button("Guardar", on_click=guardar).props("unelevated color=primary")

    render()


@ui.page("/tasks")
def tasks():
    if not get_couple_code():
        ui.navigate.to("/login")
        return

    ui.page_title("Tarefas")
    make_header("Tarefas")

    tarefas = load_tasks()
    org = Organizador(get_users())

    with ui.row().classes("w-full max-w-3xl items-end gap-3").style("margin-top: 12px"):
        filtro_estado = ui.select(["TODAS", "PENDENTE", "ATRIBUIDA", "CONCLUIDA"], value="TODAS", label="Estado").props("outlined dense").classes("w-44")
        pesquisa = ui.input("Pesquisar...").props("outlined dense").classes("w-72")

    with ui.card().classes("w-full max-w-3xl").style("margin-top: 16px"):
        ui.label("Nova tarefa").classes("text-lg font-medium")
        title = ui.input("Atividade (ex.: cozinhar, limpar)").props("outlined").classes("w-full")
        with ui.row().classes("w-full"):
            dur = ui.input("Duração (min)").props("outlined").classes("w-40")
            dur.value = "30"
            pri = ui.input("Prioridade (ALTA/MEDIA/BAIXA)").props("outlined").classes("w-60")
            pri.value = "MEDIA"

        slot = ui.input("Slot (ex.: SEG-19:00-20:00)").props("outlined").classes("w-full")
        ui.button("Escolher slot", on_click=make_slot_picker(slot)).props("outline").classes("mt-2")

        stats_box = ui.column().classes("w-full max-w-3xl mt-6")
        list_box = ui.column().classes("w-full max-w-3xl")

        def refresh_with_filters():
            save_tasks(tarefas)
            render_stats(stats_box, tarefas)
            render_list(list_box, tarefas, estado_filtro=filtro_estado.value, texto=pesquisa.value, on_change=refresh_with_filters)

        def criar():
            try:
                p = (pri.value or "").strip().upper()
                if p not in PRIORIDADES:
                    raise ValueError("Prioridade: ALTA/MEDIA/BAIXA")
                desc = (title.value or "").strip()
                if not desc:
                    raise ValueError("Descrição obrigatória.")
                tarefas.append(Tarefa(desc, int(dur.value or 0), p))
                refresh_with_filters()
                ui.notify("Criada (PENDENTE).", type="positive")
            except Exception as e:
                ui.notify(str(e), type="warning")

        def atribuir():
            try:
                pend = [t for t in tarefas if t.estado == "PENDENTE"]
                if not slot.value:
                    raise ValueError("Indica slot: SEG-19:00-20:00")
                if not pend:
                    raise ValueError("Sem PENDENTES.")
                org.atribuir(pend[-1], slot.value.strip())
                refresh_with_filters()
                ui.notify("Atribuída.", type="positive")
            except Exception as e:
                ui.notify(str(e), type="warning")

        def concluir():
            try:
                atribu = [t for t in tarefas if t.estado == "ATRIBUIDA"]
                if not atribu:
                    raise ValueError("Sem ATRIBUIDAS.")
                atribu[-1].concluir()
                refresh_with_filters()
                ui.notify("Concluída.", type="positive")
            except Exception as e:
                ui.notify(str(e), type="warning")

        with ui.row().classes("gap-2 mt-2"):
            ui.button("Criar (PENDENTE)", on_click=criar)
            ui.button("Atribuir Automático", on_click=atribuir)
            ui.button("Concluir", on_click=concluir)

    ui.label("Lista de tarefas").classes("text-lg mt-6")

    ui.button(
        "Aplicar filtros",
        on_click=lambda: render_list(list_box, tarefas, estado_filtro=filtro_estado.value, texto=pesquisa.value, on_change=refresh_with_filters),
    ).classes("mt-2")

    def refresh_now():
        nonlocal tarefas
        tarefas = load_tasks()
        render_stats(stats_box, tarefas)
        render_list(list_box, tarefas, estado_filtro=filtro_estado.value, texto=pesquisa.value, on_change=refresh_with_filters)
        ui.notify("Atualizado do disco.", type="positive")

    ui.button("Refresh agora", on_click=refresh_now).props("outline").classes("mt-2")

    def poll_disk():
        nonlocal tarefas
        latest = load_tasks()
        if len(latest) != len(tarefas) or any(
            (a.descricao, a.estado, a.slot, a.prioridade, a.duracao_min) != (b.descricao, b.estado, b.slot, b.prioridade, b.duracao_min)
            for a, b in zip(latest, tarefas)
        ):
            tarefas = latest
            render_stats(stats_box, tarefas)
            render_list(list_box, tarefas, estado_filtro=filtro_estado.value, texto=pesquisa.value, on_change=refresh_with_filters)

    ui.timer(2.0, poll_disk)

    render_list(list_box, tarefas, estado_filtro=filtro_estado.value, texto=pesquisa.value, on_change=refresh_with_filters)
    render_stats(stats_box, tarefas)


@ui.page("/swap")
def swap_page():
    if not get_couple_code():
        ui.navigate.to("/login")
        return

    ui.page_title("Troca de tarefas")
    make_header("Troca de tarefas")

    tarefas = load_tasks()
    atribuidas = [t for t in tarefas if t.estado == "ATRIBUIDA"]

    if len(atribuidas) < 2:
        ui.label("Precisas de pelo menos duas tarefas ATRIBUIDAS para trocar.").classes("text-gray-500")
        return

    def label_tarefa(t: Tarefa) -> str:
        who = t.utilizador.nome if t.utilizador else ""
        return f"{t.descricao} — {who} — {t.slot}"

    # ✅ options como dict: {value: label}
    options = {str(i): label_tarefa(t) for i, t in enumerate(atribuidas)}

    keys = list(options.keys())
    sel1 = ui.select(options=options, value=keys[0], label="Tarefa A").props("outlined").classes("w-[520px]")
    sel2 = ui.select(options=options, value=keys[1], label="Tarefa B").props("outlined").classes("w-[520px]")

    def executar_troca():
        try:
            if sel1.value == sel2.value:
                raise ValueError("Escolhe duas tarefas diferentes.")

            i1 = int(sel1.value)
            i2 = int(sel2.value)
            t1 = atribuidas[i1]
            t2 = atribuidas[i2]

            Organizador(get_users()).trocar(t1, t2)
            save_tasks(tarefas)
            ui.notify("Tarefas trocadas.", type="positive")
        except Exception as e:
            ui.notify(str(e), type="warning")

    ui.button("Trocar", on_click=executar_troca).props("unelevated color=primary").classes("mt-4")


@ui.page("/stats")
def stats():
    if not get_couple_code():
        ui.navigate.to("/login")
        return

    ui.page_title("Estatísticas")
    make_header("Estatísticas")

    tarefas = load_tasks()

    with ui.row().classes("gap-2 mt-4"):
        ui.button(
            "Exportar JSON",
            on_click=lambda: (ui.download(export_json(tarefas)), ui.notify("Exportado JSON.", type="positive")),
        )
        ui.button(
            "Exportar CSV",
            on_click=lambda: (ui.download(export_csv(tarefas)), ui.notify("Exportado CSV.", type="positive")),
        )

        def export_plotly():
            try:
                code = get_couple_code() or "SEM_CODIGO"
                path = gerar_relatorio_html(tarefas, EXPORT_DIR, code=code)

                # download do HTML
                ui.download(path)

                ui.notify("Relatório Plotly (HTML) gerado.", type="positive")
            except Exception as e:
                ui.notify(str(e), type="warning")

        ui.button("Relatório Plotly (HTML)", on_click=export_plotly).props("unelevated color=primary")

    resumo = {}
    for t in tarefas:
        key = t.utilizador.nome if t.utilizador else "— sem atribuição —"
        r = resumo.setdefault(key, {"pend": 0, "atr": 0, "con": 0, "min": 0})
        if t.estado == "PENDENTE":
            r["pend"] += 1
        elif t.estado == "ATRIBUIDA":
            r["atr"] += 1
        elif t.estado == "CONCLUIDA":
            r["con"] += 1
        r["min"] += int(t.duracao_min or 0)

    ui.label("Resumo por utilizador").classes("text-lg mt-6")
    ui.table(
        columns=[
            {"name": "u", "label": "Utilizador", "field": "u"},
            {"name": "p", "label": "Pendentes", "field": "p"},
            {"name": "a", "label": "Atribuídas", "field": "a"},
            {"name": "c", "label": "Concluídas", "field": "c"},
            {"name": "m", "label": "Minutos", "field": "m"},
        ],
        rows=[{"u": u, "p": d["pend"], "a": d["atr"], "c": d["con"], "m": d["min"]} for u, d in resumo.items()],
    ).classes("w-full max-w-3xl")

    stats_box = ui.column().classes("mt-6")
    render_stats(stats_box, tarefas)


# ------------------------
# run
# ------------------------
SECRET = os.getenv("SMARTHOME_SECRET") or secrets.token_urlsafe(32)

ui.run(
    reload=True,
    host="0.0.0.0",
    port=8550,
    show=True,
    storage_secret=SECRET,
)
