from typing import List
from .model import Utilizador, Tarefa, RegraDominioErro, validar_slot


class Organizador:
    """Atribui preferindo quem 'GOSTA'; inclui trocar() e reagendar()."""

    def __init__(self, utilizadores: List[Utilizador]):
        if not utilizadores:
            raise ValueError("Pelo menos um utilizador.")
        self.utilizadores = utilizadores

    def sugerir(self, tarefa: Tarefa) -> Utilizador:
        for u in self.utilizadores:
            if u.prefere(tarefa.descricao):
                return u
        return self.utilizadores[0]

    def atribuir(self, tarefa: Tarefa, slot: str) -> Utilizador:
        u = self.sugerir(tarefa)
        tarefa.atribuir_a(u, slot)
        return u

    def trocar(self, t1: Tarefa, t2: Tarefa) -> None:
        """Troca utilizadores entre duas tarefas ATRIBUIDAS, mantendo slots."""
        if t1.estado != "ATRIBUIDA" or t2.estado != "ATRIBUIDA":
            raise RegraDominioErro("Só é possível trocar tarefas ATRIBUIDAS.")
        if not (t1.utilizador and t2.utilizador and t1.slot and t2.slot):
            raise RegraDominioErro("Tarefas precisam de utilizador e slot.")

        u1, u2 = t1.utilizador, t2.utilizador
        s1, s2 = t1.slot, t2.slot

        def disponivel_exc(u: Utilizador, slot_keep: str, slot_novo: str) -> bool:
            return slot_novo == slot_keep or slot_novo not in u.ocupado

        if not disponivel_exc(u1, s1, s2):
            raise RegraDominioErro(f"{u1.nome} indisponível em {s2}.")
        if not disponivel_exc(u2, s2, s1):
            raise RegraDominioErro(f"{u2.nome} indisponível em {s1}.")

        u1.desocupar(s1)
        u2.desocupar(s2)
        u1.ocupar(s2)
        u2.ocupar(s1)
        t1.utilizador, t2.utilizador = u2, u1  # slots mantêm-se

    def reagendar(self, tarefa: Tarefa, novo_slot: str) -> None:
        validar_slot(novo_slot)

        if tarefa.estado == "PENDENTE":
            tarefa.slot = novo_slot
            return

        if tarefa.estado == "ATRIBUIDA" and tarefa.utilizador and tarefa.slot:
            u = tarefa.utilizador
            antigo = tarefa.slot
            disponivel = (novo_slot == antigo) or (novo_slot not in u.ocupado)
            if not disponivel:
                raise RegraDominioErro(f"{u.nome} indisponível em {novo_slot}.")

            if novo_slot != antigo:
                u.desocupar(antigo)
                u.ocupar(novo_slot)
                tarefa.slot = novo_slot
            return

        raise RegraDominioErro("Só reagenda PENDENTE/ATRIBUIDA com utilizador.")
