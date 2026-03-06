from domain.model import Tarefa, Utilizador, RegraDominioErro
from domain.services import Organizador
import pytest


def test_fluxo_basico():
    u = Utilizador("Ivo")
    t = Tarefa("cozinhar", 30, "MEDIA")
    org = Organizador([u])

    org.atribuir(t, "SEG-19:00-20:00")
    assert t.estado == "ATRIBUIDA"

    t.concluir()
    assert t.estado == "CONCLUIDA"


def test_slot_invalido():
    u = Utilizador("Ivo")
    t = Tarefa("limpar", 20, "BAIXA")
    org = Organizador([u])

    with pytest.raises(RegraDominioErro):
        org.atribuir(t, "SEG-19:XX-20:00")
