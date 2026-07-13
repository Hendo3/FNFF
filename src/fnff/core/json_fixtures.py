from __future__ import annotations

import re
import json
import pathlib
from dataclasses import dataclass
from typing import Any

from fnff.core.engine import (
    WeaponProfile,
    normalize_weapon_availability_code,
    normalize_weapon_concealment_code,
    normalize_weapon_type_code,
    normalize_weapon_reliability_code,
    parse_damage_notation,
    weapon_type_code_for_storage,
    weapon_class_from_type_code,
)


_WEAPON_TYPE_CODES = {"P", "SMG", "SG", "FUZ", "ArPes", "ArBra", "ArExo"}
_CONCEALMENT_CODES = {"B", "J", "S", "N"}
_AVAILABILITY_CODES = {"E", "C", "F", "R"}
_RELIABILITY_CODES = {"MC", "C", "PC"}
_DAMAGE_RE = re.compile(r"^\d+D\d+(?:[+-]\d+)?$", re.IGNORECASE)
_PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[3]


def weapons_store_path() -> pathlib.Path:
    return _PROJECT_ROOT / "data" / "weapons.json"


def ensure_weapons_store_file() -> pathlib.Path:
    path = weapons_store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(json.dumps(default_weapons_store_payload(), ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def default_weapons_store_payload() -> dict[str, Any]:
    return {
        "version": 1,
        "weapons": [
            {
                "name": "Minami 10",
                "type_code": "SM",
                "accuracy": 0,
                "concealment": "J",
                "availability": "E",
                "damage": "2D6+3",
                "ammo_type": "10mm",
                "weapon_range_m": 50,
                "magazine_capacity": 40,
                "cadence_full_auto": 20,
                "reliability": "MC",
            }
        ],
    }


@dataclass(frozen=True)
class SceneImportState:
    name: str | None
    combatants: list[Any]
    attacker: Any | None
    victim: Any | None
    weapon: WeaponProfile | None
    weapon_name: str | None
    scene: dict[str, Any]
    attack_modifiers: dict[str, Any]


def weapon_profile_to_dict(weapon: WeaponProfile) -> dict[str, Any]:
    damage = weapon.damage
    modifier = f"+{damage.modifier}" if damage.modifier > 0 else (f"{damage.modifier}" if damage.modifier < 0 else "")
    return {
        "name": weapon.name,
        "type_code": weapon_type_code_for_storage(weapon.type_code),
        "accuracy": int(weapon.accuracy),
        "concealment": normalize_weapon_concealment_code(weapon.concealment),
        "availability": normalize_weapon_availability_code(weapon.availability),
        "damage": f"{damage.dice_qty}D{damage.dice_sides}{modifier}",
        "ammo_type": weapon.ammo_type,
        "weapon_range_m": int(getattr(weapon, "weapon_range_m", 50)),
        "magazine_capacity": int(weapon.magazine_capacity),
        "cadence_full_auto": int(weapon.cadence_full_auto),
        "reliability": normalize_weapon_reliability_code(weapon.reliability),
    }


def weapon_profile_from_dict(payload: dict[str, Any]) -> WeaponProfile:
    damage = parse_damage_notation(str(payload.get("damage", "1D6")))
    type_code = normalize_weapon_type_code(str(payload.get("type_code", "P")))
    return WeaponProfile(
        name=str(payload.get("name", "")),
        type_code=type_code,
        weapon_class=weapon_class_from_type_code(type_code),
        accuracy=int(payload.get("accuracy", 0)),
        concealment=normalize_weapon_concealment_code(str(payload.get("concealment", "J"))),
        availability=normalize_weapon_availability_code(str(payload.get("availability", "C"))),
        damage=damage,
        ammo_type=str(payload.get("ammo_type", "")),
        magazine_capacity=int(payload.get("magazine_capacity", 0)),
        cadence_full_auto=int(payload.get("cadence_full_auto", 0)),
        reliability=normalize_weapon_reliability_code(str(payload.get("reliability", "C"))),
        weapon_range_m=int(payload.get("weapon_range_m", 50)),
    )


def _validate_combatant_payload(payload: Any, *, path: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(payload, dict):
        return [f"{path} deve ser um objeto"]

    name = payload.get("name")
    if not isinstance(name, str) or not name.strip():
        errors.append(f"{path}.name deve ser uma string não vazia")

    for key in ("ref", "combat_sense", "vc_total", "tco", "tco_bonus", "damage_accumulated", "martial_arts_skill"):
        if key in payload and not isinstance(payload.get(key), int):
            errors.append(f"{path}.{key} deve ser inteiro")

    sp_by_location = payload.get("sp_by_location")
    if sp_by_location is not None and not isinstance(sp_by_location, dict):
        errors.append(f"{path}.sp_by_location deve ser um objeto")

    for key in ("stun_immune", "poison_immune"):
        if key in payload and not isinstance(payload.get(key), bool):
            errors.append(f"{path}.{key} deve ser booleano")

    return errors


def validate_weapon_store_payload(payload: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(payload, dict):
        return ["weapon store deve ser um objeto"]

    if payload.get("version") != 1:
        errors.append("version do weapon store deve ser 1")

    weapons = payload.get("weapons")
    if not isinstance(weapons, list):
        errors.append("weapons deve ser uma lista")
        return errors

    for index, item in enumerate(weapons):
        item_path = f"weapons[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{item_path} deve ser um objeto")
            continue

        if not isinstance(item.get("name"), str) or not item["name"].strip():
            errors.append(f"{item_path}.name deve ser uma string não vazia")

        type_code = item.get("type_code")
        try:
            normalized = normalize_weapon_type_code(str(type_code))
            if normalized not in _WEAPON_TYPE_CODES:
                raise ValueError
        except Exception:
            errors.append(f"{item_path}.type_code inválido")

        try:
            if normalize_weapon_concealment_code(str(item.get("concealment", "J"))) not in _CONCEALMENT_CODES:
                raise ValueError
        except Exception:
            errors.append(f"{item_path}.concealment inválido")

        try:
            if normalize_weapon_availability_code(str(item.get("availability", "C"))) not in _AVAILABILITY_CODES:
                raise ValueError
        except Exception:
            errors.append(f"{item_path}.availability inválido")

        try:
            if normalize_weapon_reliability_code(str(item.get("reliability", "C"))) not in _RELIABILITY_CODES:
                raise ValueError
        except Exception:
            errors.append(f"{item_path}.reliability inválido")

        if not isinstance(item.get("accuracy"), int):
            errors.append(f"{item_path}.accuracy deve ser inteiro")

        damage = item.get("damage")
        if not isinstance(damage, str) or not _DAMAGE_RE.match(damage.strip()):
            errors.append(f"{item_path}.damage deve seguir o formato XdY+Z")
        else:
            try:
                parse_damage_notation(damage)
            except Exception:
                errors.append(f"{item_path}.damage não pôde ser interpretado")

        for key in ("ammo_type",):
            if not isinstance(item.get(key), str):
                errors.append(f"{item_path}.{key} deve ser string")

        for key in ("weapon_range_m", "magazine_capacity", "cadence_full_auto"):
            if not isinstance(item.get(key), int):
                errors.append(f"{item_path}.{key} deve ser inteiro")

    return errors


def validate_combatant_store_payload(payload: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(payload, dict):
        return ["combatant store deve ser um objeto"]

    if payload.get("version") != 1:
        errors.append("version do combatant store deve ser 1")

    combatants = payload.get("combatants")
    if not isinstance(combatants, list):
        errors.append("combatants deve ser uma lista")
        return errors

    for index, item in enumerate(combatants):
        errors.extend(_validate_combatant_payload(item, path=f"combatants[{index}]"))

    return errors


def validate_scene_fixture_payload(payload: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(payload, dict):
        return ["scene fixture deve ser um objeto"]

    if payload.get("version") != 1:
        errors.append("version da scene fixture deve ser 1")

    if "name" in payload and not isinstance(payload.get("name"), str):
        errors.append("name da scene fixture deve ser string")

    combatants = payload.get("combatants")
    if combatants is not None:
        if not isinstance(combatants, list):
            errors.append("combatants deve ser uma lista")
        else:
            for index, item in enumerate(combatants):
                errors.extend(_validate_combatant_payload(item, path=f"combatants[{index}]"))

    for role in ("attacker", "victim"):
        if role in payload and payload.get(role) is not None:
            item = payload.get(role)
            if isinstance(item, dict) and "combatant" in item and isinstance(item["combatant"], dict):
                errors.extend(_validate_combatant_payload(item["combatant"], path=f"{role}.combatant"))
            elif isinstance(item, dict) and any(key in item for key in ("name", "ref", "tco", "damage_accumulated")):
                errors.extend(_validate_combatant_payload(item, path=role))
            elif not isinstance(item, (dict, str, int)):
                errors.append(f"{role} deve ser objeto, string, inteiro ou null")

    weapon = payload.get("weapon")
    if weapon is not None and not isinstance(weapon, (dict, str)):
        errors.append("weapon deve ser objeto, string ou null")
    if isinstance(weapon, dict):
        errors.extend(validate_weapon_store_payload({"version": 1, "weapons": [weapon]}))

    scene = payload.get("scene")
    if scene is not None:
        if not isinstance(scene, dict):
            errors.append("scene deve ser um objeto")
        else:
            for key in ("distance_m", "weapon_range_m", "cover_sp", "target_ref", "attacker_ref", "attacker_skill"):
                if key in scene and not isinstance(scene.get(key), (int, float)):
                    errors.append(f"scene.{key} deve ser número")
            for key in ("cover_active", "cover_partial", "called_shot", "snapshot", "ap", "pb"):
                if key in scene and not isinstance(scene.get(key), bool):
                    errors.append(f"scene.{key} deve ser booleano")

    attack_modifiers = payload.get("attack_modifiers")
    if attack_modifiers is not None and not isinstance(attack_modifiers, dict):
        errors.append("attack_modifiers deve ser um objeto")

    return errors


def _resolve_combatant_reference(
    reference: Any,
    *,
    combatants: list[Any],
    combatants_by_name: dict[str, Any],
) -> Any | None:
    if reference is None:
        return None

    if isinstance(reference, dict):
        if "combatant" in reference:
            nested = reference.get("combatant")
            if isinstance(nested, dict):
                from fnff.core.scene import Combatant

                return Combatant.from_dict(nested)
            return _resolve_combatant_reference(nested, combatants=combatants, combatants_by_name=combatants_by_name)

        if any(key in reference for key in ("name", "ref", "tco", "damage_accumulated", "sp_by_location")):
            from fnff.core.scene import Combatant

            return Combatant.from_dict(reference)

    if isinstance(reference, str):
        existing = combatants_by_name.get(reference)
        if existing is not None:
            return existing

        from fnff.core.scene import Combatant

        return Combatant(name=reference)

    if isinstance(reference, int) and 0 <= reference < len(combatants):
        return combatants[reference]

    return None


def parse_scene_fixture_payload(payload: Any) -> SceneImportState:
    errors = validate_scene_fixture_payload(payload)
    if errors:
        raise ValueError("; ".join(errors))

    from fnff.core.scene import Combatant

    combatants: list[Combatant] = []
    raw_combatants = payload.get("combatants", []) if isinstance(payload, dict) else []
    for item in raw_combatants:
        if isinstance(item, dict):
            combatants.append(Combatant.from_dict(item))

    combatants_by_name = {combatant.name: combatant for combatant in combatants if combatant.name}
    attacker = _resolve_combatant_reference(payload.get("attacker"), combatants=combatants, combatants_by_name=combatants_by_name)
    victim = _resolve_combatant_reference(payload.get("victim"), combatants=combatants, combatants_by_name=combatants_by_name)

    weapon: WeaponProfile | None = None
    weapon_name: str | None = None
    raw_weapon = payload.get("weapon")
    if isinstance(raw_weapon, dict):
        weapon = weapon_profile_from_dict(raw_weapon)
        weapon_name = weapon.name
    elif isinstance(raw_weapon, str):
        weapon_name = raw_weapon

    raw_scene = payload.get("scene")
    scene: dict[str, Any] = raw_scene if isinstance(raw_scene, dict) else {}
    raw_attack_modifiers = payload.get("attack_modifiers")
    attack_modifiers: dict[str, Any] = raw_attack_modifiers if isinstance(raw_attack_modifiers, dict) else {}

    name = payload.get("name") if isinstance(payload.get("name"), str) else None
    return SceneImportState(
        name=name,
        combatants=combatants,
        attacker=attacker,
        victim=victim,
        weapon=weapon,
        weapon_name=weapon_name,
        scene={str(key): value for key, value in scene.items()},
        attack_modifiers={str(key): value for key, value in attack_modifiers.items()},
    )