from __future__ import annotations

import os
import json
import secrets
from typing import Any, Dict, List, Optional


def _atomic_write(path: str, payload: str) -> None:
    """Escrita atómica simples para evitar ficheiros corrompidos."""
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(payload)
    os.replace(tmp, path)


class CouplesRepo:
    """Guarda perfis de casal em data/CASAL-TESTE01.json."""

    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        os.makedirs(self.base_dir, exist_ok=True)
        self.path = os.path.join(self.base_dir, "CASAL-TESTE01.json")
        if not os.path.exists(self.path):
            _atomic_write(self.path, json.dumps({}, ensure_ascii=False, indent=2))

    def _load(self) -> Dict[str, Dict[str, Any]]:
        try:
            if not os.path.exists(self.path):
                _atomic_write(self.path, json.dumps({}, ensure_ascii=False, indent=2))
                return {}
            with open(self.path, "r", encoding="utf-8") as f:
                raw = f.read().strip()
            if not raw:
                _atomic_write(self.path, json.dumps({}, ensure_ascii=False, indent=2))
                return {}
            return json.loads(raw)
        except Exception:
            _atomic_write(self.path, json.dumps({}, ensure_ascii=False, indent=2))
            return {}

    def _save(self, data: Dict[str, Dict[str, Any]]) -> None:
        _atomic_write(self.path, json.dumps(data, ensure_ascii=False, indent=2))

    def create_couple(self, n1: str, n2: str, email: str, pin: str) -> str:
        data = self._load()
        while True:
            code = f"CASAL-{secrets.token_hex(3).upper()}"
            if code not in data:
                break
        data[code] = {
            "members": [n1, n2],
            "email": email,
            "pin": str(pin),
            "work_hours": {},
        }
        self._save(data)
        return code

    def validate_code_pin(self, code: str, pin: str) -> bool:
        data = self._load()
        prof = data.get((code or "").upper())
        return bool(prof and str(prof.get("pin")) == str(pin))

    def get_profile(self, code: Optional[str]):
        if not code:
            return None
        return self._load().get(code)

    def set_profile(self, code: str, profile: Dict[str, Any]) -> None:
        data = self._load()
        data[code] = profile
        self._save(data)


class JsonRepo:
    """Persistência de tarefas por casal em ficheiro JSON."""

    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        os.makedirs(self.base_dir, exist_ok=True)

    def _path(self, code: str) -> str:
        return os.path.join(self.base_dir, f"{code}.json")

    def load(self, code: Optional[str]) -> List[Any]:
        if not code:
            return []
        path = self._path(code)
        if not os.path.exists(path):
            return []

        with open(path, "r", encoding="utf-8") as f:
            raw_text = f.read().strip()
        raw = json.loads(raw_text) if raw_text else []

        from domain.model import Tarefa, Utilizador  # type: ignore

        tarefas = []
        for d in raw:
            try:
                desc = d.get("descricao", "")
                dur = int(d.get("duracao_min", 0))
                pri = d.get("prioridade", "MEDIA")
                estado = d.get("estado", "PENDENTE")
                slot = d.get("slot")
                nome_u = d.get("utilizador")
                u = Utilizador(nome_u) if nome_u else None

                t = Tarefa(desc, dur, pri)
                t.estado = estado
                t.utilizador = u
                t.slot = slot
                tarefas.append(t)
            except Exception:
                continue
        return tarefas

    def save(self, code: str, tarefas: List[Any]) -> None:
        path = self._path(code)
        out = []
        for t in tarefas:
            out.append({
                "descricao": getattr(t, "descricao", ""),
                "duracao_min": int(getattr(t, "duracao_min", 0) or 0),
                "prioridade": getattr(t, "prioridade", "MEDIA"),
                "estado": getattr(t, "estado", "PENDENTE"),
                "utilizador": getattr(getattr(t, "utilizador", None), "nome", None),
                "slot": getattr(t, "slot", None),
            })
        _atomic_write(path, json.dumps(out, ensure_ascii=False, indent=2))
