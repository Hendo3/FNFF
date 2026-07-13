import unittest

from fnff.core.engine import FNFFEngine


class TestMicrowaveSideEffects(unittest.TestCase):
    def setUp(self):
        self.engine = FNFFEngine()

    def test_effect_1_cyberoptics_off_duration(self):
        res = self.engine.resolve_microwave_side_effect(
            roll_1d6=1,
            duration_roll_1d6=4,
            limb_roll_1d6=1,
            ten_d6_roll_total=10,
        )
        self.assertEqual(res.effect, "Ciberóticos desligados")
        self.assertEqual(res.duration_turns, 4)

    def test_effect_2_ref_penalty_ceil_half(self):
        res = self.engine.resolve_microwave_side_effect(
            roll_1d6=2,
            duration_roll_1d6=5,  # ceil(5/2)=3
            limb_roll_1d6=1,
            ten_d6_roll_total=10,
        )
        self.assertEqual(res.effect, "Pulso neural (penalidade de REF)")
        self.assertEqual(res.ref_penalty, 3)

    def test_effect_4_limb_mapping_and_duration_10d6(self):
        res = self.engine.resolve_microwave_side_effect(
            roll_1d6=4,
            duration_roll_1d6=1,
            limb_roll_1d6=3,
            ten_d6_roll_total=42,
        )
        self.assertEqual(res.effect, "Mau funcionamento de ciber-membro")
        self.assertEqual(res.limb, "Perna Esquerda")
        self.assertEqual(res.duration_turns, 42)

    def test_effect_5_duration_ceil_thirds(self):
        res = self.engine.resolve_microwave_side_effect(
            roll_1d6=5,
            duration_roll_1d6=4,  # ceil(4/3)=2
            limb_roll_1d6=1,
            ten_d6_roll_total=10,
        )
        self.assertEqual(res.effect, "Colapso neural total")
        self.assertEqual(res.duration_turns, 2)

    def test_effect_6_none(self):
        res = self.engine.resolve_microwave_side_effect(
            roll_1d6=6,
            duration_roll_1d6=1,
            limb_roll_1d6=1,
            ten_d6_roll_total=10,
        )
        self.assertEqual(res.effect, "Nenhum efeito")
