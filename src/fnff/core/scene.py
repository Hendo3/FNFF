from __future__ import annotations

import json
import pathlib
from dataclasses import dataclass

from fnff.core.json_fixtures import validate_combatant_store_payload


@dataclass
class Combatant:
    name: str
    ref: int = 0
    # Perícias por categoria (pedido do usuário).
    skill_handguns: int = 0  # Armas Curtas
    skill_rifle: int = 0  # Fuzil/Armas longas
    skill_archery: int = 0  # Arqueirismo
    skill_heavy: int = 0  # Armas Pesadas
    skill_melee: int = 0  # Armas Brancas (facas, machados, etc.)
    skill_fencing: int = 0  # Esgrima (espadas/monolâminas)
    skill_brawling: int = 0  # Briga (sem técnicas)
    martial_arts_style: str | None = None
    martial_arts_skill: int = 0
    weapon_name: str | None = None
    combat_sense: int = 0
    vc_total: int = 0
    tco: int = 5
    tco_bonus: int = 0
    vit: int = 0
    mtc: int = 0
    damage_accumulated: int = 0
    sp_by_location: dict[str, int] | None = None
    stun_immune: bool = False
    poison_immune: bool = False

    def __post_init__(self) -> None:
        # Regras do usuário:
        # - VIT = TCO
        # - MTC deriva de TCO
        try:
            self.tco = int(self.tco)
        except Exception:
            self.tco = 5

        if self.tco < 2:
            self.tco = 2

        try:
            self.tco_bonus = int(self.tco_bonus)
        except Exception:
            self.tco_bonus = 0

        self.stun_immune = bool(self.stun_immune)
        self.poison_immune = bool(self.poison_immune)

        effective_tco = self.effective_tco()
        self.vit = int(effective_tco)
        self.mtc = int(_mtc_from_tco(effective_tco))

    def effective_tco(self) -> int:
        return max(2, int(self.tco) + int(self.tco_bonus))

    def effective_vit(self) -> int:
        return int(self.effective_tco())

    def effective_mtc(self) -> int:
        return int(_mtc_from_tco(self.effective_tco()))

    def normalized_sp(self, *, locations: list[str]) -> dict[str, int]:
        sp: dict[str, int] = {}
        raw = self.sp_by_location or {}
        for loc in locations:
            sp[loc] = int(raw.get(loc, 0))
        return sp

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "ref": int(self.ref),
            "skill_handguns": int(self.skill_handguns),
            "skill_rifle": int(self.skill_rifle),
            "skill_archery": int(self.skill_archery),
            "skill_heavy": int(self.skill_heavy),
            "skill_melee": int(self.skill_melee),
            "skill_fencing": int(self.skill_fencing),
            "skill_brawling": int(self.skill_brawling),
            "martial_arts_style": self.martial_arts_style,
            "martial_arts_skill": int(self.martial_arts_skill),
            "weapon_name": self.weapon_name,
            "combat_sense": int(self.combat_sense),
            "vc_total": int(self.vc_total),
            "tco": int(self.tco),
            "tco_bonus": int(self.tco_bonus),
            "vit": int(self.effective_vit()),
            "mtc": int(self.effective_mtc()),
            "damage_accumulated": int(self.damage_accumulated),
            "sp_by_location": {k: int(v) for k, v in (self.sp_by_location or {}).items()},
            "stun_immune": bool(self.stun_immune),
            "poison_immune": bool(self.poison_immune),
        }

    @staticmethod
    def from_dict(d: dict) -> Combatant:
        legacy_skill = int(d.get("skill", 0))
        tco = int(d.get("tco", 5))
        return Combatant(
            name=str(d.get("name", "Sem nome")),
            ref=int(d.get("ref", 0)),
            skill_handguns=int(d.get("skill_handguns", legacy_skill)),
            skill_rifle=int(d.get("skill_rifle", legacy_skill)),
            skill_archery=int(d.get("skill_archery", legacy_skill)),
            skill_heavy=int(d.get("skill_heavy", legacy_skill)),
            skill_melee=int(d.get("skill_melee", legacy_skill)),
            skill_fencing=int(d.get("skill_fencing", legacy_skill)),
            skill_brawling=int(d.get("skill_brawling", legacy_skill)),
            martial_arts_style=(None if d.get("martial_arts_style") in (None, "") else str(d.get("martial_arts_style"))),
            martial_arts_skill=int(d.get("martial_arts_skill", 0)),
            weapon_name=(None if d.get("weapon_name") in (None, "") else str(d.get("weapon_name"))),
            combat_sense=int(d.get("combat_sense", 0)),
            vc_total=int(d.get("vc_total", 0)),
            tco=tco,
            tco_bonus=int(d.get("tco_bonus", 0)),
            damage_accumulated=int(d.get("damage_accumulated", 0)),
            sp_by_location={str(k): int(v) for k, v in (d.get("sp_by_location") or {}).items()},
            stun_immune=bool(d.get("stun_immune", False)),
            poison_immune=bool(d.get("poison_immune", False)),
        )


def _mtc_from_tco(tco: int) -> int:
    # Tabela fornecida pelo usuário (mesma da engine).
    tco = int(tco)
    if tco <= 2:
        return -2
    if tco <= 4:
        return -1
    if tco <= 7:
        return 0
    if tco <= 9:
        return 1
    if tco == 10:
        return 2
    if tco <= 12:
        return 4
    if tco <= 14:
        return 6
    return 8


def default_store_path() -> pathlib.Path:
    return pathlib.Path.home() / ".local/share/fnff-combat-calc/combatants.json"


def load_combatants(path: pathlib.Path) -> list[Combatant]:
    try:
        if not path.exists():
            return []
        data = json.loads(path.read_text(encoding="utf-8"))
        items = data.get("combatants", []) if isinstance(data, dict) else []
        if validate_combatant_store_payload(data):
            items = data.get("combatants", []) if isinstance(data, dict) else []
        out: list[Combatant] = []
        for item in items:
            if isinstance(item, dict):
                out.append(Combatant.from_dict(item))
        return out
    except Exception:
        return []


def save_combatants(path: pathlib.Path, combatants: list[Combatant]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "combatants": [c.to_dict() for c in combatants],
    }
    errors = validate_combatant_store_payload(payload)
    if errors:
        raise ValueError("; ".join(errors))
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
