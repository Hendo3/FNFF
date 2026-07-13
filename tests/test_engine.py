import unittest
import pathlib

try:
    src = pathlib.Path(__file__).parent / "../src"
    import sys
    
    sys.path.append(str(src.resolve()))
    from fnff.core.engine import FNFFEngine



except ImportError:
    print("Failed to import FNFFEngine module")

    

class TestFNFFEngine(unittest.TestCase):

    def setUp(self):
        self.engine = FNFFEngine()

    def test_roll(self):
        # Test rolling a single die
        result = self.engine.roll(1, 6)
        self.assertGreaterEqual(result, 1)
        self.assertLessEqual(result, 6)

        # Test rolling multiple dice
        result = self.engine.roll(3, 6)
        self.assertGreaterEqual(result, 3)
        self.assertLessEqual(result, 18)

    def test_get_location(self):
        # Test that the location returned is valid
        location, roll_value = self.engine.get_location()
        self.assertIn(location, self.engine.LOCATIONS.values())
        self.assertGreaterEqual(roll_value, 1)
        self.assertLessEqual(roll_value, 10)

    def test_calculate_stacked_sp(self):
        # Test various combinations of armor layers
        self.assertEqual(self.engine.calculate_stacked_sp([0, 0, 0]), 0)
        self.assertEqual(self.engine.calculate_stacked_sp([5, 5, 5]), 14)
        self.assertEqual(self.engine.calculate_stacked_sp([10, 10, 10]), 19)
        self.assertEqual(self.engine.calculate_stacked_sp([20, 20, 20]), 29)
        self.assertEqual(self.engine.calculate_stacked_sp([30, 30, 30]), 39)
        self.assertEqual(self.engine.calculate_stacked_sp([40, 40, 40]), 49)

    def test_calculate_stun_mortal(self):
        # Agora o engine reporta o status de ferimento (10 níveis, 4 subníveis cada)
        self.assertEqual(self.engine.calculate_stun_mortal(0), "")
        self.assertEqual(self.engine.calculate_stun_mortal(5), "FERIMENTO: Grave 1")
        self.assertEqual(self.engine.calculate_stun_mortal(18), "FERIMENTO: Mortal-1 2")
        self.assertEqual(self.engine.calculate_stun_mortal(40), "FERIMENTO: Mortal-6 4\nMORTE")

    def test_is_attack_locked(self):
        # Trava removida: nunca bloqueia ataque por dano acumulado
        self.assertFalse(self.engine.is_attack_locked(0))
        self.assertFalse(self.engine.is_attack_locked(40))
        self.assertFalse(self.engine.is_attack_locked(41))

    def test_format_wound_level_examples(self):
        self.assertEqual(self.engine.format_wound_level(0), "")
        self.assertEqual(self.engine.format_wound_level(5), "Grave 1")
        self.assertEqual(self.engine.format_wound_level(18), "Mortal-1 2")
        self.assertEqual(self.engine.format_wound_level(40), "Mortal-6 4")
        self.assertEqual(self.engine.format_wound_level(999), "Mortal-6 4")

    def test_calculate_mtc_from_vit_table(self):
        self.assertEqual(self.engine.calculate_mtc_from_vit(1), 0)
        self.assertEqual(self.engine.calculate_mtc_from_vit(2), 0)
        self.assertEqual(self.engine.calculate_mtc_from_vit(3), 1)
        self.assertEqual(self.engine.calculate_mtc_from_vit(4), 1)
        self.assertEqual(self.engine.calculate_mtc_from_vit(5), 2)
        self.assertEqual(self.engine.calculate_mtc_from_vit(7), 2)
        self.assertEqual(self.engine.calculate_mtc_from_vit(8), 3)
        self.assertEqual(self.engine.calculate_mtc_from_vit(9), 3)
        self.assertEqual(self.engine.calculate_mtc_from_vit(10), 4)
        self.assertEqual(self.engine.calculate_mtc_from_vit(11), 5)
        self.assertEqual(self.engine.calculate_mtc_from_vit(99), 5)

    def test_resolve_stun_check(self):
        vit = 5
        self.assertFalse(self.engine.resolve_stun_check(vit, 5))
        self.assertTrue(self.engine.resolve_stun_check(vit, 6))

        # Penalidade por dano e bônus de TCO entram no valor efetivo.
        self.assertTrue(self.engine.resolve_stun_check(5, 5, total_damage=5, tco_bonus=0))
        self.assertFalse(self.engine.resolve_stun_check(5, 5, total_damage=5, tco_bonus=1))
        self.assertFalse(self.engine.resolve_stun_check(5, 10, immune=True))

    def test_damage_penalty_from_total_damage(self):
        self.assertEqual(self.engine.damage_penalty_from_total_damage(0), 0)
        self.assertEqual(self.engine.damage_penalty_from_total_damage(4), 0)
        self.assertEqual(self.engine.damage_penalty_from_total_damage(5), 1)
        self.assertEqual(self.engine.damage_penalty_from_total_damage(12), 2)
        self.assertEqual(self.engine.damage_penalty_from_total_damage(16), 3)
        self.assertEqual(self.engine.damage_penalty_from_total_damage(40), 9)

    def test_resolve_poison_check(self):
        self.assertFalse(self.engine.resolve_poison_check(5, 5))
        self.assertTrue(self.engine.resolve_poison_check(5, 6))
        self.assertFalse(self.engine.resolve_poison_check(5, 10, immune=True))

    def test_resolve_death_check(self):
        # Regra do livro: sucesso se 1d10 < (VIT - Mortal)
        vit = 10
        mortal = 4
        target = self.engine.death_target_number(vit, mortal)
        self.assertEqual(target, 6)
        self.assertEqual(self.engine.resolve_death_check(vit, mortal, 5), "VIVO")
        self.assertEqual(self.engine.resolve_death_check(vit, mortal, 6), "MORTO")
        self.assertEqual(self.engine.resolve_death_check(vit, mortal, 10), "MORTO")
        self.assertEqual(self.engine.death_target_number(5, 0, total_damage=5, tco_bonus=1), 5)
        self.assertEqual(self.engine.resolve_death_check(5, 0, 4, total_damage=5, tco_bonus=1), "VIVO")
        self.assertEqual(self.engine.resolve_death_check(5, 0, 5, total_damage=5, tco_bonus=1), "MORTO")
        self.assertEqual(self.engine.resolve_death_check(5, 0, 10, immune=True), "VIVO")

    def test_combatant_resistance_effect_fields(self):
        from fnff.core.scene import Combatant

        c = Combatant(
            name="Alvo",
            tco=5,
            tco_bonus=1,
            damage_accumulated=5,
            stun_immune=True,
            poison_immune=True,
        )
        self.assertEqual(c.vit, 6)
        self.assertEqual(c.mtc, self.engine.calculate_mtc_from_tco(6))
        payload = c.to_dict()
        self.assertEqual(payload["vit"], 6)
        self.assertEqual(payload["mtc"], self.engine.calculate_mtc_from_tco(6))
        self.assertEqual(payload["tco_bonus"], 1)
        self.assertTrue(payload["stun_immune"])
        self.assertTrue(payload["poison_immune"])

    def test_roll_initiative_basic(self):
        res = self.engine.roll_initiative(ref=8, roll_1d10=7, round_number=1, snapshot=False)
        self.assertEqual(res.total, 15)
        self.assertFalse(res.snapshot_used)
        self.assertEqual(res.attack_modifier, 0)
        self.assertTrue(res.aiming_allowed)

    def test_roll_initiative_combat_sense_bonus(self):
        res = self.engine.roll_initiative(ref=8, combat_sense=4, roll_1d10=7, round_number=1, snapshot=False)
        self.assertEqual(res.total, 19)

    def test_roll_initiative_snapshot_round1(self):
        res = self.engine.roll_initiative(ref=8, roll_1d10=7, round_number=1, snapshot=True)
        self.assertEqual(res.total, 18)
        self.assertTrue(res.snapshot_used)
        self.assertEqual(res.attack_modifier, -3)
        self.assertFalse(res.aiming_allowed)

    def test_roll_initiative_snapshot_round2_ignored(self):
        res = self.engine.roll_initiative(ref=8, roll_1d10=7, round_number=2, snapshot=True)
        self.assertEqual(res.total, 15)
        self.assertFalse(res.snapshot_used)
        self.assertEqual(res.attack_modifier, 0)
        self.assertTrue(res.aiming_allowed)

    def test_order_turns_for_round_sorting_and_tiebreak(self):
        from fnff.core.engine import Combatant

        combatants = [Combatant(key="A", ref=5), Combatant(key="B", ref=3)]
        ordered = self.engine.order_turns_for_round(
            combatants,
            round_number=1,
            forced_rolls_1d10={"A": 1, "B": 10},
        )
        self.assertEqual([c.key for c, _ in ordered], ["B", "A"])

        # Empate no total: desempata por REF (desc)
        combatants = [Combatant(key="A", ref=8), Combatant(key="B", ref=5)]
        ordered = self.engine.order_turns_for_round(
            combatants,
            round_number=1,
            forced_rolls_1d10={"A": 1, "B": 4},  # ambos total 9
        )
        self.assertEqual([c.key for c, _ in ordered], ["A", "B"])

    def test_calculate_ref_current_and_capacity(self):
        self.assertEqual(self.engine.calculate_ref_current(ref_total=8, vc_total=0), 8)
        self.assertEqual(self.engine.calculate_ref_current(ref_total=8, vc_total=2), 6)
        self.assertEqual(self.engine.calculate_ref_current(ref_total=1, vc_total=99), 0)
        self.assertEqual(self.engine.max_carry_capacity(tco=5), 50)

    def test_hold_action_move_after(self):
        order = ["A", "B", "C", "D"]
        new_order = self.engine.hold_action_move_after(order, actor="A", after="C")
        self.assertEqual(new_order, ["B", "C", "A", "D"])

        # Não permite "segurar" para agir antes (after precisa estar depois)
        with self.assertRaises(ValueError):
            self.engine.hold_action_move_after(order, actor="C", after="B")

    def test_aim_stacks_to_3_and_spends_on_ranged_attack(self):
        from fnff.core.engine import CombatantActionState

        st = CombatantActionState(key="A")
        self.engine.begin_turn(st)
        self.engine.action_aim(st)
        self.assertEqual(st.aim_bonus, 1)

        self.engine.begin_turn(st)
        self.engine.action_aim(st)
        self.assertEqual(st.aim_bonus, 2)

        self.engine.begin_turn(st)
        self.engine.action_aim(st)
        self.assertEqual(st.aim_bonus, 3)

        self.engine.begin_turn(st)
        self.engine.action_aim(st)
        self.assertEqual(st.aim_bonus, 3)  # clamp

        self.engine.begin_turn(st)
        res = self.engine.action_attack(st, attack_type="ranged")
        self.assertEqual(res.attack_modifier, 3)
        self.assertEqual(res.aim_spent, 3)
        self.assertEqual(st.aim_bonus, 0)

    def test_aim_does_not_apply_to_melee(self):
        from fnff.core.engine import CombatantActionState

        st = CombatantActionState(key="A", aim_bonus=2)
        self.engine.begin_turn(st)
        res = self.engine.action_attack(st, attack_type="melee")
        self.assertEqual(res.attack_modifier, 0)
        self.assertEqual(res.aim_spent, 0)
        self.assertEqual(st.aim_bonus, 2)  # não gasta

    def test_dodge_melee_only_and_expires_next_turn(self):
        from fnff.core.engine import CombatantActionState

        target = CombatantActionState(key="T")
        self.engine.begin_turn(target)
        self.engine.action_dodge(target)

        self.assertEqual(self.engine.melee_attack_modifier_against(target), -2)

        # expira no início do próximo turno do alvo
        self.engine.begin_turn(target)
        self.assertEqual(self.engine.melee_attack_modifier_against(target), 0)

    def test_reaction_dodge_forfeits_next_action(self):
        from fnff.core.engine import CombatantActionState

        target = CombatantActionState(key="T")
        self.engine.reaction_dodge(target)
        self.assertTrue(target.dodge_active)
        self.assertTrue(target.action_forfeited_next_turn)

        # No próximo turno, não tem ação e o dodge expira
        self.engine.begin_turn(target)
        self.assertFalse(target.dodge_active)
        self.assertFalse(target.action_available)

        # Turno seguinte volta ao normal
        self.engine.begin_turn(target)
        self.assertTrue(target.action_available)

    def test_apply_parry_to_damage_object_hp_absorbs(self):
        res = self.engine.apply_parry_to_damage(
            10,
            parry_object_hp=6,
            parry_object_is_sword=False,
        )
        self.assertEqual(res.remaining_damage_to_target, 4)
        self.assertEqual(res.parry_object_hp_after, 0)
        self.assertTrue(res.parry_object_broken)

    def test_apply_parry_to_damage_sword_break_heavy(self):
        # break_roll=0.05 => quebra
        res = self.engine.apply_parry_to_damage(
            10,
            parry_object_hp=None,
            parry_object_is_sword=True,
            heavy_attack=True,
            break_roll_0_1=0.05,
        )
        self.assertTrue(res.parry_object_broken)
        self.assertEqual(res.remaining_damage_to_target, 0)
        # break_roll=0.50 => não quebra
        res2 = self.engine.apply_parry_to_damage(
            10,
            parry_object_hp=None,
            parry_object_is_sword=True,
            heavy_attack=True,
            break_roll_0_1=0.50,
        )
        self.assertFalse(res2.parry_object_broken)
        self.assertEqual(res2.remaining_damage_to_target, 0)

    def test_parry_grants_plus_one_melee_defense(self):
        from fnff.core.engine import CombatantActionState

        target = CombatantActionState(key="T")
        self.engine.begin_turn(target)
        self.engine.action_parry(target)
        self.assertEqual(self.engine.melee_defense_modifier(target), 1)

        # expira no próximo turno
        self.engine.begin_turn(target)
        self.assertEqual(self.engine.melee_defense_modifier(target), 0)

    def test_extended_action_first_aid_multi_turn(self):
        from fnff.core.engine import CombatantActionState

        st = CombatantActionState(key="A")
        self.engine.begin_turn(st)
        self.engine.start_extended_action(st, kind="first_aid", turns_required=2)
        self.assertIsNotNone(st.extended_action)

        # Próximo turno conclui
        self.engine.begin_turn(st)
        self.engine.continue_extended_action(st)
        self.assertIsNone(st.extended_action)

    def test_range_band_thresholds(self):
        # range 100m: q=25, half=50
        self.assertEqual(self.engine.range_band(distance_m=0, weapon_range_m=100), "point_blank")
        self.assertEqual(self.engine.range_band(distance_m=24.9, weapon_range_m=100), "point_blank")
        self.assertEqual(self.engine.range_band(distance_m=25, weapon_range_m=100), "near")
        self.assertEqual(self.engine.range_band(distance_m=50, weapon_range_m=100), "medium")
        self.assertEqual(self.engine.range_band(distance_m=100, weapon_range_m=100), "long")
        self.assertEqual(self.engine.range_band(distance_m=200, weapon_range_m=100), "extreme")
        self.assertIsNone(self.engine.range_band(distance_m=201, weapon_range_m=100))

    def test_shooting_difficulty_table_examples(self):
        # Pistola: perto(=1/4) 15
        self.assertEqual(
            self.engine.shooting_difficulty(weapon_class="P", distance_m=25, weapon_range_m=100),
            15,
        )
        # SMG/arco: PB (<1/4) 5
        self.assertEqual(
            self.engine.shooting_difficulty(weapon_class="SMG", distance_m=10, weapon_range_m=100),
            5,
        )
        # Escopeta: extremo não permitido
        self.assertIsNone(
            self.engine.shooting_difficulty(weapon_class="SG", distance_m=200, weapon_range_m=100)
        )

    def test_roll_ranged_attack_critical_and_fumble_flags(self):
        crit = self.engine.roll_ranged_attack(ref=8, skill=4, roll_1d10=10, critical_extra_roll_1d10=7)
        self.assertTrue(crit.critical)
        self.assertFalse(crit.fumble)
        self.assertEqual(crit.total, (10 + 8 + 4) + 7)

        fum = self.engine.roll_ranged_attack(ref=8, skill=4, roll_1d10=1)
        self.assertFalse(fum.critical)
        self.assertTrue(fum.fumble)

    def test_no_fumble_when_natural_not_1_even_with_negative_mods(self):
        # Exemplo do usuário: o total pode ficar negativo por modificadores,
        # mas fumble só acontece com 1 natural.
        res = self.engine.resolve_ranged_attack(
            weapon_class="P",
            distance_m=10,
            weapon_range_m=50,
            ref=0,
            skill=5,
            roll_1d10=2,
            flat_modifier=-10,
        )
        self.assertFalse(res.fumble)

    def test_resolve_burst_fire_mod_and_bullets_hit(self):
        # curto/médio: +3 e se acertar 1d3 hits
        res = self.engine.resolve_burst_fire(
            weapon_class="SMG",
            distance_m=10,
            weapon_range_m=100,
            ref=8,
            skill=4,
            roll_1d10=1,  # total base 1+8+4=13; diff PB=5 -> hit
            bullets_hit_roll_1d3=2,
        )
        self.assertTrue(res.hit)
        self.assertEqual(res.bullets_fired, 3)
        self.assertEqual(res.bullets_hit, 2)

        # longo: sem +3
        res2 = self.engine.resolve_burst_fire(
            weapon_class="P",
            distance_m=100,
            weapon_range_m=100,
            ref=8,
            skill=4,
            roll_1d10=8,  # total 20; diff long pistol=25 -> miss
            bullets_hit_roll_1d3=3,
        )
        self.assertFalse(res2.hit)
        self.assertEqual(res2.bullets_hit, 0)

    def test_full_auto_modifier_and_hits_from_margin(self):
        # perto: +1 por 10 tiros. 20 tiros => +2
        res = self.engine.resolve_full_auto(
            weapon_class="SMG",
            distance_m=10,
            weapon_range_m=100,
            ref=8,
            skill=4,
            bullets_fired=20,
            roll_1d10=5,  # total 5+8+4+2=19; diff PB smg=5 => hits=(19-5)+1=15
        )
        self.assertEqual(res.hits, 15)

        # longe: -1 por 10 tiros. 20 tiros => -2
        res2 = self.engine.resolve_full_auto(
            weapon_class="FUZ",
            distance_m=200,
            weapon_range_m=100,
            ref=8,
            skill=4,
            bullets_fired=20,
            roll_1d10=10,
            critical_extra_roll_1d10=1,
        )
        # total = (10+8+4-2)+1 = 21; diff extreme rifle=25 => miss => hits 0
        self.assertEqual(res2.hits, 0)

    def test_suppression_value_and_entry_resolution(self):
        sv = self.engine.suppression_value(bullets_fired=30, zone_width_m=3)
        self.assertEqual(sv, 10)

        # evita
        ok = self.engine.resolve_suppression_entry(
            suppression_value=10,
            ref=8,
            athletics=4,
            roll_1d10=1,  # total 13 >= 10
        )
        self.assertTrue(ok.avoided)
        self.assertEqual(ok.hits_taken, 0)

        # falha -> 1d6 hits
        fail = self.engine.resolve_suppression_entry(
            suppression_value=20,
            ref=1,
            athletics=1,
            roll_1d10=1,  # total 3 < 20
            hits_roll_1d6=6,
        )
        self.assertFalse(fail.avoided)
        self.assertEqual(fail.hits_taken, 6)

    def test_fumble_table_basic_ranges(self):
        from fnff.core.engine import WeaponAttributes

        w = WeaponAttributes(automatic=False, reliability_threshold=10)
        self.assertEqual(self.engine.resolve_fumble(weapon=w, fumble_roll_1d10=1).outcome, "weapon_failure")
        self.assertEqual(self.engine.resolve_fumble(weapon=w, fumble_roll_1d10=4).outcome, "weapon_failure")
        self.assertEqual(self.engine.resolve_fumble(weapon=w, fumble_roll_1d10=5).outcome, "weapon_drop")
        self.assertEqual(self.engine.resolve_fumble(weapon=w, fumble_roll_1d10=9).outcome, "friendly_fire")
        self.assertEqual(self.engine.resolve_fumble(weapon=w, fumble_roll_1d10=10).outcome, "friendly_fire")

    def test_fumble_6_non_automatic_reliability(self):
        from fnff.core.engine import WeaponAttributes

        # Não automática: descarrega direto, sem teste de confiabilidade
        w = WeaponAttributes(automatic=False, reliability_threshold=5)
        res = self.engine.resolve_fumble(weapon=w, fumble_roll_1d10=6, reliability_roll_1d10=10)
        self.assertEqual(res.outcome, "weapon_unloads")
        self.assertIsNone(res.reliability_test_roll_1d10)

    def test_fumble_7_non_automatic_reliability(self):
        from fnff.core.engine import WeaponAttributes

        # Não automática: trava direto, sem teste de confiabilidade
        w = WeaponAttributes(automatic=False, reliability_threshold=3)
        res = self.engine.resolve_fumble(weapon=w, fumble_roll_1d10=7, reliability_roll_1d10=10)
        self.assertEqual(res.outcome, "weapon_jam")
        self.assertIsNone(res.reliability_test_roll_1d10)

    def test_fumble_6_7_automatic_direct_alt_effect(self):
        from fnff.core.engine import WeaponAttributes

        # Automática: primeiro testa confiabilidade; se passar, não há falha.
        w = WeaponAttributes(automatic=True, reliability_threshold=3)

        # Passou na confiabilidade (roll > threshold) => sem mau funcionamento, sem rolar tabela.
        ok = self.engine.resolve_fumble(weapon=w, fumble_roll_1d10=6, reliability_roll_1d10=10)
        self.assertEqual(ok.outcome, "no_malfunction")
        self.assertEqual(ok.reliability_test_roll_1d10, 10)
        self.assertTrue(ok.reliability_success)

        # Falhou (roll <= threshold) => rola tabela normalmente.
        res6 = self.engine.resolve_fumble(weapon=w, fumble_roll_1d10=6, reliability_roll_1d10=3)
        self.assertEqual(res6.outcome, "weapon_unloads")
        self.assertEqual(res6.reliability_test_roll_1d10, 3)
        self.assertFalse(res6.reliability_success)

        res7 = self.engine.resolve_fumble(weapon=w, fumble_roll_1d10=7, reliability_roll_1d10=1)
        self.assertEqual(res7.outcome, "weapon_jam")
        self.assertEqual(res7.reliability_test_roll_1d10, 1)
        self.assertFalse(res7.reliability_success)

    def test_weapon_profile_helpers(self):
        from fnff.core.engine import (
            WeaponProfile,
            WeaponDamage,
            parse_damage_notation,
            normalize_weapon_availability_code,
            normalize_weapon_concealment_code,
            normalize_weapon_reliability_code,
            normalize_weapon_type_code,
            reliability_threshold_from_code,
            weapon_type_code_for_storage,
            weapon_class_from_type_code,
        )

        dmg = parse_damage_notation("2D6+3")
        self.assertEqual(dmg, WeaponDamage(dice_qty=2, dice_sides=6, modifier=3))
        self.assertEqual(reliability_threshold_from_code("MC"), 3)
        self.assertEqual(reliability_threshold_from_code("MB"), 3)
        self.assertEqual(reliability_threshold_from_code("C"), 5)
        self.assertEqual(reliability_threshold_from_code("PC"), 8)
        self.assertEqual(reliability_threshold_from_code("VR"), 3)
        self.assertEqual(reliability_threshold_from_code("ST"), 5)
        self.assertEqual(reliability_threshold_from_code("UR"), 8)
        self.assertEqual(normalize_weapon_type_code("SM"), "SMG")
        self.assertEqual(normalize_weapon_type_code("RIF"), "FUZ")
        self.assertEqual(normalize_weapon_type_code("HVY"), "ArPes")
        self.assertEqual(normalize_weapon_concealment_code("P"), "B")
        self.assertEqual(normalize_weapon_concealment_code("L"), "S")
        self.assertEqual(normalize_weapon_availability_code("EXCELENT"), "E")
        self.assertEqual(normalize_weapon_availability_code("COMMON"), "C")
        self.assertEqual(normalize_weapon_reliability_code("VR"), "MC")
        self.assertEqual(normalize_weapon_reliability_code("UR"), "PC")
        self.assertEqual(weapon_type_code_for_storage("SMG"), "SM")
        self.assertEqual(weapon_type_code_for_storage("SG"), "ESP")
        self.assertEqual(weapon_class_from_type_code("SM"), "SMG")
        self.assertEqual(weapon_class_from_type_code("ARCO"), "ArExo")
        self.assertEqual(weapon_class_from_type_code("ESC"), "SG")

        wp = WeaponProfile(
            name="Minami 10",
            type_code="SMG",
            weapon_class="SMG",
            accuracy=0,
            concealment="J",
            availability="E",
            damage=dmg,
            ammo_type="10mm",
            magazine_capacity=40,
            cadence_full_auto=20,
            reliability="VR",
        )
        attrs = wp.to_weapon_attributes()
        self.assertTrue(attrs.automatic)
        self.assertEqual(attrs.reliability_threshold, 3)

    def test_compute_attack_modifier_dodge_melee_only(self):
        from fnff.core.engine import AttackModifierInputs

        inputs = AttackModifierInputs(target_dodging=True)
        melee = self.engine.compute_attack_modifier(inputs, attack_type="melee")
        self.assertEqual(melee.total, -2)

        ranged = self.engine.compute_attack_modifier(inputs, attack_type="ranged")
        self.assertEqual(ranged.total, 0)

    def test_compute_attack_modifier_target_moving_thresholds(self):
        from fnff.core.engine import AttackModifierInputs

        self.assertEqual(
            self.engine.compute_attack_modifier(
                AttackModifierInputs(target_moving=True, target_ref=11),
                attack_type="ranged",
            ).total,
            -3,
        )
        self.assertEqual(
            self.engine.compute_attack_modifier(
                AttackModifierInputs(target_moving=True, target_ref=13),
                attack_type="ranged",
            ).total,
            -4,
        )
        self.assertEqual(
            self.engine.compute_attack_modifier(
                AttackModifierInputs(target_moving=True, target_ref=15),
                attack_type="ranged",
            ).total,
            -5,
        )

    def test_compute_attack_modifier_telescopic_by_range_band(self):
        from fnff.core.engine import AttackModifierInputs

        inputs = AttackModifierInputs(telescopic_sight=True)
        mid = self.engine.compute_attack_modifier(inputs, attack_type="ranged", range_band="medium")
        self.assertEqual(mid.total, 1)
        ext = self.engine.compute_attack_modifier(inputs, attack_type="ranged", range_band="extreme")
        self.assertEqual(ext.total, 2)
        near = self.engine.compute_attack_modifier(inputs, attack_type="ranged", range_band="near")
        self.assertEqual(near.total, 0)

    def test_compute_attack_modifier_sum_example(self):
        from fnff.core.engine import AttackModifierInputs

        inputs = AttackModifierInputs(
            ambush=True,
            quick_draw=True,
            laser_sight=True,
            target_immobile=True,
        )
        res = self.engine.compute_attack_modifier(
            inputs,
            attack_type="ranged",
            weapon_accuracy=2,
            aim_bonus=3,
            snapshot_attack_modifier=-3,
        )
        #  emboscada +5
        #  sacar rápido -3
        #  laser +1
        #  imóvel +4
        #  precisão +2
        #  mirando +3
        #  snapshot -3
        self.assertEqual(res.total, 9)

    def test_resolve_ranged_attack_with_modifiers_applies_breakdown(self):
        from fnff.core.engine import AttackModifierInputs

        res, breakdown, band = self.engine.resolve_ranged_attack_with_modifiers(
            weapon_class="P",
            distance_m=5,
            weapon_range_m=50,
            ref=8,
            skill=6,
            modifier_inputs=AttackModifierInputs(target_immobile=True),
            weapon_accuracy=2,
            aim_bonus=3,
            snapshot_attack_modifier=-3,
            roll_1d10=2,
        )
        self.assertIsNotNone(band)
        # breakdown = +4 (imóvel) +2 (precisão) +3 (mirando) -3 (snapshot) = +6
        self.assertEqual(breakdown.total, 6)
        # total = 1d10(2) + REF(8) + skill(6) + mod(6) = 22
        self.assertEqual(res.total, 22)

    def test_resolve_burst_fire_with_modifiers_returns_bullets_hit(self):
        from fnff.core.engine import AttackModifierInputs

        res, breakdown, band = self.engine.resolve_burst_fire_with_modifiers(
            weapon_class="SMG",
            distance_m=5,
            weapon_range_m=50,
            ref=10,
            skill=10,
            modifier_inputs=AttackModifierInputs(),
            roll_1d10=10,
            critical_extra_roll_1d10=1,
            bullets_hit_roll_1d3=2,
        )
        self.assertIsNotNone(band)
        self.assertEqual(breakdown.total, 0)
        self.assertTrue(res.hit)
        self.assertEqual(res.bullets_hit, 2)

    def test_fumble_8_self_injury_location(self):
        from fnff.core.engine import WeaponAttributes

        w = WeaponAttributes(automatic=False, reliability_threshold=0)
        res = self.engine.resolve_fumble(weapon=w, fumble_roll_1d10=8, location_roll_1d10=1)
        self.assertEqual(res.outcome, "self_injury")
        self.assertEqual(res.location, "Cabeça")
        self.assertEqual(res.location_roll_1d10, 1)

    def test_melee_opposed_basic_and_dodge_modifier(self):
        from fnff.core.engine import CombatantActionState

        defender = CombatantActionState(key="D")
        self.engine.begin_turn(defender)
        self.engine.action_dodge(defender)

        # Sem dodge: 5+8+6=19 vs 5+8+6=19 => atacante não vence (precisa ser >)
        base = self.engine.resolve_melee_maneuver(
            maneuver="punch",
            attacker_ref=8,
            attacker_skill=6,
            defender_ref=8,
            defender_defensive_skill=6,
            attacker_roll_1d10=5,
            defender_roll_1d10=5,
            damage_roll_1d6=6,
        )
        self.assertFalse(base.hit)

        # Com dodge ativo: atacante toma -2 => ainda pior
        dodged = self.engine.resolve_melee_maneuver(
            maneuver="punch",
            attacker_ref=8,
            attacker_skill=6,
            defender_ref=8,
            defender_defensive_skill=6,
            defender_state=defender,
            attacker_roll_1d10=6,
            defender_roll_1d10=5,
            damage_roll_1d6=6,
        )
        # 6+8+6-2=18 vs 5+8+6=19 => erra
        self.assertFalse(dodged.hit)

    def test_melee_punch_damage_meat_is_half_round_up(self):
        res = self.engine.resolve_melee_maneuver(
            maneuver="punch",
            attacker_ref=8,
            attacker_skill=8,
            defender_ref=1,
            defender_defensive_skill=1,
            attacker_roll_1d10=10,
            defender_roll_1d10=1,
            attacker_limb="meat",
            damage_roll_1d6=5,
        )
        self.assertTrue(res.hit)
        self.assertEqual(res.damage, 3)  # ceil(5/2)

    def test_melee_grapple_and_throw_requires_grapple(self):
        # Grapple estabelece estado
        g = self.engine.resolve_melee_maneuver(
            maneuver="grapple",
            attacker_ref=8,
            attacker_skill=8,
            defender_ref=1,
            defender_defensive_skill=1,
            attacker_roll_1d10=10,
            defender_roll_1d10=1,
        )
        self.assertTrue(g.hit)
        self.assertTrue(g.grapple_established)

        # Throw sem grapple => erro
        with self.assertRaises(ValueError):
            self.engine.resolve_melee_maneuver(
                maneuver="throw",
                attacker_ref=8,
                attacker_skill=8,
                defender_ref=1,
                defender_defensive_skill=1,
                attacker_roll_1d10=10,
                defender_roll_1d10=1,
                damage_roll_1d6=6,
            )

        # Throw com grapple => derruba e stun -2
        t = self.engine.resolve_melee_maneuver(
            maneuver="throw",
            attacker_ref=8,
            attacker_skill=8,
            defender_ref=1,
            defender_defensive_skill=1,
            attacker_roll_1d10=10,
            defender_roll_1d10=1,
            damage_roll_1d6=6,
            grappled=True,
        )
        self.assertTrue(t.hit)
        self.assertEqual(t.damage, 6)
        self.assertTrue(t.target_prone)
        self.assertEqual(t.stun_check_modifier, -2)

    def test_melee_damage_applies_mtc_from_attacker_tco(self):
        # Dano base: soco (carne) com 1d6=5 => ceil(5/2)=3
        # TCO=10 => MTC=+2, então dano final esperado = 5
        res = self.engine.resolve_melee_maneuver(
            maneuver="punch",
            attacker_ref=8,
            attacker_skill=8,
            defender_ref=1,
            defender_defensive_skill=1,
            attacker_roll_1d10=10,
            defender_roll_1d10=1,
            attacker_limb="meat",
            damage_roll_1d6=5,
            attacker_tco=10,
        )
        self.assertTrue(res.hit)
        self.assertEqual(res.damage, 5)
        self.assertEqual(res.damage_info.attacker_mtc, 2)

        # TCO=2 => MTC=-2, mas dano nunca pode ser < 1
        res2 = self.engine.resolve_melee_maneuver(
            maneuver="punch",
            attacker_ref=8,
            attacker_skill=8,
            defender_ref=1,
            defender_defensive_skill=1,
            attacker_roll_1d10=10,
            defender_roll_1d10=1,
            attacker_limb="meat",
            damage_roll_1d6=6,
            attacker_tco=2,
        )
        self.assertTrue(res2.hit)
        self.assertEqual(res2.damage, 1)
        self.assertEqual(res2.damage_info.attacker_mtc, -2)

    def test_melee_cyberweapon_damage_and_flags(self):
        # Garras = 3D6, AP vs SP apenas
        res = self.engine.resolve_melee_maneuver(
            maneuver="punch",
            attacker_ref=8,
            attacker_skill=8,
            defender_ref=1,
            defender_defensive_skill=1,
            attacker_roll_1d10=10,
            defender_roll_1d10=1,
            attacker_limb="meat",
            damage_roll_1d6=1,
            cyberweapon_name="Garras",
            cyberweapon_rolls=[1, 2, 3],
        )
        self.assertTrue(res.hit)
        self.assertEqual(res.damage, 6)
        self.assertEqual(res.damage_info.cyberweapon, "Garras")
        self.assertTrue(res.damage_info.ap_vs_sp_only)
        self.assertFalse(res.damage_info.ignore_armor)
        self.assertIsNone(res.damage_info.dot)

        # Lança chamas = 2D6, ignora armadura + DoT
        res2 = self.engine.resolve_melee_maneuver(
            maneuver="punch",
            attacker_ref=8,
            attacker_skill=8,
            defender_ref=1,
            defender_defensive_skill=1,
            attacker_roll_1d10=10,
            defender_roll_1d10=1,
            attacker_limb="meat",
            damage_roll_1d6=1,
            cyberweapon_name="Lança chamas",
            cyberweapon_rolls=[4, 5],
        )
        self.assertTrue(res2.hit)
        self.assertEqual(res2.damage, 9)
        self.assertEqual(res2.damage_info.cyberweapon, "Lança chamas")
        self.assertTrue(res2.damage_info.ignore_armor)
        self.assertIsNotNone(res2.damage_info.dot)
        self.assertEqual(res2.damage_info.dot.rounds, 3)

        # Dano de ciberarma ainda soma MTC do TCO, quando informado.
        res3 = self.engine.resolve_melee_maneuver(
            maneuver="punch",
            attacker_ref=8,
            attacker_skill=8,
            defender_ref=1,
            defender_defensive_skill=1,
            attacker_roll_1d10=10,
            defender_roll_1d10=1,
            attacker_limb="meat",
            damage_roll_1d6=1,
            attacker_tco=10,
            cyberweapon_name="Soqueira de Aço",
            cyberweapon_rolls=[6],  # 1D6
        )
        self.assertTrue(res3.hit)
        # 1D6=6 +2 (mod spec) +2 (MTC TCO=10)
        self.assertEqual(res3.damage, 10)
        self.assertEqual(res3.damage_info.attacker_mtc, 2)

if __name__ == '__main__':
    unittest.main()