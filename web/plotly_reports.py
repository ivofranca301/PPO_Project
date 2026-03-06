from __future__ import annotations

import os
import datetime as dt
from typing import List, Dict
from domain.model import LogMixin
import plotly.express as px

# Import do domínio apenas para ler dados (sem lógica)
from domain.model import Tarefa  # type: ignore


def _safe_filename(s: str) -> str:
    s = "".join(ch for ch in (s or "") if ch.isalnum() or ch in ("-", "_"))
    return s or "report"


def gerar_relatorio_html(tarefas: List[Tarefa], export_dir: str, code: str = "SEM_CODIGO") -> str:
    """Gera 2 gráficos Plotly e exporta para um HTML único.
    NÃO altera o domínio; apenas lê dados das tarefas.
    """
    os.makedirs(export_dir, exist_ok=True)

    # -------- Preparar dados --------
    # Resumo por utilizador
    por_user: Dict[str, int] = {}
    for t in tarefas:
        who = t.utilizador.nome if getattr(t, "utilizador", None) else "— sem atribuição —"
        por_user[who] = por_user.get(who, 0) + 1

    users = list(por_user.keys())
    counts = [por_user[u] for u in users]

    # Resumo por prioridade
    por_pri: Dict[str, int] = {"ALTA": 0, "MEDIA": 0, "BAIXA": 0}
    for t in tarefas:
        p = (getattr(t, "prioridade", "") or "").upper()
        if p in por_pri:
            por_pri[p] += 1
        else:
            por_pri[p] = por_pri.get(p, 0) + 1

    pris = list(por_pri.keys())
    pri_counts = [por_pri[p] for p in pris]

    # -------- Gráficos --------
    fig1 = px.bar(
        x=users,
        y=counts,
        title="Distribuição de tarefas por utilizador",
        labels={"x": "Utilizador", "y": "Nº de tarefas"},
    )

    fig2 = px.pie(
        names=pris,
        values=pri_counts,
        title="Distribuição por prioridade",
    )

    # -------- Export HTML (um único ficheiro) --------
    ts = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    fname = f"{_safe_filename(code)}_plotly_{ts}.html"
    path = os.path.join(export_dir, fname)

    html = f"""<!doctype html>
<html lang="pt">
<head>
  <meta charset="utf-8"/>
  <title>SmartHome Couple Planner — Relatório</title>
</head>
<body style="font-family: Arial, sans-serif; margin: 20px;">
  <h2>SmartHome Couple Planner — Relatório Plotly</h2>
  <p><b>Casal:</b> {code}</p>
  <p><b>Total de tarefas:</b> {len(tarefas)}</p>
  <hr/>
  {fig1.to_html(full_html=False, include_plotlyjs="cdn")}
  <hr/>
  {fig2.to_html(full_html=False, include_plotlyjs=False)}
</body>
</html>
"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)

    return path
from abc import ABC, abstractmethod

class RelatorioBase(ABC):
    @abstractmethod
    def gerar(self, tarefas, export_dir: str, code: str) -> str:
        pass

class RelatorioPlotlyHTML(LogMixin, RelatorioBase):  # EfG-Q1e
    def gerar(self, tarefas, export_dir: str, code: str) -> str:
        self.log(f"gerar_relatorio_plotly({code}, total={len(tarefas)})")
        return gerar_relatorio_html(tarefas, export_dir, code)

