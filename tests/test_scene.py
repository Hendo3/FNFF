import json
import pathlib
import tempfile
import unittest

from fnff.core.scene import Combatant, load_combatants, save_combatants


class TestSceneCombatants(unittest.TestCase):
    def test_save_and_load_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "combatants.json"
            combatants = [
                Combatant(
                    name="Alice",
                    ref=8,
                    skill_handguns=6,
                    weapon_name="Minami 10",
                    tco=10,
                    damage_accumulated=11,
                    sp_by_location={
                        "Cabeça": 4,
                        "Torso": 12,
                        "Braço Direito": 8,
                        "Braço Esquerdo": 8,
                        "Perna Direita": 10,
                        "Perna Esquerda": 10,
                    },
                ),
                Combatant(name="Bob"),
            ]
            save_combatants(p, combatants)
            loaded = load_combatants(p)
            self.assertEqual([c.to_dict() for c in combatants], [c.to_dict() for c in loaded])

    def test_load_invalid_returns_empty(self):
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "combatants.json"
            p.write_text("not json", encoding="utf-8")
            self.assertEqual(load_combatants(p), [])

    def test_payload_version_exists(self):
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "combatants.json"
            save_combatants(p, [Combatant(name="X")])
            payload = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("version"), 1)

    def test_from_dict_legacy_skill_propagates_to_categories(self):
        # Saves antigos tinham apenas um campo 'skill'.
        legacy = {
            "name": "Teste",
            "ref": 7,
            "skill": 9,
            "weapon_name": "Pistola",
        }
        c = Combatant.from_dict(legacy)
        self.assertEqual(c.skill_handguns, 9)
        self.assertEqual(c.skill_rifle, 9)
        self.assertEqual(c.skill_archery, 9)
        self.assertEqual(c.skill_heavy, 9)
        self.assertEqual(c.skill_melee, 9)
        self.assertEqual(c.skill_fencing, 9)
        self.assertEqual(c.skill_brawling, 9)

    def test_roundtrip_preserves_new_fields(self):
        c = Combatant(
            name="A",
            ref=8,
            skill_handguns=2,
            skill_rifle=3,
            skill_archery=4,
            skill_heavy=5,
            skill_melee=6,
            skill_fencing=7,
            skill_brawling=8,
            martial_arts_style="Karate (2)",
            martial_arts_skill=9,
            weapon_name="B",
            tco=10,
            damage_accumulated=11,
            sp_by_location={"Torso": 10},
        )
        d = c.to_dict()
        c2 = Combatant.from_dict(d)
        self.assertEqual(c2.name, c.name)
        self.assertEqual(c2.ref, c.ref)
        self.assertEqual(c2.weapon_name, c.weapon_name)
        self.assertEqual(c2.skill_handguns, c.skill_handguns)
        self.assertEqual(c2.skill_fencing, c.skill_fencing)
        self.assertEqual(c2.martial_arts_style, c.martial_arts_style)
        self.assertEqual(c2.martial_arts_skill, c.martial_arts_skill)

        # Regras novas: VIT=TCO e MTC derivado de TCO.
        self.assertEqual(c2.tco, c.tco)
        self.assertEqual(c2.vit, c.tco)
        self.assertEqual(c2.mtc, 2)

    def test_from_dict_ignores_legacy_vit_mtc_and_derives_from_tco(self):
        legacy = {
            "name": "Teste",
            "ref": 7,
            "tco": 12,
            "vit": 1,
            "mtc": -999,
        }
        c = Combatant.from_dict(legacy)
        self.assertEqual(c.tco, 12)
        self.assertEqual(c.vit, 12)
        self.assertEqual(c.mtc, 4)
