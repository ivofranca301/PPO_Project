from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

PRIORIDADES = ("ALTA", "MEDIA", "BAIXA")
ESTADOS = ("PENDENTE", "ATRIBUIDA", "CONCLUIDA")
PREFS = ("GOSTA", "NAO_SE_IMPORTA")
DIA_SEMANA = ("SEG", "TER", "QUA", "QUI", "SEX", "SAB", "DOM")


class RegraDominioErro(ValueError):
    ...


def validar_slot(slot: str) -> Tuple[str, str, str]:
    """Valida 'DIA-HH:MM-HH:MM' (ex.: 'SEG-19:00-20:00')."""
    try:
        dia, horas = slot.split("-", 1)
        ini, fim = horas.split("-")
        assert dia in DIA_SEMANA
        for hhmm in (ini, fim):
            hh, mm = hhmm.split(":")
            h, m = int(hh), int(mm)
            assert 0 <= h < 24 and 0 <= m < 60
        return dia, ini, fim
    except Exception as e:
        raise RegraDominioErro("Slot inválido. Usa 'SEG-19:00-20:00'.") from e


@dataclass
class Utilizador:
    nome: str
    ocupado: List[str] = field(default_factory=list)              # slots ocupados
    preferencias: Dict[str, str] = field(default_factory=dict)    # {"cozinhar": "GOSTA"}

    def __post_init__(self):
        if not self.nome.strip():
            raise RegraDominioErro("Nome não pode ser vazio.")

        # normalizar prefs
        self.preferencias = {
            (k or "").strip().lower(): v
            for k, v in (self.preferencias or {}).items()
            if v in PREFS and (k or "").strip()
        }

        for s in list(self.ocupado):
            validar_slot(s)

    def esta_disponivel(self, slot: str) -> bool:
        validar_slot(slot)
        return slot not in self.ocupado

    def ocupar(self, slot: str) -> None:
        if not self.esta_disponivel(slot):
            raise RegraDominioErro(f"{self.nome} indisponível em {slot}.")
        self.ocupado.append(slot)

    def desocupar(self, slot: str) -> None:
        try:
            self.ocupado.remove(slot)
        except ValueError:
            pass  # idempotente

    def prefere(self, atividade: str) -> bool:
        return self.preferencias.get((atividade or "").strip().lower()) == "GOSTA"


@dataclass
class Tarefa:
    descricao: str
    duracao_min: int
    prioridade: str
    estado: str = field(init=False, default="PENDENTE")
    utilizador: Optional[Utilizador] = field(init=False, default=None)
    slot: Optional[str] = field(init=False, default=None)

    def __post_init__(self):
        if not self.descricao.strip():
            raise RegraDominioErro("Descrição obrigatória.")
        if int(self.duracao_min) <= 0:
            raise RegraDominioErro("Duração deve ser positiva.")
        if self.prioridade not in PRIORIDADES:
            raise RegraDominioErro("Prioridade inválida (ALTA/MEDIA/BAIXA).")
        self.descricao = self.descricao.strip().lower()

    # --- AF-like: contrato extensível (não altera estado) ---
    def pode_executar(self, u: Utilizador, slot: Optional[str] = None) -> bool:
        """Contrato: não altera estado; avalia se o utilizador pode executar no slot.
        Mantém a tua lógica: apenas disponibilidade + validação do slot.
        """
        s = slot if slot is not None else self.slot
        if not s:
            return False
        validar_slot(s)
        return u.esta_disponivel(s)

    def estimar_esforco(self) -> int:
        """Default AF-like: duracao * peso(prioridade). Não interfere com a tua app."""
        pesos = {"ALTA": 3, "MEDIA": 2, "BAIXA": 1}
        return int(self.duracao_min) * pesos.get(self.prioridade, 1)

    def atribuir_a(self, u: Utilizador, slot: str) -> None:
        if self.estado != "PENDENTE":
            raise RegraDominioErro("Só atribui se PENDENTE.")
        validar_slot(slot)

        if not self.pode_executar(u, slot):
            raise RegraDominioErro(f"{u.nome} indisponível em {slot}.")

        self.utilizador, self.slot, self.estado = u, slot, "ATRIBUIDA"
        u.ocupar(slot)

    def concluir(self) -> None:
        if self.estado != "ATRIBUIDA":
            raise RegraDominioErro("Só conclui se ATRIBUIDA.")

        self._libertar_slot()  # EfG-Q3b
        self.estado = "CONCLUIDA"

    def _libertar_slot(self) -> None:  # EfG-Q3b
        # Consistência de estado: libertar o slot ao concluir
        if self.utilizador and self.slot:
            self.utilizador.desocupar(self.slot)


# --- Subclasses opcionais (AF4) ---
class TarefaCozinha(Tarefa):
    def pode_executar(self, u: Utilizador, slot: Optional[str] = None) -> bool:
        return super().pode_executar(u, slot) and u.prefere("cozinhar")

    def estimar_esforco(self) -> int:
        return int(round(super().estimar_esforco() * 1.10))


class TarefaLimpeza(Tarefa):
    def pode_executar(self, u: Utilizador, slot: Optional[str] = None) -> bool:
        return super().pode_executar(u, slot) and u.prefere("limpar")

    def estimar_esforco(self) -> int:
        base = super().estimar_esforco()
        return int(round(base * 0.90)) if int(self.duracao_min) >= 60 else base


# --- EfG Q1e: mixin transversal (logging/auditoria) ---
class LogMixin:
    def __init__(self, *a, **kw):
        self._log: List[str] = []
        super().__init__(*a, **kw)

    def log(self, msg: str) -> None:
        self._log.append(msg)


class TarefaComLog(LogMixin, Tarefa):  # EfG-Q1e
    """Tarefa com auditoria (não altera a lógica, só regista eventos)."""
    pass
