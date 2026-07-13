import random
from dataclasses import dataclass, field
from typing import Final, Literal, Sequence, TypeVar


@dataclass(frozen=True)
class InitiativeResult:
    roll_1d10: int
    ref: int
    total: int
    snapshot_used: bool
    attack_modifier: int
    aiming_allowed: bool


@dataclass(frozen=True)
class Combatant:
    key: str
    ref: int


AttackType = Literal["ranged", "melee"]
ExtendedActionKind = Literal["first_aid", "repair"]


WeaponClass = Literal["P", "SMG", "SG", "FUZ", "ArPes", "ArBra", "ArExo"]
RangeBand = Literal["point_blank", "near", "medium", "long", "extreme"]
# Mantém compatibilidade com saves antigos (SM/ESC/MG/ARCO).
WeaponTypeCode = Literal["P", "SMG", "SG", "FUZ", "ArPes", "ArBra", "ArExo", "SM", "ESC", "MG", "ARCO"]
ConcealmentCode = Literal["B", "J", "S", "N"]
AvailabilityCode = Literal["E", "C", "F", "R"]
ReliabilityCode = Literal["MB", "MC", "C", "PC"]


WeaponSkillName = Literal[
    "Armas Curtas",
    "Fuzil",
    "Arqueirismo",
    "Armas Pesadas",
    "Armas Brancas",
    "Esgrima",
    "Briga",
]


def weapon_skill_name_for_class(weapon_class: WeaponClass) -> WeaponSkillName:
    """Nome da perícia de arma usada para ataques com base na classe."""

    if weapon_class in ("P", "SMG"):
        return "Armas Curtas"
    if weapon_class in ("SG", "FUZ"):
        return "Fuzil"
    if weapon_class == "ArExo":
        return "Arqueirismo"
    if weapon_class == "ArPes":
        return "Armas Pesadas"
    if weapon_class == "ArBra":
        return "Armas Brancas"
    return "Armas Curtas"


MartialArtsAction = Literal[
    "punch",
    "kick",
    "block",
    "dodge",
    "throw",
    "lock",
    "escape",
    "choke",
    "trip",
    "grapple",
]


# Bônus por estilo/ação, conforme tabela do usuário.
MARTIAL_ARTS_BONUSES: dict[str, dict[MartialArtsAction, int]] = {
    "Karate (2)": {"punch": 2, "kick": 2, "block": 2},
    "Judo (1)": {"dodge": 1, "throw": 3, "lock": 2, "escape": 2, "trip": 2, "grapple": 2},
    "Boxe (1)": {"punch": 3, "block": 3, "dodge": 1},
    "Boxe Tailandês (4)": {"punch": 3, "kick": 3, "block": 2, "grapple": 1},
    "Choi Li Fut (3)": {"punch": 2, "kick": 2, "block": 2, "dodge": 1, "throw": 1, "trip": 2},
    "Aikido (3)": {
        "punch": 0,
        "kick": 0,
        "block": 4,
        "dodge": -3,
        "throw": 3,
        "lock": 3,
        "escape": 3,
        "choke": 1,
        "trip": 3,
        "grapple": 2,
    },
    "Kung Fu (3)": {"punch": 2, "kick": 2, "block": 2, "trip": 1},
    "Tae Kwon Do (4)": {"punch": 3, "kick": 3, "block": 2, "dodge": 1, "trip": 2},
    "Savate (2)": {"punch": 0, "kick": 4, "block": 1, "dodge": 1},
    "Luta Greco Romana (1)": {"throw": 3, "lock": 4, "escape": 4, "choke": 2, "trip": 2, "grapple": 4},
    "Capoeira (3)": {"punch": 1, "kick": 2, "block": 2, "dodge": 2, "trip": 3},
}


def martial_arts_bonus(style: str | None, action: MartialArtsAction) -> int:
    if not style:
        return 0
    return int(MARTIAL_ARTS_BONUSES.get(style, {}).get(action, 0))


MeleeManeuver = Literal["punch", "kick", "grapple", "throw"]
LimbMaterial = Literal["meat", "chrome"]


@dataclass(frozen=True)
class WeaponAttributes:
    """Atributos mínimos para regras de falha.

    reliability_threshold (0..10): em falha crítica com arma automática,
    rola-se 1d10; se <= threshold, ocorre o mau funcionamento (trava/descarrega).
    """

    automatic: bool
    reliability_threshold: int = 0


@dataclass(frozen=True)
class WeaponDamage:
    dice_qty: int
    dice_sides: int
    modifier: int


@dataclass(frozen=True)
class DamageOverTimeSpec:
    dice_qty: int
    dice_sides: int
    divisor: int
    rounds: int


@dataclass(frozen=True)
class CyberWeaponSpec:
    name: str
    # Se dice_qty/dice_sides forem None, o chamador pode aplicar esse spec como
    # "modificador" sobre a base de Soco/Chute.
    dice_qty: int | None = None
    dice_sides: int | None = None
    modifier: int = 0
    divisor: int = 1
    extra_dice_qty: int = 0
    extra_dice_sides: int = 6
    ap_vs_sp_only: bool = False
    ignore_armor: bool = False
    dot: DamageOverTimeSpec | None = None


CYBERWEAPON_SPECS: Final[dict[str, CyberWeaponSpec]] = {
    "Arranhadores": CyberWeaponSpec(name="Arranhadores", dice_qty=1, dice_sides=6, divisor=2),
    "Presas": CyberWeaponSpec(name="Presas", dice_qty=1, dice_sides=6, divisor=3),
    "Estripadores": CyberWeaponSpec(name="Estripadores", dice_qty=1, dice_sides=6, modifier=3, ap_vs_sp_only=True),
    "Garras": CyberWeaponSpec(name="Garras", dice_qty=3, dice_sides=6, ap_vs_sp_only=True),
    "Soqueira de Aço": CyberWeaponSpec(name="Soqueira de Aço", dice_qty=1, dice_sides=6, modifier=2),
    "Picador": CyberWeaponSpec(name="Picador", dice_qty=2, dice_sides=6),
    "Cibercobra": CyberWeaponSpec(name="Cibercobra", dice_qty=1, dice_sides=6),
    "Mão com martelo": CyberWeaponSpec(name="Mão com martelo", dice_qty=1, dice_sides=10),
    "Mão com Serra": CyberWeaponSpec(name="Mão com Serra", dice_qty=2, dice_sides=6, modifier=2),
    "Mão com prego": CyberWeaponSpec(name="Mão com prego", dice_qty=1, dice_sides=6, modifier=3, ap_vs_sp_only=True),
    "Pé com garra": CyberWeaponSpec(name="Pé com garra", dice_qty=1, dice_sides=6),
    "Pé com salto em ponta": CyberWeaponSpec(name="Pé com salto em ponta", dice_qty=2, dice_sides=6, ap_vs_sp_only=True),
    "Lança chamas": CyberWeaponSpec(
        name="Lança chamas",
        dice_qty=2,
        dice_sides=6,
        ignore_armor=True,
        dot=DamageOverTimeSpec(dice_qty=1, dice_sides=6, divisor=3, rounds=3),
    ),
    "Micromíssil": CyberWeaponSpec(name="Micromíssil", dice_qty=4, dice_sides=6),
    "Capacitor Laser": CyberWeaponSpec(name="Capacitor Laser", dice_qty=3, dice_sides=6),
    "Soco com Ciberbraço (+1)": CyberWeaponSpec(name="Soco com Ciberbraço (+1)", modifier=1),
    "Soco com Ciberbraço (Fibras Sintéticas +2)": CyberWeaponSpec(name="Soco com Ciberbraço (Fibras Sintéticas +2)", modifier=2),
    "Soco com Ciberbraço (Arietes Hidráulicos +3D6)": CyberWeaponSpec(
        name="Soco com Ciberbraço (Arietes Hidráulicos +3D6)",
        extra_dice_qty=3,
        extra_dice_sides=6,
    ),
    "Chute com Ciberperna (+2)": CyberWeaponSpec(name="Chute com Ciberperna (+2)", modifier=2),
    "Chute com Ciberperna (Fibras Sintéticas +4)": CyberWeaponSpec(name="Chute com Ciberperna (Fibras Sintéticas +4)", modifier=4),
    "Chute com Ciberperna (Arietes Hidráulicos +6D6)": CyberWeaponSpec(
        name="Chute com Ciberperna (Arietes Hidráulicos +6D6)",
        extra_dice_qty=6,
        extra_dice_sides=6,
    ),
}


@dataclass(frozen=True)
class WeaponProfile:
    name: str
    type_code: WeaponTypeCode
    weapon_class: WeaponClass
    accuracy: int  # -3..+3
    concealment: ConcealmentCode
    availability: AvailabilityCode
    damage: WeaponDamage
    ammo_type: str
    magazine_capacity: int
    cadence_full_auto: int
    reliability: ReliabilityCode
    weapon_range_m: int = 50

    def to_weapon_attributes(self) -> WeaponAttributes:
        return WeaponAttributes(
            automatic=self.cadence_full_auto > 0,
            reliability_threshold=reliability_threshold_from_code(self.reliability),
        )


def reliability_threshold_from_code(code: ReliabilityCode) -> int:
    # O usuário forneceu: MC=3 ou menos, C=5 ou menos, PC=8 ou menos.
    # Exemplo antigo usa MB (Muito Boa) -> tratamos como MC.
    code = normalize_weapon_reliability_code(code)
    if code in ("MC", "MB"):
        return 3
    if code == "C":
        return 5
    if code == "PC":
        return 8
    raise ValueError(f"Código de confiabilidade inválido: {code}")


def normalize_weapon_type_code(type_code: str) -> WeaponTypeCode:
    """Normaliza códigos de tipo antigos para os novos.

    Compatibilidade:
    - SM  -> SMG
    - ESC -> SG
    - MG  -> FUZ
    - ARCO -> ArExo
    """

    code = str(type_code).strip().upper()
    mapping = {
        "P": "P",
        "PISTOLA": "P",
        "PISTOL": "P",
        "SM": "SMG",
        "SMG": "SMG",
        "ESC": "SG",
        "SUBMETRALHADORA": "SMG",
        "SUBMACHINEGUN": "SMG",
        "ESP": "SG",
        "SHT": "SG",
        "SG": "SG",
        "ESPINGARDA": "SG",
        "SHOTGUN": "SG",
        "MG": "FUZ",
        "FUZ": "FUZ",
        "RIF": "FUZ",
        "FUZIL DE ASSALTO": "FUZ",
        "ASSAULT RIFLE": "FUZ",
        "ARPE": "ArPes",
        "HVY": "ArPes",
        "ARMAS PESADAS": "ArPes",
        "HEAVY WEAPONS": "ArPes",
        "ARBRA": "ArBra",
        "MELEE": "ArBra",
		"MEL": "ArBra",
        "AREXO": "ArExo",
        "EXOTIC": "ArExo",
		"EX": "ArExo",
        "ARCO": "ArExo",
		"BOW": "ArExo",
		"CROSSBOW": "ArExo",
		"BESTA": "ArExo",
		"BALESTRA": "ArExo"
    }
    code = mapping.get(code, code)
    return code  # type: ignore[return-value]


def weapon_type_code_for_storage(type_code: str) -> str:
    normalized = normalize_weapon_type_code(type_code)
    storage_mapping = {
        "SMG": "SM",
        "SG": "ESP",
        "FUZ": "FUZ",
        "ArPes": "ArPe",
        "ArBra": "ArBra",
        "ArExo": "ArExo",
        "P": "P",
    }
    return storage_mapping.get(normalized, normalized)


def normalize_weapon_concealment_code(code: str) -> ConcealmentCode:
    normalized = str(code).strip().upper()
    mapping = {
        "B": "B",
        "P": "B",
        "POCKET": "B",
        "BOLSO": "B",
        "J": "J",
        "JACKET": "J",
        "JAQUETA": "J",
        "S": "S",
        "L": "S",
        "LONG COAT": "S",
        "SOBRETUDO": "S",
        "N": "N",
        "CAN'T BE": "N",
        "CANT BE": "N",
        "NAO PODE": "N",
        "NÃO PODE": "N",
    }
    result = mapping.get(normalized, normalized)
    if result not in ("B", "J", "S", "N"):
        raise ValueError(f"Código de ocultamento inválido: {code}")
    return result  # type: ignore[return-value]


def normalize_weapon_availability_code(code: str) -> AvailabilityCode:
    normalized = str(code).strip().upper()
    mapping = {
        "E": "E",
        "EXCELENTE": "E",
        "EXCELENT": "E",
        "EXCELLENT": "E",
        "C": "C",
        "COMUM": "C",
        "COMMON": "C",
        "F": "F",
        "FRACA": "F",
        "POOR": "F",
        "R": "R",
        "RARA": "R",
        "RARE": "R",
    }
    result = mapping.get(normalized, normalized)
    if result not in ("E", "C", "F", "R"):
        raise ValueError(f"Código de disponibilidade inválido: {code}")
    return result  # type: ignore[return-value]


def normalize_weapon_reliability_code(code: str) -> ReliabilityCode:
    normalized = str(code).strip().upper()
    mapping = {
        "MB": "MC",
        "MC": "MC",
        "VR": "MC",
        "MUITO CONFIAVEL": "MC",
        "MUITO CONFIÁVEL": "MC",
        "C": "C",
        "ST": "C",
        "STANDARD": "C",
        "CONFIAVEL": "C",
        "CONFIÁVEL": "C",
        "PC": "PC",
        "UR": "PC",
        "UNRELIABLE": "PC",
        "POUCO CONFIAVEL": "PC",
        "POUCO CONFIÁVEL": "PC",
    }
    result = mapping.get(normalized, normalized)
    if result not in ("MC", "C", "PC"):
        raise ValueError(f"Código de confiabilidade inválido: {code}")
    return result  # type: ignore[return-value]


def weapon_class_from_type_code(type_code: WeaponTypeCode) -> WeaponClass:
    type_code = normalize_weapon_type_code(type_code)

    if type_code == "P":
        return "P"
    if type_code == "SMG":
        return "SMG"
    if type_code == "SG":
        return "SG"
    if type_code == "FUZ":
        return "FUZ"
    if type_code == "ArPes":
        return "ArPes"
    if type_code == "ArBra":
        return "ArBra"
    if type_code == "ArExo":
        return "ArExo"
    # Fallback defensivo (não deveria acontecer com Literal).
    return "P"


def parse_damage_notation(text: str) -> WeaponDamage:
    """Parseia notação tipo '2D6+3' ou '2d6+3' ou '2D6-1'."""

    s = text.strip().lower().replace(" ", "")
    if "d" not in s:
        raise ValueError("dano deve estar no formato XdY(+/-)Z")
    left, right = s.split("d", 1)
    if not left.isdigit():
        raise ValueError("quantidade de dados inválida")
    dice_qty = int(left)
    if dice_qty <= 0:
        raise ValueError("dice_qty deve ser >= 1")

    modifier = 0
    if "+" in right:
        sides_str, mod_str = right.split("+", 1)
        modifier = int(mod_str)
    elif "-" in right:
        sides_str, mod_str = right.split("-", 1)
        modifier = -int(mod_str)
    else:
        sides_str = right

    if not sides_str.isdigit():
        raise ValueError("lados do dado inválidos")
    dice_sides = int(sides_str)
    if dice_sides <= 1:
        raise ValueError("dice_sides deve ser >= 2")

    return WeaponDamage(dice_qty=dice_qty, dice_sides=dice_sides, modifier=modifier)


FumbleOutcomeKind = Literal[
    "no_malfunction",
    "weapon_failure",
    "weapon_drop",
    "weapon_unloads",
    "weapon_jam",
    "self_injury",
    "friendly_fire",
]


@dataclass(frozen=True)
class FumbleResolution:
    roll_1d10: int
    outcome: FumbleOutcomeKind
    reliability_test_roll_1d10: int | None
    reliability_success: bool | None
    location: str | None
    location_roll_1d10: int | None


@dataclass(frozen=True)
class RangedAttackRoll:
    natural_1d10: int
    ref: int
    skill: int
    base_total: int
    critical: bool
    fumble: bool
    critical_extra_1d10: int
    total: int


@dataclass(frozen=True)
class RangedAttackResolution:
    hit: bool
    difficulty: int | None
    margin: int
    total: int
    critical: bool
    fumble: bool


@dataclass(frozen=True)
class BurstFireResolution:
    hit: bool
    difficulty: int | None
    total: int
    margin: int
    bullets_fired: int
    bullets_hit: int
    critical: bool
    fumble: bool


@dataclass(frozen=True)
class FullAutoResolution:
    difficulty: int | None
    total: int
    margin: int
    bullets_fired: int
    hits: int
    critical: bool
    fumble: bool


@dataclass(frozen=True)
class SuppressionResolution:
    suppression_value: float
    avoided: bool
    hits_taken: int


@dataclass(frozen=True)
class MicrowaveSideEffectResolution:
    roll_1d6: int
    effect: str
    duration_turns: int = 0
    ref_penalty: int = 0
    limb: str | None = None


@dataclass(frozen=True)
class AttackModifierInputs:
    target_immobile: bool = False  # +4
    target_dodging: bool = False  # -2 (apenas melee)
    target_moving: bool = False  # penalidade por REF do alvo
    target_ref: int = 0

    quick_draw: bool = False  # -3 (sacar rápido / tiro rápido)
    ambush: bool = False  # +5
    called_shot: bool = False  # -4
    ricochet_or_indirect: bool = False  # -5
    blinded_dust_light: bool = False  # -3
    target_silhouetted: bool = False  # +2
    turning_to_face_target: bool = False  # -2
    dual_wield: bool = False  # -3
    firing_while_running: bool = False  # -3
    hip_firing: bool = False  # -2 (braço instalado no quadril)
    body_turret_mount: bool = False  # +2
    vehicle_mount_no_turret: bool = False  # -4

    target_large: bool = False  # +4
    target_small: bool = False  # -4
    target_tiny: bool = False  # -6

    laser_sight: bool = False  # +1
    targeting_system: bool = False  # +1
    smartgun: bool = False  # +2
    smartgoggles: bool = False  # +2
    telescopic_sight: bool = False  # +1 médio, +2 extremo


@dataclass(frozen=True)
class AttackModifierBreakdown:
    total: int
    parts: list[tuple[str, int]]


@dataclass
class ExtendedAction:
    kind: ExtendedActionKind
    remaining_turns: int


@dataclass
class CombatantActionState:
    key: str
    aim_bonus: int = 0  # 0..3
    dodge_active: bool = False
    parry_active: bool = False
    # Se True, a próxima vez que esse combatente iniciar um turno, ele não terá ação.
    action_forfeited_next_turn: bool = False
    # Estado do turno atual (controlado por begin_turn).
    action_available: bool = True
    extended_action: ExtendedAction | None = None


@dataclass(frozen=True)
class AttackActionResult:
    attack_type: AttackType
    attack_modifier: int
    aim_spent: int


@dataclass(frozen=True)
class ParryDamageResult:
    remaining_damage_to_target: int
    parry_object_hp_after: int | None
    parry_object_broken: bool


@dataclass(frozen=True)
class MeleeOpposedRoll:
    attacker_roll_1d10: int
    defender_roll_1d10: int
    attacker_total: int
    defender_total: int
    attacker_wins: bool
    margin: int


@dataclass(frozen=True)
class MeleeManeuverResolution:
    maneuver: MeleeManeuver
    opposed: MeleeOpposedRoll
    hit: bool
    damage: int
    target_prone: bool
    stun_check_modifier: int
    grapple_established: bool
    damage_info: "MeleeDamageInfo" = field(default_factory=lambda: MeleeDamageInfo())


@dataclass(frozen=True)
class MeleeDamageInfo:
    attacker_tco: int | None = None
    attacker_mtc: int = 0
    cyberweapon: str | None = None
    ap_vs_sp_only: bool = False
    ignore_armor: bool = False
    dot: DamageOverTimeSpec | None = None

class FNFFEngine:
    # A trava antiga desabilitava ataques após 40 de dano acumulado.
    # O usuário pediu para remover essa trava; mantemos a constante apenas
    # por compatibilidade (não é mais usada para bloquear).
    ATTACK_LOCK_DAMAGE_THRESHOLD = 40

    WOUND_TIERS = [
        "Leve",
        "Grave",
        "Crítico",
        "Mortal-0",
        "Mortal-1",
        "Mortal-2",
        "Mortal-3",
        "Mortal-4",
        "Mortal-5",
        "Mortal-6",
    ]
    WOUND_SUBLEVELS_PER_TIER = 4
    MAX_WOUND_DAMAGE = len(WOUND_TIERS) * WOUND_SUBLEVELS_PER_TIER  # 40

    def calculate_mtc_from_vit(self, vit: int) -> int:
        """Calcula MTC a partir de VIT, seguindo a tabela do livro.

        Mapeamento:
        - VIT <= 2 -> 0
        - 3..4 -> 1
        - 5..7 -> 2
        - 8..9 -> 3
        - 10 -> 4
        - 11+ -> 5 (limite)
        """
        if vit <= 2:
            return 0
        if vit <= 4:
            return 1
        if vit <= 7:
            return 2
        if vit <= 9:
            return 3
        if vit == 10:
            return 4
        return 5

    def calculate_mtc_from_tco(self, tco: int) -> int:
        """Calcula MTC (Modificador de Tipo Corporal) a partir de TCO.

        Tabela fornecida pelo usuário:
        - 2: -2
        - 3..4: -1
        - 5..7: 0
        - 8..9: +1
        - 10: +2
        - 11..12: +4
        - 13..14: +6
        - 15+: +8
        """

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

    def roll_initiative(
        self,
        ref: int,
        *,
        round_number: int = 1,
        snapshot: bool = False,
        combat_sense: int = 0,
        roll_1d10: int | None = None,
    ) -> InitiativeResult:
        """Rola iniciativa: 1d10 + REF.

        Regras solicitadas:
        - Iniciativa é rerolada no início de cada rodada (o chamador deve passar round_number).
        - Snapshot/Saque Rápido/Iaijutsu (apenas 1ª rodada): +3 iniciativa na rodada,
          mas -3 em todos os ataques do turno e não permite mira/luneta.

            Ajuste (pedido do usuário): Solos somam Noção de Combate à iniciativa.
            - Total = 1d10 + REF + Noção de Combate
        """

        if roll_1d10 is None:
            roll_1d10 = self.roll(1, 10)
        if not (1 <= roll_1d10 <= 10):
            raise ValueError("roll_1d10 deve estar entre 1 e 10")

        base_total = roll_1d10 + int(ref) + int(combat_sense)

        if snapshot and round_number == 1:
            return InitiativeResult(
                roll_1d10=roll_1d10,
                ref=ref,
                total=base_total + 3,
                snapshot_used=True,
                attack_modifier=-3,
                aiming_allowed=False,
            )

        return InitiativeResult(
            roll_1d10=roll_1d10,
            ref=ref,
            total=base_total,
            snapshot_used=False,
            attack_modifier=0,
            aiming_allowed=True,
        )

    def calculate_ref_current(self, *, ref_total: int, vc_total: int) -> int:
        """Calcula REF Atual a partir de REF Total e VC.

        Regra fornecida: VC (Valor de Carga) reduz o REF atual.
        Implementação mínima: REF_atual = max(0, REF_total - VC_total)
        """

        return max(0, int(ref_total) - int(vc_total))

    def max_carry_capacity(self, *, tco: int) -> int:
        """Capacidade máxima de carga (em unidades de VC), conforme regra: TCO x 10."""

        return int(tco) * 10

    def begin_turn(self, state: CombatantActionState) -> CombatantActionState:
        """Inicia o turno do combatente.

        Efeitos "até o próximo turno" expiram aqui (Dodge/Parry).
        Se ele usou Dodge como reação fora do turno, a ação desse turno é perdida.
        """

        state.dodge_active = False
        state.parry_active = False
        if state.action_forfeited_next_turn:
            state.action_available = False
            state.action_forfeited_next_turn = False
        else:
            state.action_available = True
        return state

    def _require_action(self, state: CombatantActionState) -> None:
        if not state.action_available:
            raise ValueError("combatente não tem ação disponível neste turno")

    def action_attack(
        self,
        state: CombatantActionState,
        *,
        attack_type: AttackType,
        snapshot_attack_modifier: int = 0,
        spend_aim: bool = True,
    ) -> AttackActionResult:
        """Atacar: dispara ou golpeia (até ROF máx) — aqui só modelamos modificadores.

        - Aim só aplica em ataque à distância, e é gasto no próximo ataque.
        - Snapshot/Iaijutsu (se usado na iniciativa) entra via snapshot_attack_modifier.
        """

        self._require_action(state)
        aim_spent = 0
        attack_modifier = snapshot_attack_modifier

        if attack_type == "ranged" and spend_aim and state.aim_bonus > 0:
            aim_spent = state.aim_bonus
            attack_modifier += aim_spent
            state.aim_bonus = 0

        # Iniciar/continuar ação estendida é incompatível com atacar.
        state.extended_action = None
        state.action_available = False
        return AttackActionResult(
            attack_type=attack_type,
            attack_modifier=attack_modifier,
            aim_spent=aim_spent,
        )

    def action_aim(self, state: CombatantActionState) -> CombatantActionState:
        """Mirar: +1 no próximo ataque à distância, acumulando até 3 turnos (+3)."""

        self._require_action(state)
        state.aim_bonus = min(3, state.aim_bonus + 1)
        # Mirar cancela ações estendidas? regra não diz; mantemos (não mexe).
        state.action_available = False
        return state

    def action_dodge(self, state: CombatantActionState) -> CombatantActionState:
        """Esquiva (Dodge): defesa total.

        - Aplica -2 em ataques corpo a corpo contra você até o próximo turno.
        - Não afeta ataques à distância.
        - Pode ser usada no próprio turno (consome ação).
        """

        self._require_action(state)
        state.dodge_active = True
        state.action_available = False
        return state

    def reaction_dodge(self, state: CombatantActionState) -> CombatantActionState:
        """Esquiva fora do turno: sacrifica a próxima ação para ativar Dodge agora."""

        if state.action_forfeited_next_turn:
            raise ValueError("já sacrificou a próxima ação")
        state.dodge_active = True
        state.action_forfeited_next_turn = True
        return state

    def melee_attack_modifier_against(self, target_state: CombatantActionState) -> int:
        """Modificador aplicado ao atacante ao tentar acertar um alvo.

        Regra: Dodge só afeta corpo a corpo (-2). Ataques à distância não são afetados.
        """

        return -2 if target_state.dodge_active else 0

    def melee_defense_modifier(self, target_state: CombatantActionState) -> int:
        """Bônus defensivo do alvo contra corpo a corpo.

        Regra: Parry concede +1 enquanto estiver ativo.
        """

        return 1 if target_state.parry_active else 0

    def action_parry(self, state: CombatantActionState) -> CombatantActionState:
        """Parar/Aparar (Parry): defesa total com um objeto até o próximo turno."""

        self._require_action(state)
        state.parry_active = True
        state.action_available = False
        return state

    def apply_parry_to_damage(
        self,
        damage: int,
        *,
        parry_object_hp: int | None,
        parry_object_is_sword: bool,
        heavy_attack: bool = False,
        break_roll_0_1: float | None = None,
    ) -> ParryDamageResult:
        """Aplica a regra de Parry no dano de um ataque corpo a corpo.

        Modelo mínimo (preciso e testável):
        - Se não for espada: o objeto tem "HP" (parry_object_hp) e absorve dano até zerar.
        - Se for espada: não sofre dano, mas contra ataque pesado tem 10% de chance de quebrar.

        Observação: o sistema detalhado de "ataque deve vencer o objeto" depende da
        modelagem de rolagens/valores do item; aqui focamos no resultado sobre o dano.
        """

        if damage <= 0:
            return ParryDamageResult(0, parry_object_hp, False)

        if parry_object_is_sword:
            broke = False
            if heavy_attack:
                r = random.random() if break_roll_0_1 is None else break_roll_0_1
                broke = r < 0.10
            # Regra solicitada: espadas não sofrem dano. Interpretação: se o Parry aconteceu,
            # a espada bloqueia o golpe (dano no alvo = 0), mas pode quebrar vs ataque pesado.
            return ParryDamageResult(0, parry_object_hp, broke)

        if parry_object_hp is None:
            # Sem HP informado, não dá pra interceptar de forma regrada.
            return ParryDamageResult(damage, None, False)

        absorbed = min(damage, parry_object_hp)
        remaining = damage - absorbed
        hp_after = max(0, parry_object_hp - absorbed)
        broken = hp_after == 0 and damage > 0
        return ParryDamageResult(remaining, hp_after, broken)

    def start_extended_action(
        self,
        state: CombatantActionState,
        *,
        kind: ExtendedActionKind,
        turns_required: int,
    ) -> CombatantActionState:
        """Primeiros Socorros / Reparo: ações que podem levar mais de um turno."""

        if turns_required <= 0:
            raise ValueError("turns_required deve ser >= 1")
        self._require_action(state)
        state.extended_action = ExtendedAction(kind=kind, remaining_turns=turns_required)
        # O turno inicial já conta.
        state.extended_action.remaining_turns -= 1
        if state.extended_action.remaining_turns <= 0:
            state.extended_action = None
        state.action_available = False
        return state

    def continue_extended_action(self, state: CombatantActionState) -> CombatantActionState:
        """Avança uma ação estendida em +1 turno."""

        self._require_action(state)
        if state.extended_action is None:
            raise ValueError("nenhuma ação estendida em andamento")
        state.extended_action.remaining_turns -= 1
        if state.extended_action.remaining_turns <= 0:
            state.extended_action = None
        state.action_available = False
        return state

    def order_turns_for_round(
        self,
        combatants: Sequence[Combatant],
        *,
        round_number: int = 1,
        snapshot_keys: set[str] | None = None,
        forced_rolls_1d10: dict[str, int] | None = None,
    ) -> list[tuple[Combatant, InitiativeResult]]:
        """Gera a ordem de turno de uma rodada pela iniciativa (maior primeiro)."""

        snapshot_keys = snapshot_keys or set()
        forced_rolls_1d10 = forced_rolls_1d10 or {}

        results: list[tuple[Combatant, InitiativeResult]] = []
        for c in combatants:
            res = self.roll_initiative(
                c.ref,
                round_number=round_number,
                snapshot=(c.key in snapshot_keys),
                roll_1d10=forced_rolls_1d10.get(c.key),
            )
            results.append((c, res))

        # Ordenação determinística: total desc, REF desc, key asc
        results.sort(key=lambda pair: (-pair[1].total, -pair[0].ref, pair[0].key))
        return results

    T = TypeVar("T")

    def hold_action_move_after(
        self,
        current_order: Sequence[T],
        *,
        actor: T,
        after: T,
    ) -> list[T]:
        """Implementa "Segurar Ação" reordenando a fila de turnos.

        O ator (actor) só pode segurar para agir *depois* de alguém que ainda não agiu,
        isto é, o alvo (after) precisa estar depois do actor na ordem atual.
        """

        order = list(current_order)
        try:
            actor_index = order.index(actor)
        except ValueError as e:
            raise ValueError("actor não existe na ordem atual") from e

        try:
            after_index = order.index(after)
        except ValueError as e:
            raise ValueError("after não existe na ordem atual") from e

        if actor == after:
            raise ValueError("actor e after devem ser diferentes")
        if after_index <= actor_index:
            raise ValueError("after deve estar depois de actor para segurar ação")

        # Remove e reinsere após o alvo.
        order.pop(actor_index)

        # Se removemos um índice antes do after, after desloca -1.
        if actor_index < after_index:
            after_index -= 1
        order.insert(after_index + 1, actor)
        return order

    def damage_penalty_from_total_damage(self, total_damage: int) -> int:
        """Converte dano acumulado em penalidade universal de resistência/REF.

        Regras pedidas:
        - Leve (0-4) = 0
        - Grave (5-8) = 1
        - Crítico (9-12) = 2
        - Mortal-0 (13-16) = 3
        - Mortal-1 (17-20) = 4
        - Mortal-2 (21-24) = 5
        - Mortal-3 (25-28) = 6
        - Mortal-4 (29-32) = 7
        - Mortal-5 (33-36) = 8
        - Mortal-6 (37-40+) = 9
        """

        damage = max(0, int(total_damage))
        if damage <= 4:
            return 0
        if damage <= 8:
            return 1
        if damage <= 12:
            return 2
        if damage <= 16:
            return 3
        if damage <= 20:
            return 4
        if damage <= 24:
            return 5
        if damage <= 28:
            return 6
        if damage <= 32:
            return 7
        if damage <= 36:
            return 8
        return 9

    def effective_resistance_vit(self, vit: int, *, total_damage: int = 0, tco_bonus: int = 0) -> int:
        """Aplica bônus de TCO e penalidade por dano ao valor de resistência."""

        effective = int(vit) + int(tco_bonus) - self.damage_penalty_from_total_damage(total_damage)
        return max(0, effective)

    def resolve_stun_check(
        self,
        vit: int,
        roll_1d10: int,
        *,
        total_damage: int = 0,
        tco_bonus: int = 0,
        immune: bool = False,
    ) -> bool:
        """Retorna True se falhou o teste e ficou atordoado.

        Regra solicitada: se o valor do 1d10 passar de VIT, exibir Atordoado.
        """
        if immune:
            return False
        effective_vit = self.effective_resistance_vit(vit, total_damage=total_damage, tco_bonus=tco_bonus)
        return roll_1d10 > effective_vit

    def mortal_level_from_damage(self, total_damage: int) -> int | None:
        """Retorna o nível Mortal (0..6) se estiver em Mortal-0+, senão None."""
        tier, _ = self.damage_to_wound_tier(total_damage)
        if not tier.startswith("Mortal-"):
            return None
        try:
            return int(tier.split("-", 1)[1])
        except (ValueError, IndexError):
            return None

    def death_target_number(self, vit: int, mortal_level: int, *, total_damage: int = 0, tco_bonus: int = 0) -> int:
        """Número alvo do Teste contra Morte.

        Regra do livro (exemplo): VIT 10 com ferimento MORTAL 4 → precisa tirar < (10-4)=6.
        """
        effective_vit = self.effective_resistance_vit(vit, total_damage=total_damage, tco_bonus=tco_bonus)
        return effective_vit - mortal_level

    def resolve_death_check(
        self,
        vit: int,
        mortal_level: int,
        roll_1d10: int,
        *,
        total_damage: int = 0,
        tco_bonus: int = 0,
        immune: bool = False,
    ) -> str:
        """Resolve o Teste contra Morte.

        Sucesso se 1d10 < (VIT - Mortal).
        Retorna:
        - "VIVO" se passou
        - "MORTO" se falhou
        """
        if immune:
            return "VIVO"
        target = self.death_target_number(vit, mortal_level, total_damage=total_damage, tco_bonus=tco_bonus)
        return "VIVO" if roll_1d10 < target else "MORTO"

    def resolve_poison_check(
        self,
        vit: int,
        roll_1d10: int,
        *,
        total_damage: int = 0,
        tco_bonus: int = 0,
        immune: bool = False,
    ) -> bool:
        """Resolve um teste genérico de resistência a veneno.

        Não havia regra específica no código anterior; por consistência com
        Atordoamento e Morte, usa a mesma resistência baseada em VIT/TCO e
        respeita imunidades.
        """

        if immune:
            return False
        effective_vit = self.effective_resistance_vit(vit, total_damage=total_damage, tco_bonus=tco_bonus)
        return roll_1d10 > effective_vit

    LOCATIONS = {
        (2, 4): "Torso",
        (5, 5): "Braço Direito",
        (6, 6): "Braço Esquerdo",
        (7, 8): "Perna Direita",
        (9, 10): "Perna Esquerda",
        (1, 1): "Cabeça" 
    }

    def is_attack_locked(self, total_damage: int) -> bool:
        # Trava removida: nunca bloqueia o ataque.
        return False

    def damage_to_wound_tier(self, damage: int) -> tuple[str, int]:
        """Converte dano bruto em (tier, subnível) no esquema de 10 níveis.

        Regras:
        - 1..4: Leve 1..4
        - 5..8: Grave 1..4
        - ...
        - 37..40: Mortal-6 1..4
        - >40: clampa em Mortal-6 4
        """
        if damage <= 0:
            return "", 0

        clamped = min(damage, self.MAX_WOUND_DAMAGE)
        tier_index = (clamped - 1) // self.WOUND_SUBLEVELS_PER_TIER
        sublevel = ((clamped - 1) % self.WOUND_SUBLEVELS_PER_TIER) + 1
        return self.WOUND_TIERS[tier_index], sublevel

    def format_wound_level(self, damage: int) -> str:
        tier, sublevel = self.damage_to_wound_tier(damage)
        if not tier:
            return ""
        return f"{tier} {sublevel}"

    def roll(self, dice_qty, dice_sides):
        return sum(random.randint(1, dice_sides) for _ in range(dice_qty))

    def _clamp_1d10(self, roll_1d10: int) -> int:
        if not (1 <= roll_1d10 <= 10):
            raise ValueError("rolagem 1d10 deve estar entre 1 e 10")
        return roll_1d10

    def range_band(self, *, distance_m: float, weapon_range_m: float) -> RangeBand | None:
        """Converte distância em faixa: PB/near/medium/long/extreme.

        Definições pedidas:
        - Queima-Roupa: < 1/4 do alcance da arma
        - Perto: <= 1/4
        - Médio: <= 1/2
        - Longo: <= 1x
        - Extremo: <= 2x
        """

        if weapon_range_m <= 0:
            raise ValueError("weapon_range_m deve ser > 0")
        if distance_m < 0:
            raise ValueError("distance_m deve ser >= 0")

        q = weapon_range_m / 4
        half = weapon_range_m / 2
        if distance_m < q:
            return "point_blank"
        if distance_m <= q:
            return "near"
        if distance_m <= half:
            return "medium"
        if distance_m <= weapon_range_m:
            return "long"
        if distance_m <= weapon_range_m * 2:
            return "extreme"
        return None

    # DVs (tabela única) por classe e faixa.
    # Nota: ArBra (armas brancas) não é arma de disparo e não aparece nesta tabela.
    SHOOTING_DIFFICULTY_TABLE: dict[WeaponClass, dict[RangeBand, int | None]] = {
        "P": {
            "point_blank": 10,
            "near": 15,
            "medium": 20,
            "long": 25,
            "extreme": 30,
        },
        "SMG": {
            "point_blank": 5,
            "near": 10,
            "medium": 15,
            "long": 20,
            "extreme": 25,
        },
        "SG": {
            "point_blank": 10,
            "near": 15,
            "medium": 25,
            "long": 30,
            "extreme": None,
        },
        "FUZ": {
            "point_blank": 15,
            "near": 10,
            "medium": 10,
            "long": 15,
            "extreme": 25,
        },
        # Por enquanto, ArPes reaproveita a linha de FUZ (ajustável depois se você trouxer a tabela específica).
        "ArPes": {
            "point_blank": 15,
            "near": 10,
            "medium": 10,
            "long": 15,
            "extreme": 25,
        },
        # Exóticas (arcos/lasers/etc.) reaproveitam a linha "SMG" por compatibilidade.
        "ArExo": {
            "point_blank": 5,
            "near": 10,
            "medium": 15,
            "long": 20,
            "extreme": 25,
        },
    }

    def shooting_difficulty(
        self,
        *,
        weapon_class: WeaponClass,
        distance_m: float,
        weapon_range_m: float,
    ) -> int | None:
        band = self.range_band(distance_m=distance_m, weapon_range_m=weapon_range_m)
        if band is None:
            return None
        if weapon_class == "ArBra":
            raise ValueError("ArBra não é uma classe de arma de disparo")
        return self.SHOOTING_DIFFICULTY_TABLE[weapon_class][band]

    def roll_melee_opposed_test(
        self,
        *,
        attacker_ref: int,
        attacker_skill: int,
        defender_ref: int,
        defender_defensive_skill: int,
        attacker_roll_1d10: int | None = None,
        defender_roll_1d10: int | None = None,
        attacker_flat_modifier: int = 0,
        defender_flat_modifier: int = 0,
    ) -> MeleeOpposedRoll:
        """Teste oposto de melee.

        Regra solicitada:
        Atacante: 1d10 + REF + Perícia
        Defensor: 1d10 + REF + Perícia defensiva
        """

        a_roll = self.roll(1, 10) if attacker_roll_1d10 is None else self._clamp_1d10(attacker_roll_1d10)
        d_roll = self.roll(1, 10) if defender_roll_1d10 is None else self._clamp_1d10(defender_roll_1d10)

        a_total = a_roll + int(attacker_ref) + int(attacker_skill) + int(attacker_flat_modifier)
        d_total = d_roll + int(defender_ref) + int(defender_defensive_skill) + int(defender_flat_modifier)
        attacker_wins = a_total > d_total
        margin = a_total - d_total
        return MeleeOpposedRoll(
            attacker_roll_1d10=a_roll,
            defender_roll_1d10=d_roll,
            attacker_total=a_total,
            defender_total=d_total,
            attacker_wins=attacker_wins,
            margin=margin,
        )

    def _punch_damage(self, *, limb: LimbMaterial, roll_1d6: int | None = None) -> int:
        # Soco (braço de carne): 1d6/2. Usamos arredondamento pra cima.
        r = self.roll(1, 6) if roll_1d6 is None else int(roll_1d6)
        if not (1 <= r <= 6):
            raise ValueError("roll_1d6 deve estar entre 1 e 6")
        if limb == "meat":
            return max(1, (r + 1) // 2)
        # Cromo: sem especificação numérica; default mínimo consistente: 1d6.
        return r

    def _kick_damage(self, *, limb: LimbMaterial, roll_1d6: int | None = None) -> int:
        # Chute (perna de carne): 1d6.
        r = self.roll(1, 6) if roll_1d6 is None else int(roll_1d6)
        if not (1 <= r <= 6):
            raise ValueError("roll_1d6 deve estar entre 1 e 6")
        if limb == "meat":
            return r
        # Cromo: não foi especificado; damos um bônus pequeno e fácil de ajustar.
        return r + 2

    def resolve_melee_maneuver(
        self,
        *,
        maneuver: MeleeManeuver,
        attacker_ref: int,
        attacker_skill: int,
        defender_ref: int,
        defender_defensive_skill: int,
        defender_state: CombatantActionState | None = None,
        attacker_roll_1d10: int | None = None,
        defender_roll_1d10: int | None = None,
        damage_roll_1d6: int | None = None,
        attacker_limb: LimbMaterial = "meat",
        attacker_tco: int | None = None,
        cyberweapon_name: str | None = None,
        cyberweapon_rolls: Sequence[int] | None = None,
        requires_grapple: bool = False,
        grappled: bool = False,
    ) -> MeleeManeuverResolution:
        """Resolve uma manobra de melee usando teste oposto.

        - Dodge: aplica -2 no atacante até o próximo turno (se defender_state.dodge_active).
        - Parry: concede +1 defensivo (se defender_state.parry_active).
        - Grapple: necessário para Throw/estrangulamentos (throw pode exigir grappled=True).
        - Throw: 1d6 dano, alvo cai, teste de atordoamento com -2 (reportado no resultado).
        """

        if requires_grapple and not grappled:
            raise ValueError("Manobra requer Grapple ativo")

        attacker_mod = 0
        defender_mod = 0
        if defender_state is not None:
            attacker_mod += self.melee_attack_modifier_against(defender_state)
            defender_mod += self.melee_defense_modifier(defender_state)

        opposed = self.roll_melee_opposed_test(
            attacker_ref=attacker_ref,
            attacker_skill=attacker_skill,
            defender_ref=defender_ref,
            defender_defensive_skill=defender_defensive_skill,
            attacker_roll_1d10=attacker_roll_1d10,
            defender_roll_1d10=defender_roll_1d10,
            attacker_flat_modifier=attacker_mod,
            defender_flat_modifier=defender_mod,
        )

        hit = opposed.attacker_wins
        damage = 0
        damage_info = MeleeDamageInfo()
        prone = False
        stun_mod = 0
        grapple_established = grappled

        if maneuver == "grapple":
            grapple_established = hit
        elif maneuver == "throw":
            if not grappled:
                raise ValueError("Throw requer Grapple ativo")
            if hit:
                damage = self.roll(1, 6) if damage_roll_1d6 is None else int(damage_roll_1d6)
                if not (1 <= damage <= 6):
                    raise ValueError("damage_roll_1d6 deve estar entre 1 e 6")
                prone = True
                stun_mod = -2
        elif maneuver == "punch":
            if hit:
                damage = self._punch_damage(limb=attacker_limb, roll_1d6=damage_roll_1d6)
        elif maneuver == "kick":
            if hit:
                damage = self._kick_damage(limb=attacker_limb, roll_1d6=damage_roll_1d6)
        else:
            raise ValueError(f"manobra inválida: {maneuver}")

        # Ciberarmas: sobrescrevem/ajustam o dano base (pedido do usuário).
        # Observação: a aplicação de armadura (ignorar SP/AP vs SP) fica no caller (UI).
        if hit and damage > 0 and cyberweapon_name and maneuver in ("punch", "kick"):
            spec = CYBERWEAPON_SPECS.get(str(cyberweapon_name))
            if spec is None:
                raise ValueError(f"ciberarma inválida: {cyberweapon_name}")

            rolls = list(cyberweapon_rolls) if cyberweapon_rolls is not None else None
            roll_i = 0

            def take_roll(*, sides: int) -> int:
                nonlocal roll_i
                if rolls is None:
                    return int(self.roll(1, sides))
                if roll_i >= len(rolls):
                    raise ValueError("cyberweapon_rolls insuficiente")
                r = int(rolls[roll_i])
                roll_i += 1
                if not (1 <= r <= int(sides)):
                    raise ValueError("cyberweapon_roll fora da faixa")
                return r

            total = 0
            if spec.dice_qty is not None and spec.dice_sides is not None:
                total += sum(take_roll(sides=int(spec.dice_sides)) for _ in range(int(spec.dice_qty)))
                total += int(spec.modifier)
            else:
                total += int(damage) + int(spec.modifier)

            if int(spec.extra_dice_qty) > 0:
                total += sum(take_roll(sides=int(spec.extra_dice_sides)) for _ in range(int(spec.extra_dice_qty)))

            if int(spec.divisor) > 1:
                total = max(1, (int(total) + int(spec.divisor) - 1) // int(spec.divisor))

            damage = int(total)
            damage_info = MeleeDamageInfo(
                attacker_tco=attacker_tco,
                attacker_mtc=0,
                cyberweapon=str(cyberweapon_name),
                ap_vs_sp_only=bool(spec.ap_vs_sp_only),
                ignore_armor=bool(spec.ignore_armor),
                dot=spec.dot,
            )

        # Modificador de dano melee baseado em TCO (via MTC derivado da tabela do usuário).
        if hit and damage > 0 and attacker_tco is not None:
            mtc = int(self.calculate_mtc_from_tco(int(attacker_tco)))
            damage = int(damage) + mtc
            if damage < 1:
                damage = 1
            damage_info = MeleeDamageInfo(
                attacker_tco=int(attacker_tco),
                attacker_mtc=int(mtc),
                cyberweapon=damage_info.cyberweapon,
                ap_vs_sp_only=bool(damage_info.ap_vs_sp_only),
                ignore_armor=bool(damage_info.ignore_armor),
                dot=damage_info.dot,
            )

        return MeleeManeuverResolution(
            maneuver=maneuver,
            opposed=opposed,
            hit=hit,
            damage=damage,
            damage_info=damage_info,
            target_prone=prone,
            stun_check_modifier=stun_mod,
            grapple_established=grapple_established,
        )

    def roll_ranged_attack(
        self,
        *,
        ref: int,
        skill: int,
        roll_1d10: int | None = None,
        critical_extra_roll_1d10: int | None = None,
        flat_modifier: int = 0,
    ) -> RangedAttackRoll:
        """Rola teste de ataque à distância: 1d10 + REF + perícia.

        - 10 natural: crítico, adiciona +1d10 ao total.
        - 1 natural: fumble (a tabela de falhas é externa; aqui só sinalizamos).
        """

        natural = self.roll(1, 10) if roll_1d10 is None else self._clamp_1d10(roll_1d10)
        base_total = natural + ref + skill + flat_modifier

        critical = natural == 10
        fumble = natural == 1
        extra = 0
        if critical:
            extra = self.roll(1, 10) if critical_extra_roll_1d10 is None else self._clamp_1d10(critical_extra_roll_1d10)

        total = base_total + extra
        return RangedAttackRoll(
            natural_1d10=natural,
            ref=ref,
            skill=skill,
            base_total=base_total,
            critical=critical,
            fumble=fumble,
            critical_extra_1d10=extra,
            total=total,
        )

    def resolve_ranged_attack(
        self,
        *,
        weapon_class: WeaponClass,
        distance_m: float,
        weapon_range_m: float,
        ref: int,
        skill: int,
        roll_1d10: int | None = None,
        critical_extra_roll_1d10: int | None = None,
        flat_modifier: int = 0,
    ) -> RangedAttackResolution:
        diff = self.shooting_difficulty(
            weapon_class=weapon_class,
            distance_m=distance_m,
            weapon_range_m=weapon_range_m,
        )
        roll = self.roll_ranged_attack(
            ref=ref,
            skill=skill,
            roll_1d10=roll_1d10,
            critical_extra_roll_1d10=critical_extra_roll_1d10,
            flat_modifier=flat_modifier,
        )
        if diff is None:
            return RangedAttackResolution(
                hit=False,
                difficulty=None,
                margin=roll.total,
                total=roll.total,
                critical=roll.critical,
                fumble=roll.fumble,
            )
        margin = roll.total - diff
        return RangedAttackResolution(
            hit=roll.total >= diff,
            difficulty=diff,
            margin=margin,
            total=roll.total,
            critical=roll.critical,
            fumble=roll.fumble,
        )

    def resolve_burst_fire(
        self,
        *,
        weapon_class: WeaponClass,
        distance_m: float,
        weapon_range_m: float,
        ref: int,
        skill: int,
        roll_1d10: int | None = None,
        critical_extra_roll_1d10: int | None = None,
        bullets_hit_roll_1d3: int | None = None,
        flat_modifier: int = 0,
    ) -> BurstFireResolution:
        """Rajada (Burst Fire): 3 tiros.

        Regra: +3 no acerto apenas em curto/médio alcance; se acertar, 1d3 balas atingem.
        """

        band = self.range_band(distance_m=distance_m, weapon_range_m=weapon_range_m)
        burst_mod = 0
        if band in ("point_blank", "near", "medium"):
            burst_mod = 3

        res = self.resolve_ranged_attack(
            weapon_class=weapon_class,
            distance_m=distance_m,
            weapon_range_m=weapon_range_m,
            ref=ref,
            skill=skill,
            roll_1d10=roll_1d10,
            critical_extra_roll_1d10=critical_extra_roll_1d10,
            flat_modifier=flat_modifier + burst_mod,
        )

        bullets_hit = 0
        if res.hit and res.difficulty is not None:
            if bullets_hit_roll_1d3 is None:
                bullets_hit = self.roll(1, 3)
            else:
                if not (1 <= bullets_hit_roll_1d3 <= 3):
                    raise ValueError("bullets_hit_roll_1d3 deve estar entre 1 e 3")
                bullets_hit = bullets_hit_roll_1d3

        return BurstFireResolution(
            hit=res.hit,
            difficulty=res.difficulty,
            total=res.total,
            margin=res.margin,
            bullets_fired=3,
            bullets_hit=bullets_hit,
            critical=res.critical,
            fumble=res.fumble,
        )

    def resolve_full_auto(
        self,
        *,
        weapon_class: WeaponClass,
        distance_m: float,
        weapon_range_m: float,
        ref: int,
        skill: int,
        bullets_fired: int,
        roll_1d10: int | None = None,
        critical_extra_roll_1d10: int | None = None,
        flat_modifier: int = 0,
    ) -> FullAutoResolution:
        """Fogo Automático (Full Auto).

        Modificador por 10 tiros:
        - Perto: +1 por 10 tiros
        - Longe: -1 por 10 tiros

        Cada ponto acima da dificuldade garante um acerto individual.
        Implementação: hits = max(0, (total - diff) + 1).
        """

        if bullets_fired <= 0:
            raise ValueError("bullets_fired deve ser >= 1")

        band = self.range_band(distance_m=distance_m, weapon_range_m=weapon_range_m)
        tens = bullets_fired // 10
        auto_mod = 0
        if band in ("point_blank", "near", "medium"):
            auto_mod = tens
        elif band in ("long", "extreme"):
            auto_mod = -tens

        res = self.resolve_ranged_attack(
            weapon_class=weapon_class,
            distance_m=distance_m,
            weapon_range_m=weapon_range_m,
            ref=ref,
            skill=skill,
            roll_1d10=roll_1d10,
            critical_extra_roll_1d10=critical_extra_roll_1d10,
            flat_modifier=flat_modifier + auto_mod,
        )

        hits = 0
        if res.difficulty is not None and res.total >= res.difficulty:
            hits = max(0, (res.total - res.difficulty) + 1)

        return FullAutoResolution(
            difficulty=res.difficulty,
            total=res.total,
            margin=res.margin,
            bullets_fired=bullets_fired,
            hits=hits,
            critical=res.critical,
            fumble=res.fumble,
        )

    def suppression_value(self, *, bullets_fired: int, zone_width_m: float) -> float:
        """Valor de supressão = tiros / largura da zona (m)."""

        if bullets_fired <= 0:
            raise ValueError("bullets_fired deve ser >= 1")
        if zone_width_m <= 0:
            raise ValueError("zone_width_m deve ser > 0")
        return bullets_fired / zone_width_m

    def resolve_suppression_entry(
        self,
        *,
        suppression_value: float,
        ref: int,
        athletics: int,
        roll_1d10: int | None = None,
        hits_roll_1d6: int | None = None,
    ) -> SuppressionResolution:
        """Quem entra na zona: 1d10 + REF + Atletismo contra valor de supressão.

        Se falhar, sofre 1d6 acertos.
        """

        if suppression_value < 0:
            raise ValueError("suppression_value deve ser >= 0")
        natural = self.roll(1, 10) if roll_1d10 is None else self._clamp_1d10(roll_1d10)
        total = natural + ref + athletics
        avoided = total >= suppression_value
        hits_taken = 0
        if not avoided:
            if hits_roll_1d6 is None:
                hits_taken = self.roll(1, 6)
            else:
                if not (1 <= hits_roll_1d6 <= 6):
                    raise ValueError("hits_roll_1d6 deve estar entre 1 e 6")
                hits_taken = hits_roll_1d6
        return SuppressionResolution(
            suppression_value=suppression_value,
            avoided=avoided,
            hits_taken=hits_taken,
        )

    def resolve_microwave_side_effect(
        self,
        *,
        roll_1d6: int | None = None,
        duration_roll_1d6: int | None = None,
        limb_roll_1d6: int | None = None,
        ten_d6_roll_total: int | None = None,
    ) -> MicrowaveSideEffectResolution:
        """Tabela de efeitos colaterais de microondas.

        O caller (UI) decide se aplica (ex.: alvo a <=1m da trajetória e ciberware exposto não blindado).

        Regras:
        1 - Ciberóticos desligados durante 1d6 turnos.
        2 - Pulso neural: REF reduzido em 1d6/2 (arredondando pra cima) até reparar.
        3 - Ciberáudio desligado durante 1d6 turnos.
        4 - Mau funcionamento de ciber-membro: inutilizado durante 10d6 turnos; 1d6 escolhe membro.
        5 - Colapso neural total: convulsões durante 1d6/3 (arredondando pra cima) turnos.
        6 - Nenhum efeito.
        """

        r = self.roll(1, 6) if roll_1d6 is None else int(roll_1d6)
        if not (1 <= r <= 6):
            raise ValueError("roll_1d6 deve estar entre 1 e 6")

        # Rolls auxiliares
        dur = self.roll(1, 6) if duration_roll_1d6 is None else int(duration_roll_1d6)
        if not (1 <= dur <= 6):
            raise ValueError("duration_roll_1d6 deve estar entre 1 e 6")

        limb_r = self.roll(1, 6) if limb_roll_1d6 is None else int(limb_roll_1d6)
        if not (1 <= limb_r <= 6):
            raise ValueError("limb_roll_1d6 deve estar entre 1 e 6")

        total_10d6 = self.roll(10, 6) if ten_d6_roll_total is None else int(ten_d6_roll_total)
        if total_10d6 < 10 or total_10d6 > 60:
            raise ValueError("ten_d6_roll_total deve estar entre 10 e 60")

        if r == 1:
            return MicrowaveSideEffectResolution(
                roll_1d6=r,
                effect="Ciberóticos desligados",
                duration_turns=dur,
            )

        if r == 2:
            # 1d6/2 arredondando pra cima.
            ref_pen = (dur + 1) // 2
            return MicrowaveSideEffectResolution(
                roll_1d6=r,
                effect="Pulso neural (penalidade de REF)",
                ref_penalty=ref_pen,
            )

        if r == 3:
            return MicrowaveSideEffectResolution(
                roll_1d6=r,
                effect="Ciberáudio desligado",
                duration_turns=dur,
            )

        if r == 4:
            # Mapeamento do livro: 1-2 BD, 3 PE, 4 PD, 5-6 BE.
            if limb_r in (1, 2):
                limb = "Braço Direito"
            elif limb_r == 3:
                limb = "Perna Esquerda"
            elif limb_r == 4:
                limb = "Perna Direita"
            else:
                limb = "Braço Esquerdo"
            return MicrowaveSideEffectResolution(
                roll_1d6=r,
                effect="Mau funcionamento de ciber-membro",
                duration_turns=total_10d6,
                limb=limb,
            )

        if r == 5:
            # 1d6/3 arredondando pra cima.
            turns = (dur + 2) // 3
            return MicrowaveSideEffectResolution(
                roll_1d6=r,
                effect="Colapso neural total",
                duration_turns=turns,
            )

        return MicrowaveSideEffectResolution(
            roll_1d6=r,
            effect="Nenhum efeito",
        )

    def compute_attack_modifier(
        self,
        inputs: AttackModifierInputs,
        *,
        attack_type: AttackType,
        range_band: RangeBand | None = None,
        weapon_accuracy: int = 0,
        aim_bonus: int = 0,
        snapshot_attack_modifier: int = 0,
    ) -> AttackModifierBreakdown:
        """Soma os modificadores de ataque (adicionar na jogada do atacante).

        Observações:
        - Aim (+1 por turno, máx 3) pode ser passado via aim_bonus (0..3).
        - Snapshot/Iaijutsu (-3 ataques no turno) pode ser passado via snapshot_attack_modifier.
        - Rajada (+3 perto/médio) já é aplicada em resolve_burst_fire(); não duplicar aqui.
        """

        parts: list[tuple[str, int]] = []

        def add(label: str, value: int, enabled: bool = True):
            if enabled and value != 0:
                parts.append((label, value))

        # Base: arma
        if weapon_accuracy:
            add("Precisão da arma", int(weapon_accuracy))

        # Estado (aim/snapshot)
        aim = max(0, min(3, int(aim_bonus)))
        if aim:
            add("Mirando", aim)
        if snapshot_attack_modifier:
            add("Snapshot/Iaijutsu", int(snapshot_attack_modifier))

        # Alvo
        add("Alvo imóvel", 4, inputs.target_immobile)
        add("Alvo silhuetado", 2, inputs.target_silhouetted)

        if inputs.target_dodging and attack_type == "melee":
            add("Alvo esquivando (melee)", -2)

        if inputs.target_moving:
            ref = int(inputs.target_ref)
            if ref > 14:
                add("Alvo em movimento (REF>14)", -5)
            elif ref > 12:
                add("Alvo em movimento (REF>12)", -4)
            elif ref > 10:
                add("Alvo em movimento (REF>10)", -3)

        # Situação
        add("Sacar rápido", -3, inputs.quick_draw)
        add("Emboscada", 5, inputs.ambush)
        add("Tiro mirando em parte específica", -4, inputs.called_shot)
        add("Ricochete/fogo indireto", -5, inputs.ricochet_or_indirect)
        add("Cegueira (luz/poeira)", -3, inputs.blinded_dust_light)
        add("Virando para encarar", -2, inputs.turning_to_face_target)
        add("Duas armas", -3, inputs.dual_wield)
        add("Disparando enquanto corre", -3, inputs.firing_while_running)
        add("Braço no quadril", -2, inputs.hip_firing)
        add("Torre no corpo", 2, inputs.body_turret_mount)
        add("Arma em veículo sem torre", -4, inputs.vehicle_mount_no_turret)

        # Tamanho do alvo
        add("Alvo grande", 4, inputs.target_large)
        add("Alvo pequeno", -4, inputs.target_small)
        add("Alvo minúsculo", -6, inputs.target_tiny)

        # Acessórios
        add("Mira laser", 1, inputs.laser_sight)
        add("Sistema de mira", 1, inputs.targeting_system)
        add("Arma inteligente", 2, inputs.smartgun)
        add("Visor inteligente", 2, inputs.smartgoggles)
        if inputs.telescopic_sight and range_band is not None:
            if range_band == "extreme":
                add("Mira telescópica (extremo)", 2)
            elif range_band == "medium":
                add("Mira telescópica (médio)", 1)

        total = sum(v for _, v in parts)
        return AttackModifierBreakdown(total=total, parts=parts)

    def resolve_ranged_attack_with_modifiers(
        self,
        *,
        weapon_class: WeaponClass,
        distance_m: float,
        weapon_range_m: float,
        ref: int,
        skill: int,
        modifier_inputs: AttackModifierInputs,
        weapon_accuracy: int = 0,
        aim_bonus: int = 0,
        snapshot_attack_modifier: int = 0,
        roll_1d10: int | None = None,
        critical_extra_roll_1d10: int | None = None,
    ) -> tuple[RangedAttackResolution, AttackModifierBreakdown, RangeBand | None]:
        band = self.range_band(distance_m=distance_m, weapon_range_m=weapon_range_m)
        breakdown = self.compute_attack_modifier(
            modifier_inputs,
            attack_type="ranged",
            range_band=band,
            weapon_accuracy=weapon_accuracy,
            aim_bonus=aim_bonus,
            snapshot_attack_modifier=snapshot_attack_modifier,
        )
        res = self.resolve_ranged_attack(
            weapon_class=weapon_class,
            distance_m=distance_m,
            weapon_range_m=weapon_range_m,
            ref=ref,
            skill=skill,
            roll_1d10=roll_1d10,
            critical_extra_roll_1d10=critical_extra_roll_1d10,
            flat_modifier=breakdown.total,
        )
        return res, breakdown, band

    def resolve_burst_fire_with_modifiers(
        self,
        *,
        weapon_class: WeaponClass,
        distance_m: float,
        weapon_range_m: float,
        ref: int,
        skill: int,
        modifier_inputs: AttackModifierInputs,
        weapon_accuracy: int = 0,
        aim_bonus: int = 0,
        snapshot_attack_modifier: int = 0,
        roll_1d10: int | None = None,
        critical_extra_roll_1d10: int | None = None,
        bullets_hit_roll_1d3: int | None = None,
    ) -> tuple[BurstFireResolution, AttackModifierBreakdown, RangeBand | None]:
        band = self.range_band(distance_m=distance_m, weapon_range_m=weapon_range_m)
        breakdown = self.compute_attack_modifier(
            modifier_inputs,
            attack_type="ranged",
            range_band=band,
            weapon_accuracy=weapon_accuracy,
            aim_bonus=aim_bonus,
            snapshot_attack_modifier=snapshot_attack_modifier,
        )
        res = self.resolve_burst_fire(
            weapon_class=weapon_class,
            distance_m=distance_m,
            weapon_range_m=weapon_range_m,
            ref=ref,
            skill=skill,
            roll_1d10=roll_1d10,
            critical_extra_roll_1d10=critical_extra_roll_1d10,
            bullets_hit_roll_1d3=bullets_hit_roll_1d3,
            flat_modifier=breakdown.total,
        )
        return res, breakdown, band

    def resolve_full_auto_with_modifiers(
        self,
        *,
        weapon_class: WeaponClass,
        distance_m: float,
        weapon_range_m: float,
        ref: int,
        skill: int,
        bullets_fired: int,
        modifier_inputs: AttackModifierInputs,
        weapon_accuracy: int = 0,
        aim_bonus: int = 0,
        snapshot_attack_modifier: int = 0,
        roll_1d10: int | None = None,
        critical_extra_roll_1d10: int | None = None,
    ) -> tuple[FullAutoResolution, AttackModifierBreakdown, RangeBand | None]:
        band = self.range_band(distance_m=distance_m, weapon_range_m=weapon_range_m)
        breakdown = self.compute_attack_modifier(
            modifier_inputs,
            attack_type="ranged",
            range_band=band,
            weapon_accuracy=weapon_accuracy,
            aim_bonus=aim_bonus,
            snapshot_attack_modifier=snapshot_attack_modifier,
        )
        res = self.resolve_full_auto(
            weapon_class=weapon_class,
            distance_m=distance_m,
            weapon_range_m=weapon_range_m,
            ref=ref,
            skill=skill,
            bullets_fired=bullets_fired,
            roll_1d10=roll_1d10,
            critical_extra_roll_1d10=critical_extra_roll_1d10,
            flat_modifier=breakdown.total,
        )
        return res, breakdown, band

    def roll_reliability_test(self, reliability_threshold: int, *, roll_1d10: int | None = None) -> tuple[int, bool]:
        """Teste de Confiabilidade para mau funcionamento em arma automática.

        Regra do usuário: MC=3 ou menos, C=5 ou menos, PC=8 ou menos.
        Interpretação: em falha crítica, rola-se 1d10; se <= threshold, ocorre o mau funcionamento.
        Retorna (rolagem, ocorreu_mau_funcionamento).
        """

        if reliability_threshold < 0 or reliability_threshold > 10:
            raise ValueError("reliability_threshold deve estar entre 0 e 10")
        r = self.roll(1, 10) if roll_1d10 is None else self._clamp_1d10(roll_1d10)
        return r, r <= reliability_threshold

    def resolve_fumble(
        self,
        *,
        weapon: WeaponAttributes,
        fumble_roll_1d10: int | None = None,
        reliability_roll_1d10: int | None = None,
        location_roll_1d10: int | None = None,
    ) -> FumbleResolution:
        """Tabela de Falhas (quando sai 1 natural no ataque).

        Regras fornecidas:
        - 1-4: Arma falha
        - 5: Arma cai
        - 6: A arma descarrega (teste de Confiabilidade para não-automáticas) ou acerta algo aleatório
        - 7: A arma trava (teste de Confiabilidade para não-automáticas) ou fica um turno colado no chão
        - 8: Você se fere (rola local)
        - 9-10: Você atira em algum companheiro

        Regra ajustada (pedido do usuário):
        - A falha crítica (fumble) só existe quando o dado natural do acerto = 1.
        - Se a arma for automática, primeiro faz teste de Confiabilidade (o "segundo dado"):
            - Se passar (rolagem > threshold): NÃO há falha/mau funcionamento (nenhum efeito da tabela).
            - Se falhar (rolagem <= threshold): aí sim rola-se a tabela de falhas abaixo.
        """

        reliability_roll: int | None = None
        reliability_success: bool | None = None
        if weapon.automatic:
            reliability_roll, malfunction = self.roll_reliability_test(
                weapon.reliability_threshold,
                roll_1d10=reliability_roll_1d10,
            )
            reliability_success = not malfunction
            if reliability_success:
                # Sem mau funcionamento: não rola a tabela.
                return FumbleResolution(0, "no_malfunction", reliability_roll, True, None, None)

        roll = self.roll(1, 10) if fumble_roll_1d10 is None else self._clamp_1d10(fumble_roll_1d10)

        if 1 <= roll <= 4:
            return FumbleResolution(roll, "weapon_failure", reliability_roll, reliability_success, None, None)
        if roll == 5:
            return FumbleResolution(roll, "weapon_drop", reliability_roll, reliability_success, None, None)

        if roll == 6:
            return FumbleResolution(roll, "weapon_unloads", reliability_roll, reliability_success, None, None)

        if roll == 7:
            return FumbleResolution(roll, "weapon_jam", reliability_roll, reliability_success, None, None)

        if roll == 8:
            # Reusa a tabela de localização (1d10) já existente.
            if location_roll_1d10 is None:
                loc, loc_roll = self.get_location()
            else:
                loc_roll = self._clamp_1d10(location_roll_1d10)
                # Força a mesma lógica do get_location, mas sem random.
                loc = None
                for r, name in self.LOCATIONS.items():
                    if r[0] <= loc_roll <= r[1]:
                        loc = name
                        break
                if loc is None:
                    loc = "Cabeça"
            return FumbleResolution(roll, "self_injury", reliability_roll, reliability_success, loc, loc_roll)

        # 9-10
        return FumbleResolution(roll, "friendly_fire", reliability_roll, reliability_success, None, None)

    def get_location(self):
        roll_val = random.randint(1, 10)
        for r, name in self.LOCATIONS.items():
            if r[0] <= roll_val <= r[1]:
                return name, roll_val
        return "Cabeça", roll_val

    def calculate_stacked_sp(self, layers):
        valid_layers = [sp for sp in layers if sp > 0]
        if not valid_layers:
            return 0
        
        if len(valid_layers) == 1:
            return valid_layers[0]

        def bonus_for_diff(diff: int) -> int:
            if diff <= 4: return 5
            if diff <= 8: return 4
            if diff <= 14: return 3
            if diff <= 20: return 2
            if diff <= 26: return 1
            return 0

        def combine_two(a: int, b: int) -> int:
            hi, lo = (a, b) if a >= b else (b, a)
            diff = hi - lo
            return hi + bonus_for_diff(diff)

        acc = combine_two(valid_layers[0], valid_layers[1])
        for sp in valid_layers[2:]:
            acc = combine_two(acc, sp)

        return acc
        
    def calculate_stun_mortal(self, total_damage):
        # Mantemos o nome por compatibilidade com o UI.
        # Agora retorna o status de ferimento no esquema de 10 níveis.
        if total_damage <= 0:
            return ""

        wound = self.format_wound_level(total_damage)
        if total_damage >= self.MAX_WOUND_DAMAGE:
            return f"FERIMENTO: {wound}\nMORTE"
        return f"FERIMENTO: {wound}"