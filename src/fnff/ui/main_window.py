import pathlib
import json

from PyQt6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSpinBox, QCheckBox, QPushButton, QTextEdit, QGridLayout, QGroupBox, QComboBox, QSplitter, QScrollArea, QSizePolicy, QListWidget, QListWidgetItem, QLineEdit, QAbstractItemView, QFileDialog, QMessageBox
from PyQt6.QtGui import QFont, QPainter, QColor, QPen
from PyQt6.QtCore import Qt, QTimer
from fnff.core.engine import FNFFEngine
from fnff.styles.palette import COLORS
from fnff.ui.dialogs.armor_editor import ArmorEditorDialog
from fnff.core.engine import WeaponProfile, AttackModifierInputs, WeaponAttributes, weapon_skill_name_for_class, MARTIAL_ARTS_BONUSES, martial_arts_bonus, CYBERWEAPON_SPECS
from fnff.ui.dialogs.weapon_editor import WeaponEditorDialog, load_weapons, save_weapons
from fnff.core.scene import Combatant, load_combatants, save_combatants
from fnff.core.json_fixtures import parse_scene_fixture_payload, ensure_weapons_store_file


class ScanlineOverlay(QWidget):
    def __init__(
        self,
        parent: QWidget,
        *,
        color_hex: str,
        spacing_px: int = 4,
        speed_px_per_tick: int = 1,
        tick_ms: int = 33,
        alpha: int = 22,
    ):
        super().__init__(parent)
        self._spacing_px = max(2, spacing_px)
        self._speed = max(1, speed_px_per_tick)
        self._offset = 0

        base = QColor(color_hex)
        base.setAlpha(max(0, min(255, alpha)))
        self._pen = QPen(base)
        self._pen.setWidth(1)

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(tick_ms)

    def _tick(self):
        self._offset = (self._offset + self._speed) % self._spacing_px
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setPen(self._pen)

        w = self.width()
        h = self.height()
        if w <= 0 or h <= 0:
            return

        start_y = -self._spacing_px + self._offset
        for y in range(start_y, h + self._spacing_px, self._spacing_px):
            painter.drawLine(0, y, w, y)


class CyberpunkCombatGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("FRIDAY NIGHT FIREFIGHT !")
        self.resize(1150, 800)
        self.setMinimumSize(860, 640)
        self.engine = FNFFEngine()
        self._clear_log_next_fire = False

        self._weapon_store_path = ensure_weapons_store_file()
        self._combatant_store_path = pathlib.Path.home() / ".local/share/fnff-combat-calc/combatants.json"
        self._weapons: list[WeaponProfile] = load_weapons(self._weapon_store_path)
        self._selected_weapon: WeaponProfile | None = None
        self._ammo_remaining_by_weapon_name: dict[str, int] = {}
        # Gasto de munição só acontece no "FUCK IT OFF"; o "ROLAR ACERTO" apenas prepara.
        self._pending_bullets_to_spend: int | None = None
        self._pending_resolution_kind: str | None = None

        self._combatants: list[Combatant] = load_combatants(self._combatant_store_path)
        if not self._combatant_store_path.exists():
            try:
                save_combatants(self._combatant_store_path, self._combatants)
            except Exception:
                pass
        self._selected_combatant_index: int | None = None
        self._active_target_combatant_index: int | None = None
        self._suppress_combatant_ui: bool = False
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        self.root_layout = QVBoxLayout(central_widget)
        self.root_layout.setContentsMargins(8, 8, 8, 8)
        self.root_layout.setSpacing(8)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.root_layout.addWidget(self.splitter, 1)

        self._scanlines = ScanlineOverlay(central_widget, color_hex=COLORS["neon-purple"], alpha=16)
        self._scanlines.setGeometry(central_widget.rect())
        self._scanlines.raise_()
        
        attacker = self.setup_attacker_panel()
        target = self.setup_target_panel()
        log = self.setup_log_panel()

        self.splitter.addWidget(self._wrap_scroll(attacker))
        self.splitter.addWidget(self._wrap_scroll(target))
        self.splitter.addWidget(log)

        self.splitter.setStretchFactor(0, 2)
        self.splitter.setStretchFactor(1, 2)
        self.splitter.setStretchFactor(2, 3)
        self.apply_styles()

        self._update_attack_button_lock()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cw = self.centralWidget()
        if cw is not None and hasattr(self, "_scanlines"):
            self._scanlines.setGeometry(cw.rect())
            self._scanlines.raise_()

        # Responsivo: empilha em telas estreitas.
        if hasattr(self, "splitter"):
            if self.width() < 1050:
                self.splitter.setOrientation(Qt.Orientation.Vertical)
            else:
                self.splitter.setOrientation(Qt.Orientation.Horizontal)

    def _wrap_scroll(self, widget: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(widget)
        scroll.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        return scroll
        

    def apply_styles(self):
        self.setStyleSheet(f"""
            QMainWindow {{ 
                background-color: {COLORS['bg']}; 
                color: {COLORS['text-primary']}; 
            }}
            QWidget {{ 
                background-color: {COLORS['bg']};
                color: {COLORS['text-primary']}; 
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; 
                font-size: 14px; 
            }}
            QGroupBox {{ 
                border: 1px solid {COLORS['border-primary']}; 
                margin-top: 20px; 
                font-weight: bold; 
                color: {COLORS['text-primary']}; 
                padding: 10px;
            }}
            QGroupBox::title {{ 
                subcontrol-origin: margin; 
                subcontrol-position: top center; 
                padding: 0 3px; 
                font-size: 16px; 
                font-weight: bold; 
            }}
            QLineEdit, QSpinBox, QComboBox, QListWidget {{ 
                background-color: {COLORS['bg-dark']}; 
                color: {COLORS['text-primary']}; 
                border: 1px solid {COLORS['border-primary']}; 
                padding: 5px; 
            }}
            QAbstractItemView {{
                background-color: {COLORS['bg-dark']};
                color: {COLORS['text-primary']};
                selection-background-color: {COLORS['neon-teal']};
                selection-color: {COLORS['bg']};
            }}
            QPushButton {{ 
                background-color: {COLORS['purple-transparent']}; 
                border: 2px solid {COLORS['neon-red']}; 
                color: {COLORS['text-primary']}; 
                padding: 10px; 
                font-weight: bold; 
            }}
            QPushButton:hover {{ 
                background-color: {COLORS['neon-purple']}; 
                color: {COLORS['neon-yellow']}; 
            }}
            QTextEdit {{ 
                background-color: {COLORS['bg']}; 
                color: {COLORS['text-primary']}; 
                border: 1px solid {COLORS['border-primary']}; 
                padding: 5px;
            }}
            QLabel {{ 
                color: {COLORS['text-secondary']}; 
                font-size: 14px; 
            }}
            QCheckBox {{ 
                color: {COLORS['text-primary']}; 
                font-size: 14px; 
                font-weight: 700;
            }}
            QCheckBox::indicator {{
                width: 16px;
                height: 16px;
                border: 2px solid {COLORS['neon-teal']};
                background-color: {COLORS['bg-dark']};
            }}
            QCheckBox::indicator:checked {{
                background-color: {COLORS['neon-teal']};
                border: 2px solid {COLORS['neon-pink']};
            }}

            QScrollArea, QScrollArea QWidget, QFrame {{
                background-color: {COLORS['bg']};
            }}

            QGroupBox#CoverGroup {{
                color: {COLORS['neon-teal']};
                border-color: {COLORS['border-teal']};
            }}

        """)

    def setup_attacker_panel(self) -> QWidget:
        group = QGroupBox("ATIRADOR")
        layout = QVBoxLayout()

        box_weapon = QGroupBox("ARMA")
        weapon_layout = QVBoxLayout()
        row = QHBoxLayout()
        row.addWidget(QLabel("Selecionar:"))
        self.combo_weapon = QComboBox()
        self.combo_weapon.currentIndexChanged.connect(self._weapon_selection_changed)
        row.addWidget(self.combo_weapon, 1)
        self.btn_weapons = QPushButton("ARSENAL")
        self.btn_weapons.setStyleSheet(f"""
            QPushButton {{
                padding: 6px;
                font-size: 11px;
                text-align: center;
                background-color: {COLORS['neon-red']};
            }}
        """)
        self.btn_weapons.clicked.connect(self.open_weapon_editor)
        row.addWidget(self.btn_weapons)
        weapon_layout.addLayout(row)
        box_weapon.setLayout(weapon_layout)
        layout.addWidget(box_weapon)

        box_to_hit = QGroupBox("ACERTO (1 TIRO)")
        to_hit_layout = QVBoxLayout()

        box_scene = QGroupBox("CENA (PESSOAS)")
        scene_layout = QVBoxLayout()

        row_scene_top = QHBoxLayout()
        row_scene_top.addWidget(QLabel("Em cena:"))
        self.list_combatants = QListWidget()
        self.list_combatants.setMaximumHeight(110)
        self.list_combatants.currentRowChanged.connect(self._combatant_selection_changed)
        row_scene_top.addWidget(self.list_combatants, 1)

        col_scene_btns = QVBoxLayout()
        self.btn_add_combatant = QPushButton("ADICIONAR")
        self.btn_add_combatant.clicked.connect(self._add_combatant)
        self.btn_remove_combatant = QPushButton("REMOVER")
        self.btn_remove_combatant.clicked.connect(self._remove_selected_combatant)
        self.btn_import_scene = QPushButton("CARREGAR JSON")
        self.btn_import_scene.clicked.connect(self._import_scene_fixture)
        col_scene_btns.addWidget(self.btn_add_combatant)
        col_scene_btns.addWidget(self.btn_remove_combatant)
        col_scene_btns.addWidget(self.btn_import_scene)
        col_scene_btns.addStretch(1)
        row_scene_top.addLayout(col_scene_btns)
        scene_layout.addLayout(row_scene_top)

        form = QGridLayout()
        r = 0
        form.addWidget(QLabel("Nome:"), r, 0)
        self.in_combatant_name = QLineEdit()
        self.in_combatant_name.textEdited.connect(self._combatant_edited)
        form.addWidget(self.in_combatant_name, r, 1, 1, 3)
        r += 1

        form.addWidget(QLabel("REF:"), r, 0)
        self.spin_combatant_ref = QSpinBox()
        self.spin_combatant_ref.setRange(0, 30)
        self.spin_combatant_ref.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_combatant_ref, r, 1)

        form.addWidget(QLabel("VC:"), r, 2)
        self.spin_combatant_vc = QSpinBox()
        self.spin_combatant_vc.setRange(0, 200)
        self.spin_combatant_vc.setValue(0)
        self.spin_combatant_vc.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_combatant_vc, r, 3)

        r += 1

        form.addWidget(QLabel("REF Atual (auto):"), r, 0)
        self.spin_combatant_ref_current = QSpinBox()
        self.spin_combatant_ref_current.setRange(0, 30)
        self.spin_combatant_ref_current.setEnabled(False)
        form.addWidget(self.spin_combatant_ref_current, r, 1)

        form.addWidget(QLabel("Noção de Combate:"), r, 2)
        self.spin_combatant_combat_sense = QSpinBox()
        self.spin_combatant_combat_sense.setRange(0, 30)
        self.spin_combatant_combat_sense.setValue(0)
        self.spin_combatant_combat_sense.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_combatant_combat_sense, r, 3)

        r += 1

        form.addWidget(QLabel("Armas Curtas:"), r, 0)
        self.spin_combatant_skill_handguns = QSpinBox()
        self.spin_combatant_skill_handguns.setRange(0, 30)
        self.spin_combatant_skill_handguns.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_combatant_skill_handguns, r, 1)

        form.addWidget(QLabel("Fuzil:"), r, 2)
        self.spin_combatant_skill_rifle = QSpinBox()
        self.spin_combatant_skill_rifle.setRange(0, 30)
        self.spin_combatant_skill_rifle.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_combatant_skill_rifle, r, 3)
        r += 1

        form.addWidget(QLabel("Arqueirismo:"), r, 0)
        self.spin_combatant_skill_archery = QSpinBox()
        self.spin_combatant_skill_archery.setRange(0, 30)
        self.spin_combatant_skill_archery.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_combatant_skill_archery, r, 1)

        form.addWidget(QLabel("Armas Pesadas:"), r, 2)
        self.spin_combatant_skill_heavy = QSpinBox()
        self.spin_combatant_skill_heavy.setRange(0, 30)
        self.spin_combatant_skill_heavy.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_combatant_skill_heavy, r, 3)
        r += 1

        form.addWidget(QLabel("Armas Brancas:"), r, 0)
        self.spin_combatant_skill_melee = QSpinBox()
        self.spin_combatant_skill_melee.setRange(0, 30)
        self.spin_combatant_skill_melee.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_combatant_skill_melee, r, 1)

        form.addWidget(QLabel("Esgrima:"), r, 2)
        self.spin_combatant_skill_fencing = QSpinBox()
        self.spin_combatant_skill_fencing.setRange(0, 30)
        self.spin_combatant_skill_fencing.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_combatant_skill_fencing, r, 3)
        r += 1

        form.addWidget(QLabel("Briga:"), r, 0)
        self.spin_combatant_skill_brawling = QSpinBox()
        self.spin_combatant_skill_brawling.setRange(0, 30)
        self.spin_combatant_skill_brawling.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_combatant_skill_brawling, r, 1)

        form.addWidget(QLabel("Arte Marcial:"), r, 2)
        self.combo_combatant_ma_style = QComboBox()
        self.combo_combatant_ma_style.addItem("(Nenhuma)", None)
        for style in sorted(MARTIAL_ARTS_BONUSES.keys()):
            self.combo_combatant_ma_style.addItem(style, style)
        self.combo_combatant_ma_style.currentIndexChanged.connect(self._combatant_edited)
        form.addWidget(self.combo_combatant_ma_style, r, 3)
        r += 1

        form.addWidget(QLabel("Perícia (AM):"), r, 0)
        self.spin_combatant_ma_skill = QSpinBox()
        self.spin_combatant_ma_skill.setRange(0, 30)
        self.spin_combatant_ma_skill.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_combatant_ma_skill, r, 1)
        r += 1

        form.addWidget(QLabel("Arma:"), r, 0)
        self.combo_combatant_weapon = QComboBox()
        self.combo_combatant_weapon.currentIndexChanged.connect(self._combatant_edited)
        form.addWidget(self.combo_combatant_weapon, r, 1, 1, 3)
        r += 1

        form.addWidget(QLabel("VIT:"), r, 0)
        self.spin_combatant_vit = QSpinBox()
        # Regra: VIT = TCO (não é editável).
        self.spin_combatant_vit.setRange(2, 20)
        self.spin_combatant_vit.setEnabled(False)
        form.addWidget(self.spin_combatant_vit, r, 1)

        form.addWidget(QLabel("TCO:"), r, 2)
        self.spin_combatant_tco = QSpinBox()
        self.spin_combatant_tco.setRange(2, 20)
        self.spin_combatant_tco.setValue(5)
        self.spin_combatant_tco.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_combatant_tco, r, 3)
        r += 1

        form.addWidget(QLabel("MTC (auto):"), r, 0)
        self.spin_combatant_mtc = QSpinBox()
        self.spin_combatant_mtc.setRange(-2, 5)
        self.spin_combatant_mtc.setEnabled(False)
        self.spin_combatant_mtc.setValue(self.engine.calculate_mtc_from_tco(self.spin_combatant_tco.value()))
        form.addWidget(self.spin_combatant_mtc, r, 1)

        form.addWidget(QLabel("Bônus TCO:"), r, 2)
        self.spin_combatant_tco_bonus = QSpinBox()
        self.spin_combatant_tco_bonus.setRange(-5, 10)
        self.spin_combatant_tco_bonus.setValue(0)
        self.spin_combatant_tco_bonus.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_combatant_tco_bonus, r, 3)

        def _update_combatant_vit_mtc_from_tco() -> None:
            # VIT acompanha TCO efetivo e penalidade por dano.
            damage = int(self.spin_combatant_damage.value()) if hasattr(self, "spin_combatant_damage") else 0
            tco = int(self.spin_combatant_tco.value())
            tco_bonus = int(self.spin_combatant_tco_bonus.value())
            try:
                self.spin_combatant_vit.blockSignals(True)
                self.spin_combatant_vit.setValue(
                    int(
                        self.engine.effective_resistance_vit(
                            tco,
                            total_damage=damage,
                            tco_bonus=tco_bonus,
                        )
                    )
                )
            finally:
                self.spin_combatant_vit.blockSignals(False)
            effective_tco = tco + tco_bonus
            self.spin_combatant_mtc.setValue(int(self.engine.calculate_mtc_from_tco(effective_tco)))

        self.spin_combatant_tco.valueChanged.connect(_update_combatant_vit_mtc_from_tco)
        self.spin_combatant_tco_bonus.valueChanged.connect(_update_combatant_vit_mtc_from_tco)
        _update_combatant_vit_mtc_from_tco()
        r += 1

        form.addWidget(QLabel("Imune a Atordoamento:"), r, 0)
        self.check_combatant_stun_immune = QCheckBox("Sim")
        self.check_combatant_stun_immune.toggled.connect(self._combatant_edited)
        form.addWidget(self.check_combatant_stun_immune, r, 1)

        form.addWidget(QLabel("Imune a Veneno:"), r, 2)
        self.check_combatant_poison_immune = QCheckBox("Sim")
        self.check_combatant_poison_immune.toggled.connect(self._combatant_edited)
        form.addWidget(self.check_combatant_poison_immune, r, 3)
        r += 1

        form.addWidget(QLabel("Dano acumulado:"), r, 0)
        self.spin_combatant_damage = QSpinBox()
        self.spin_combatant_damage.setRange(0, 200)
        self.spin_combatant_damage.valueChanged.connect(self._combatant_edited)
        self.spin_combatant_damage.valueChanged.connect(_update_combatant_vit_mtc_from_tco)
        form.addWidget(self.spin_combatant_damage, r, 1)
        r += 1

        form.addWidget(QLabel("SP Cabeça:"), r, 0)
        self.spin_sp_head = QSpinBox(); self.spin_sp_head.setRange(0, 50)
        self.spin_sp_head.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_sp_head, r, 1)
        form.addWidget(QLabel("SP Torso:"), r, 2)
        self.spin_sp_torso = QSpinBox(); self.spin_sp_torso.setRange(0, 50)
        self.spin_sp_torso.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_sp_torso, r, 3)
        r += 1

        form.addWidget(QLabel("SP Braço D:"), r, 0)
        self.spin_sp_arm_r = QSpinBox(); self.spin_sp_arm_r.setRange(0, 50)
        self.spin_sp_arm_r.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_sp_arm_r, r, 1)
        form.addWidget(QLabel("SP Braço E:"), r, 2)
        self.spin_sp_arm_l = QSpinBox(); self.spin_sp_arm_l.setRange(0, 50)
        self.spin_sp_arm_l.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_sp_arm_l, r, 3)
        r += 1

        form.addWidget(QLabel("SP Perna D:"), r, 0)
        self.spin_sp_leg_r = QSpinBox(); self.spin_sp_leg_r.setRange(0, 50)
        self.spin_sp_leg_r.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_sp_leg_r, r, 1)
        form.addWidget(QLabel("SP Perna E:"), r, 2)
        self.spin_sp_leg_l = QSpinBox(); self.spin_sp_leg_l.setRange(0, 50)
        self.spin_sp_leg_l.valueChanged.connect(self._combatant_edited)
        form.addWidget(self.spin_sp_leg_l, r, 3)
        r += 1

        scene_layout.addLayout(form)

        row_apply = QHBoxLayout()
        self.btn_use_as_attacker = QPushButton("USAR COMO ATACANTE")
        self.btn_use_as_attacker.clicked.connect(self._apply_selected_as_attacker)
        self.btn_use_as_target = QPushButton("USAR COMO ALVO")
        self.btn_use_as_target.clicked.connect(self._apply_selected_as_target)
        row_apply.addWidget(self.btn_use_as_attacker)
        row_apply.addWidget(self.btn_use_as_target)
        row_apply.addStretch(1)
        scene_layout.addLayout(row_apply)

        box_scene.setLayout(scene_layout)
        layout.addWidget(box_scene)

        self.spin_attacker_ref = self.create_spin("REF do Atirador:", 2, 20, 2)
        self.spin_attacker_skill = self.create_spin("Perícia (Arma):", 0, 20, 0)
        self.spin_distance_m = self.create_spin("Distância (m):", 0, 1000, 0)
        self.spin_weapon_range_m = self.create_spin("Alcance da Arma (m):", 1, 2000, 0)
        self.spin_aim_bonus = self.create_spin("Mira acumulada (+0..+3):", 0, 3, 0)

        row_class = QHBoxLayout()
        row_class.addWidget(QLabel("Classe:"))
        self.combo_weapon_class = QComboBox()
        self.combo_weapon_class.addItem("P (Pistolas)", "P")
        self.combo_weapon_class.addItem("SMG (Submetralhadoras)", "SMG")
        self.combo_weapon_class.addItem("SG (Espingardas)", "SG")
        self.combo_weapon_class.addItem("FUZ (Fuzis)", "FUZ")
        self.combo_weapon_class.addItem("ArPes (Pesadas)", "ArPes")
        self.combo_weapon_class.addItem("ArExo (Exóticas)", "ArExo")
        self.combo_weapon_class.addItem("ArBra (Brancas)", "ArBra")
        row_class.addWidget(self.combo_weapon_class, 1)
        self.lbl_weapon_info = QLabel("(Manual)")
        row_class.addWidget(self.lbl_weapon_info)

        row_band = QHBoxLayout()
        self.lbl_range_band = QLabel("Faixa: -")
        self.lbl_dv = QLabel("DV: -")
        row_band.addWidget(self.lbl_range_band)
        row_band.addStretch(1)
        row_band.addWidget(self.lbl_dv)

        row_mode = QHBoxLayout()
        row_mode.addWidget(QLabel("Modo:"))
        self.combo_fire_mode = QComboBox()
        # Itens são (re)carregados em _refresh_fire_modes() conforme a arma.
        self.combo_fire_mode.currentIndexChanged.connect(self._update_to_hit_readouts)
        row_mode.addWidget(self.combo_fire_mode, 1)

        row_aim = QHBoxLayout()
        row_aim.addWidget(QLabel("Mira em:"))
        self.combo_aim_location = QComboBox()
        for loc in ("Cabeça", "Torso", "Braço Direito", "Braço Esquerdo", "Perna Direita", "Perna Esquerda"):
            self.combo_aim_location.addItem(loc, loc)
        self.combo_aim_location.setEnabled(False)
        row_aim.addWidget(self.combo_aim_location, 1)

        row_auto = QHBoxLayout()
        self.lbl_bullets_label = QLabel("Tiros:")
        row_auto.addWidget(self.lbl_bullets_label)
        self.spin_full_auto_bullets = QSpinBox()
        self.spin_full_auto_bullets.setRange(1, 200)
        self.spin_full_auto_bullets.setSingleStep(10)
        self.spin_full_auto_bullets.setValue(10)
        self.spin_full_auto_bullets.valueChanged.connect(self._update_to_hit_readouts)
        row_auto.addWidget(self.spin_full_auto_bullets)
        row_auto.addStretch(1)

        self.box_full_auto_targets = QGroupBox("Alvos (Full Auto)")
        targets_layout = QVBoxLayout()
        self.list_full_auto_targets = QListWidget()
        self.list_full_auto_targets.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        self.list_full_auto_targets.setMaximumHeight(90)
        self.list_full_auto_targets.itemSelectionChanged.connect(self._update_to_hit_readouts)
        targets_layout.addWidget(self.list_full_auto_targets)
        self.box_full_auto_targets.setLayout(targets_layout)
        self.box_full_auto_targets.setVisible(False)

        row_supp = QHBoxLayout()
        row_supp.addWidget(QLabel("Zona (largura m):"))
        self.spin_suppression_width_m = QSpinBox()
        # Regra: largura mínima 2m.
        self.spin_suppression_width_m.setRange(2, 50)
        self.spin_suppression_width_m.setValue(2)
        self.spin_suppression_width_m.valueChanged.connect(self._update_to_hit_readouts)
        row_supp.addWidget(self.spin_suppression_width_m)
        row_supp.addStretch(1)
        self.lbl_security_number = QLabel("Segurança: -")
        row_supp.addWidget(self.lbl_security_number)

        row_ammo = QHBoxLayout()
        self.lbl_ammo = QLabel("Munição: -")
        self.btn_reload = QPushButton("RECARREGAR")
        self.btn_reload.clicked.connect(self._reload_selected_weapon)
        row_ammo.addWidget(self.lbl_ammo)
        row_ammo.addStretch(1)
        row_ammo.addWidget(self.btn_reload)

        row_special = QHBoxLayout()
        self.lbl_special = QLabel("Especial: -")
        row_special.addWidget(self.lbl_special)
        row_special.addStretch(1)

        self.lbl_laser_dice = QLabel("Laser (dados no disparo):")
        self.spin_laser_shot_dice = QSpinBox()
        self.spin_laser_shot_dice.setRange(1, 5)
        self.spin_laser_shot_dice.setValue(1)
        self.spin_laser_shot_dice.valueChanged.connect(self._update_to_hit_readouts)
        row_special.addWidget(self.lbl_laser_dice)
        row_special.addWidget(self.spin_laser_shot_dice)

        self.check_mw_near_path = QCheckBox("Alvo <= 1m da trajetória")
        self.check_mw_near_path.toggled.connect(self._update_to_hit_readouts)
        row_special.addWidget(self.check_mw_near_path)
        self.check_mw_armored = QCheckBox("Ciberware exposto blindado")
        self.check_mw_armored.toggled.connect(self._update_to_hit_readouts)
        row_special.addWidget(self.check_mw_armored)

        self.check_snapshot = QCheckBox("Snapshot/Iaijutsu (-3 no ataque; sem mira)")
        self.check_snapshot.toggled.connect(self._snapshot_toggled)

        mods_box = QGroupBox("Modificadores")
        mods_grid = QGridLayout()
        self._mod_checks: dict[str, QCheckBox] = {}

        def add_mod(field: str, label: str, row: int, col: int):
            cb = QCheckBox(label)
            cb.toggled.connect(self._update_to_hit_readouts)
            mods_grid.addWidget(cb, row, col)
            self._mod_checks[field] = cb

        # Coluna 0
        add_mod("target_immobile", "Alvo imóvel (+4)", 0, 0)
        add_mod("target_dodging", "Alvo esquivando (melee -2)", 1, 0)
        add_mod("target_moving", "Alvo em movimento (penal. por REF)", 2, 0)
        add_mod("target_silhouetted", "Alvo silhuetado (+2)", 3, 0)
        add_mod("ambush", "Emboscada (+5)", 4, 0)
        add_mod("quick_draw", "Sacar rápido (-3)", 5, 0)
        add_mod("called_shot", "Parte específica (-4)", 6, 0)
        self._mod_checks["called_shot"].toggled.connect(self._called_shot_toggled)

        # Coluna 1
        add_mod("laser_sight", "Mira laser (+1)", 0, 1)
        add_mod("targeting_system", "Sistema de mira (+1)", 1, 1)
        add_mod("smartgun", "Arma inteligente (+2)", 2, 1)
        add_mod("smartgoggles", "Visor inteligente (+2)", 3, 1)
        add_mod("telescopic_sight", "Mira telescópica (+1/+2)", 4, 1)
        add_mod("blinded_dust_light", "Cegueira/poeira (-3)", 5, 1)
        add_mod("ricochet_or_indirect", "Ricochete/indireto (-5)", 6, 1)

        # Coluna 2
        add_mod("dual_wield", "Duas armas (-3)", 0, 2)
        add_mod("turning_to_face_target", "Virando p/ encarar (-2)", 1, 2)
        add_mod("firing_while_running", "Atirando correndo (-3)", 2, 2)
        add_mod("hip_firing", "Braço no quadril (-2)", 3, 2)
        add_mod("body_turret_mount", "Torre no corpo (+2)", 4, 2)
        add_mod("vehicle_mount_no_turret", "Veículo sem torre (-4)", 5, 2)

        # Tamanho do alvo (coluna 3)
        add_mod("target_large", "Alvo grande (+4)", 0, 3)
        add_mod("target_small", "Alvo pequeno (-4)", 1, 3)
        add_mod("target_tiny", "Alvo minúsculo (-6)", 2, 3)

        row_ref = QHBoxLayout()
        row_ref.addWidget(QLabel("REF do alvo (movimento):"))
        self.spin_target_ref = QSpinBox()
        self.spin_target_ref.setRange(0, 30)
        self.spin_target_ref.setValue(10)
        self.spin_target_ref.valueChanged.connect(self._update_to_hit_readouts)
        row_ref.addWidget(self.spin_target_ref)
        row_ref.addWidget(QLabel("Atletismo:"))
        self.spin_target_athletics = QSpinBox()
        self.spin_target_athletics.setRange(0, 30)
        self.spin_target_athletics.setValue(4)
        self.spin_target_athletics.valueChanged.connect(self._update_to_hit_readouts)
        row_ref.addWidget(self.spin_target_athletics)
        row_ref.addStretch(1)

        mods_box.setLayout(mods_grid)

        self.lbl_mod_total = QLabel("Mod total: 0")
        self.lbl_mod_total.setStyleSheet(f"color: {COLORS['neon-teal']}; font-weight: bold;")

        self.btn_roll_to_hit = QPushButton("ROLAR ACERTO")
        self.btn_roll_to_hit.clicked.connect(self.roll_to_hit)

        # Atualiza DV/faixa quando inputs mudam
        for spin_layout in (
            self.spin_attacker_ref,
            self.spin_attacker_skill,
            self.spin_distance_m,
            self.spin_weapon_range_m,
            self.spin_aim_bonus,
        ):
            self._spin_widget(spin_layout).valueChanged.connect(self._update_to_hit_readouts)
        self.combo_weapon_class.currentIndexChanged.connect(self._update_to_hit_readouts)

        to_hit_layout.addLayout(self.spin_attacker_ref)
        to_hit_layout.addLayout(self.spin_attacker_skill)
        to_hit_layout.addLayout(self.spin_distance_m)
        to_hit_layout.addLayout(self.spin_weapon_range_m)
        to_hit_layout.addLayout(self.spin_aim_bonus)
        to_hit_layout.addLayout(row_class)
        to_hit_layout.addLayout(row_band)
        to_hit_layout.addLayout(row_mode)
        to_hit_layout.addLayout(row_aim)
        to_hit_layout.addLayout(row_auto)
        to_hit_layout.addWidget(self.box_full_auto_targets)
        to_hit_layout.addLayout(row_supp)
        to_hit_layout.addLayout(row_ammo)
        to_hit_layout.addLayout(row_special)
        to_hit_layout.addWidget(self.check_snapshot)
        to_hit_layout.addWidget(mods_box)
        to_hit_layout.addLayout(row_ref)
        to_hit_layout.addWidget(self.lbl_mod_total)
        to_hit_layout.addWidget(self.btn_roll_to_hit)

        box_to_hit.setLayout(to_hit_layout)
        layout.addWidget(box_to_hit)

        box_melee = QGroupBox("MELEE (TESTE OPOSTO)")
        melee_layout = QVBoxLayout()

        self.spin_melee_attacker_skill = self.create_spin("Perícia (Melee):", 0, 20, 6)
        self.spin_melee_attacker_tco = self.create_spin("TCO (Atacante):", 2, 20, 5)
        self.spin_melee_def_ref = self.create_spin("REF do Defensor:", 1, 20, 8)
        self.spin_melee_def_skill = self.create_spin("Perícia Defensiva:", 0, 20, 6)
        melee_layout.addLayout(self.spin_melee_attacker_skill)
        melee_layout.addLayout(self.spin_melee_attacker_tco)
        melee_layout.addLayout(self.spin_melee_def_ref)
        melee_layout.addLayout(self.spin_melee_def_skill)

        row_ma = QHBoxLayout()
        row_ma.addWidget(QLabel("Estilo (Atacante):"))
        self.combo_melee_attacker_style = QComboBox()
        self.combo_melee_attacker_style.addItem("(Briga)", None)
        for style in sorted(MARTIAL_ARTS_BONUSES.keys()):
            self.combo_melee_attacker_style.addItem(style, style)
        row_ma.addWidget(self.combo_melee_attacker_style, 1)
        melee_layout.addLayout(row_ma)

        row_ma_def = QHBoxLayout()
        row_ma_def.addWidget(QLabel("Estilo (Defensor):"))
        self.combo_melee_defender_style = QComboBox()
        self.combo_melee_defender_style.addItem("(Nenhum)", None)
        for style in sorted(MARTIAL_ARTS_BONUSES.keys()):
            self.combo_melee_defender_style.addItem(style, style)
        row_ma_def.addWidget(self.combo_melee_defender_style, 1)
        melee_layout.addLayout(row_ma_def)

        row_maneuver = QHBoxLayout()
        row_maneuver.addWidget(QLabel("Manobra:"))
        self.combo_melee_maneuver = QComboBox()
        self.combo_melee_maneuver.addItem("Soco", "punch")
        self.combo_melee_maneuver.addItem("Chute", "kick")
        self.combo_melee_maneuver.addItem("Imobilização (Grapple)", "grapple")
        self.combo_melee_maneuver.addItem("Arremesso (Throw)", "throw")
        row_maneuver.addWidget(self.combo_melee_maneuver, 1)
        melee_layout.addLayout(row_maneuver)

        row_limb = QHBoxLayout()
        row_limb.addWidget(QLabel("Membro:"))
        self.combo_melee_limb = QComboBox()
        self.combo_melee_limb.addItem("Carne", "meat")
        self.combo_melee_limb.addItem("Cromo", "chrome")
        row_limb.addWidget(self.combo_melee_limb, 1)
        melee_layout.addLayout(row_limb)

        row_cyber = QHBoxLayout()
        row_cyber.addWidget(QLabel("Ciberarma:"))
        self.combo_melee_cyberweapon = QComboBox()
        self.combo_melee_cyberweapon.addItem("(Nenhuma)", None)
        for name in sorted(CYBERWEAPON_SPECS.keys()):
            self.combo_melee_cyberweapon.addItem(name, name)
        row_cyber.addWidget(self.combo_melee_cyberweapon, 1)
        melee_layout.addLayout(row_cyber)

        self.check_melee_def_dodge = QCheckBox("Defensor usando Esquiva (Dodge -2 no ataque)")
        self.check_melee_def_parry = QCheckBox("Defensor usando Aparar (Parry +1 defesa)")
        self.check_melee_grappled = QCheckBox("Defensor já está imobilizado (Grapple ativo)")
        melee_layout.addWidget(self.check_melee_def_dodge)
        melee_layout.addWidget(self.check_melee_def_parry)
        melee_layout.addWidget(self.check_melee_grappled)

        self.btn_roll_melee = QPushButton("ROLAR MELEE")
        self.btn_roll_melee.clicked.connect(self.roll_melee)
        melee_layout.addWidget(self.btn_roll_melee)

        box_melee.setLayout(melee_layout)
        layout.addWidget(box_melee)


        self.spin_hits = self.create_spin("Nº de Acertos:", 0, 100, 0)
        self.spin_dice_qty = self.create_spin("Dados (Qtd):", 1, 10, 1)
        # Default d6, mas permite valores menores que 6.
        self.spin_dice_sides = self.create_spin("Lados do Dado:", 2, 20, 6)
        self.spin_dmg_mod = self.create_spin("Modificador Dano (+):", 0, 50, 0)
        
        self.check_ap = QCheckBox("Munição AP (Perfurante)")
        self.check_pb = QCheckBox("Queima-Roupa (Dano Máx)")
        
        layout.addLayout(self.spin_hits)
        layout.addLayout(self.spin_dice_qty)
        layout.addLayout(self.spin_dice_sides)
        layout.addLayout(self.spin_dmg_mod)
        layout.addWidget(self.check_ap)
        layout.addWidget(self.check_pb)
        
        self.btn_fire = QPushButton("FUCK IT OFF !")
        self.btn_fire.clicked.connect(self.run_combat)
        layout.addWidget(self.btn_fire)
        
        layout.addStretch()
        group.setLayout(layout)
        group.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)

        self._refresh_weapon_combo()
        self._refresh_fire_modes()
        self._refresh_combatant_weapon_combo()
        self._refresh_combatant_list()
        self._update_to_hit_readouts()

        return group

    def _refresh_combatant_weapon_combo(self) -> None:
        if not hasattr(self, "combo_combatant_weapon"):
            return
        self.combo_combatant_weapon.blockSignals(True)
        self.combo_combatant_weapon.clear()
        self.combo_combatant_weapon.addItem("(Nenhuma)", None)
        for w in sorted(self._weapons, key=lambda x: x.name.lower()):
            self.combo_combatant_weapon.addItem(w.name, w.name)
        self.combo_combatant_weapon.blockSignals(False)

    def _refresh_combatant_list(self) -> None:
        if not hasattr(self, "list_combatants"):
            return
        self._suppress_combatant_ui = True
        try:
            self.list_combatants.clear()
            for c in self._combatants:
                self.list_combatants.addItem(QListWidgetItem(c.name))
            if self._combatants:
                idx = 0 if self._selected_combatant_index is None else max(0, min(len(self._combatants) - 1, self._selected_combatant_index))
                self.list_combatants.setCurrentRow(idx)
                # Importante: como estamos suprimindo sinais durante o refresh,
                # também atualizamos o índice/forma manualmente.
                self._selected_combatant_index = idx
                self._populate_combatant_form(self._combatants[idx])
            else:
                self._selected_combatant_index = None
                self._populate_combatant_form(None)

            # Mantém lista de alvos do Full Auto em sincronia.
            try:
                self._refresh_full_auto_target_list()
            except Exception:
                pass
        finally:
            self._suppress_combatant_ui = False

    def _combatant_selection_changed(self, row: int) -> None:
        if self._suppress_combatant_ui:
            return
        if row < 0 or row >= len(self._combatants):
            self._selected_combatant_index = None
            self._populate_combatant_form(None)
            return
        self._selected_combatant_index = row
        self._populate_combatant_form(self._combatants[row])

    def _populate_combatant_form(self, combatant: Combatant | None) -> None:
        if not hasattr(self, "in_combatant_name"):
            return
        self._suppress_combatant_ui = True
        try:
            # Pedido do usuário: permitir preencher valores na CENA antes de adicionar.
            # Então, quando não há ninguém selecionado, os inputs ficam habilitados
            # (mas botões de ação/remover ficam desabilitados).
            inputs_enabled = True
            actions_enabled = combatant is not None

            for w in (
                self.in_combatant_name,
                self.spin_combatant_ref,
                self.spin_combatant_vc,
                self.spin_combatant_ref_current,
                self.spin_combatant_combat_sense,
                self.spin_combatant_skill_handguns,
                self.spin_combatant_skill_rifle,
                self.spin_combatant_skill_archery,
                self.spin_combatant_skill_heavy,
                self.spin_combatant_skill_melee,
                self.spin_combatant_skill_fencing,
                self.spin_combatant_skill_brawling,
                self.combo_combatant_ma_style,
                self.spin_combatant_ma_skill,
                self.combo_combatant_weapon,
                self.spin_combatant_vit,
                self.spin_combatant_tco,
                self.spin_combatant_mtc,
                self.spin_combatant_tco_bonus,
                self.check_combatant_stun_immune,
                self.check_combatant_poison_immune,
                self.spin_combatant_damage,
                self.spin_sp_head,
                self.spin_sp_torso,
                self.spin_sp_arm_r,
                self.spin_sp_arm_l,
                self.spin_sp_leg_r,
                self.spin_sp_leg_l,
            ):
                w.setEnabled(inputs_enabled)

            for w in (
                self.btn_remove_combatant,
                self.btn_use_as_attacker,
                self.btn_use_as_target,
            ):
                w.setEnabled(actions_enabled)

            if combatant is None:
                self.in_combatant_name.setText("")
                self.spin_combatant_ref.setValue(0)
                self.spin_combatant_vc.setValue(0)
                self.spin_combatant_ref_current.setValue(0)
                self.spin_combatant_combat_sense.setValue(0)
                self.spin_combatant_skill_handguns.setValue(0)
                self.spin_combatant_skill_rifle.setValue(0)
                self.spin_combatant_skill_archery.setValue(0)
                self.spin_combatant_skill_heavy.setValue(0)
                self.spin_combatant_skill_melee.setValue(0)
                self.spin_combatant_skill_fencing.setValue(0)
                self.spin_combatant_skill_brawling.setValue(0)
                self.combo_combatant_ma_style.setCurrentIndex(0)
                self.spin_combatant_ma_skill.setValue(0)
                self.combo_combatant_weapon.setCurrentIndex(0)
                self.spin_combatant_vit.setValue(0)
                self.spin_combatant_tco.setValue(5)
                self.spin_combatant_tco_bonus.setValue(0)
                self.spin_combatant_mtc.setValue(int(self.engine.calculate_mtc_from_tco(5)))
                self.check_combatant_stun_immune.setChecked(False)
                self.check_combatant_poison_immune.setChecked(False)
                self.spin_combatant_damage.setValue(0)
                self.spin_sp_head.setValue(0)
                self.spin_sp_torso.setValue(0)
                self.spin_sp_arm_r.setValue(0)
                self.spin_sp_arm_l.setValue(0)
                self.spin_sp_leg_r.setValue(0)
                self.spin_sp_leg_l.setValue(0)
                return

            self.in_combatant_name.setText(combatant.name)
            self.spin_combatant_ref.setValue(int(combatant.ref))
            self.spin_combatant_vc.setValue(int(getattr(combatant, "vc_total", 0)))
            self.spin_combatant_ref_current.setValue(int(self._combatant_effective_ref_current(combatant)))
            self.spin_combatant_combat_sense.setValue(int(getattr(combatant, "combat_sense", 0)))
            self.spin_combatant_skill_handguns.setValue(int(getattr(combatant, "skill_handguns", 0)))
            self.spin_combatant_skill_rifle.setValue(int(getattr(combatant, "skill_rifle", 0)))
            self.spin_combatant_skill_archery.setValue(int(getattr(combatant, "skill_archery", 0)))
            self.spin_combatant_skill_heavy.setValue(int(getattr(combatant, "skill_heavy", 0)))

            style = getattr(combatant, "martial_arts_style", None)
            self.combo_combatant_ma_style.setCurrentIndex(0)
            if style:
                for i in range(self.combo_combatant_ma_style.count()):
                    if self.combo_combatant_ma_style.itemData(i) == style:
                        self.combo_combatant_ma_style.setCurrentIndex(i)
                        break
            self.spin_combatant_ma_skill.setValue(int(getattr(combatant, "martial_arts_skill", 0)))
            self.spin_combatant_vit.setValue(int(combatant.vit))
            self.spin_combatant_tco.setValue(int(getattr(combatant, "tco", 5)))
            self.spin_combatant_tco_bonus.setValue(int(getattr(combatant, "tco_bonus", 0)))
            self.spin_combatant_mtc.setValue(int(combatant.effective_mtc()))
            self.check_combatant_stun_immune.setChecked(bool(getattr(combatant, "stun_immune", False)))
            self.check_combatant_poison_immune.setChecked(bool(getattr(combatant, "poison_immune", False)))
            self.spin_combatant_damage.setValue(int(combatant.damage_accumulated))
            sp = combatant.normalized_sp(
                locations=["Cabeça", "Torso", "Braço Direito", "Braço Esquerdo", "Perna Direita", "Perna Esquerda"],
            )
            self.spin_sp_head.setValue(int(sp.get("Cabeça", 0)))
            self.spin_sp_torso.setValue(int(sp.get("Torso", 0)))
            self.spin_sp_arm_r.setValue(int(sp.get("Braço Direito", 0)))
            self.spin_sp_arm_l.setValue(int(sp.get("Braço Esquerdo", 0)))
            self.spin_sp_leg_r.setValue(int(sp.get("Perna Direita", 0)))
            self.spin_sp_leg_l.setValue(int(sp.get("Perna Esquerda", 0)))

            # arma
            target_weapon = combatant.weapon_name
            self.combo_combatant_weapon.setCurrentIndex(0)
            if target_weapon:
                for i in range(self.combo_combatant_weapon.count()):
                    if self.combo_combatant_weapon.itemData(i) == target_weapon:
                        self.combo_combatant_weapon.setCurrentIndex(i)
                        break
        finally:
            self._suppress_combatant_ui = False

    def _selected_combatant(self) -> Combatant | None:
        if self._selected_combatant_index is None:
            return None
        if not (0 <= self._selected_combatant_index < len(self._combatants)):
            return None
        return self._combatants[self._selected_combatant_index]

    def _combatant_damage_penalty(self, combatant: Combatant) -> int:
        return int(self.engine.damage_penalty_from_total_damage(int(getattr(combatant, "damage_accumulated", 0) or 0)))

    def _combatant_effective_ref_current(self, combatant: Combatant) -> int:
        base_ref = int(self.engine.calculate_ref_current(ref_total=int(combatant.ref), vc_total=int(getattr(combatant, "vc_total", 0))))
        return max(0, base_ref - self._combatant_damage_penalty(combatant))

    def _combatant_effective_vit(self, combatant: Combatant) -> int:
        return int(
            self.engine.effective_resistance_vit(
                int(getattr(combatant, "tco", 5) or 5),
                total_damage=int(getattr(combatant, "damage_accumulated", 0) or 0),
                tco_bonus=int(getattr(combatant, "tco_bonus", 0) or 0),
            )
        )

    def _combatant_stun_immune(self, combatant: Combatant) -> bool:
        return bool(getattr(combatant, "stun_immune", False))

    def _combatant_poison_immune(self, combatant: Combatant) -> bool:
        return bool(getattr(combatant, "poison_immune", False))

    def _save_combatants(self) -> None:
        try:
            save_combatants(self._combatant_store_path, self._combatants)
        except Exception:
            pass

    def _add_combatant(self) -> None:
        base = "Pessoa"
        used = {c.name for c in self._combatants}
        n = 1
        name = f"{base} {n}"
        while name in used:
            n += 1
            name = f"{base} {n}"
        # Se não há selecionado, usa o formulário como rascunho do novo combatente.
        if self._selected_combatant_index is None and hasattr(self, "in_combatant_name"):
            form_name = self.in_combatant_name.text().strip()
            c = Combatant(
                name=form_name or name,
                ref=int(self.spin_combatant_ref.value()),
                skill_handguns=int(self.spin_combatant_skill_handguns.value()),
                skill_rifle=int(self.spin_combatant_skill_rifle.value()),
                skill_archery=int(self.spin_combatant_skill_archery.value()),
                skill_heavy=int(self.spin_combatant_skill_heavy.value()),
                skill_melee=int(self.spin_combatant_skill_melee.value()),
                skill_fencing=int(self.spin_combatant_skill_fencing.value()),
                skill_brawling=int(self.spin_combatant_skill_brawling.value()),
                martial_arts_style=self.combo_combatant_ma_style.currentData(),
                martial_arts_skill=int(self.spin_combatant_ma_skill.value()),
                weapon_name=self.combo_combatant_weapon.currentData(),
                combat_sense=int(self.spin_combatant_combat_sense.value()),
                vc_total=int(self.spin_combatant_vc.value()),
                tco=int(self.spin_combatant_tco.value()),
                tco_bonus=int(self.spin_combatant_tco_bonus.value()),
                damage_accumulated=int(self.spin_combatant_damage.value()),
                stun_immune=bool(self.check_combatant_stun_immune.isChecked()),
                poison_immune=bool(self.check_combatant_poison_immune.isChecked()),
                sp_by_location={
                    "Cabeça": int(self.spin_sp_head.value()),
                    "Torso": int(self.spin_sp_torso.value()),
                    "Braço Direito": int(self.spin_sp_arm_r.value()),
                    "Braço Esquerdo": int(self.spin_sp_arm_l.value()),
                    "Perna Direita": int(self.spin_sp_leg_r.value()),
                    "Perna Esquerda": int(self.spin_sp_leg_l.value()),
                },
            )
        else:
            c = Combatant(name=name)
            c.sp_by_location = {
                "Cabeça": 0,
                "Torso": 0,
                "Braço Direito": 0,
                "Braço Esquerdo": 0,
                "Perna Direita": 0,
                "Perna Esquerda": 0,
            }
        self._combatants.append(c)
        self._selected_combatant_index = len(self._combatants) - 1
        self._save_combatants()
        self._refresh_combatant_list()

    def _remove_selected_combatant(self) -> None:
        if self._selected_combatant_index is None:
            return
        if not (0 <= self._selected_combatant_index < len(self._combatants)):
            return
        self._combatants.pop(self._selected_combatant_index)
        if not self._combatants:
            self._selected_combatant_index = None
        else:
            self._selected_combatant_index = max(0, min(self._selected_combatant_index, len(self._combatants) - 1))
        self._save_combatants()
        self._refresh_combatant_list()

    def _combatant_edited(self) -> None:
        if self._suppress_combatant_ui:
            return
        c = self._selected_combatant()
        if c is None:
            return
        c.name = self.in_combatant_name.text().strip() or c.name
        c.ref = int(self.spin_combatant_ref.value())
        c.skill_handguns = int(self.spin_combatant_skill_handguns.value())
        c.skill_rifle = int(self.spin_combatant_skill_rifle.value())
        c.skill_archery = int(self.spin_combatant_skill_archery.value())
        c.skill_heavy = int(self.spin_combatant_skill_heavy.value())
        c.skill_melee = int(self.spin_combatant_skill_melee.value())
        c.skill_fencing = int(self.spin_combatant_skill_fencing.value())
        c.skill_brawling = int(self.spin_combatant_skill_brawling.value())
        c.martial_arts_style = self.combo_combatant_ma_style.currentData()
        c.martial_arts_skill = int(self.spin_combatant_ma_skill.value())
        c.combat_sense = int(self.spin_combatant_combat_sense.value())
        c.vc_total = int(self.spin_combatant_vc.value())
        c.tco = int(self.spin_combatant_tco.value())
        c.tco_bonus = int(self.spin_combatant_tco_bonus.value())
        # Regra: VIT = TCO
        c.vit = int(c.effective_vit())
        c.mtc = int(c.effective_mtc())
        c.damage_accumulated = int(self.spin_combatant_damage.value())
        c.weapon_name = self.combo_combatant_weapon.currentData()
        c.stun_immune = bool(self.check_combatant_stun_immune.isChecked())
        c.poison_immune = bool(self.check_combatant_poison_immune.isChecked())
        c.sp_by_location = {
            "Cabeça": int(self.spin_sp_head.value()),
            "Torso": int(self.spin_sp_torso.value()),
            "Braço Direito": int(self.spin_sp_arm_r.value()),
            "Braço Esquerdo": int(self.spin_sp_arm_l.value()),
            "Perna Direita": int(self.spin_sp_leg_r.value()),
            "Perna Esquerda": int(self.spin_sp_leg_l.value()),
        }

        # Atualiza label da lista sem reconstruir tudo.
        row = self._selected_combatant_index
        if row is not None and 0 <= row < self.list_combatants.count():
            item = self.list_combatants.item(row)
            if item is not None:
                item.setText(c.name)

        # REF atual considera VC e penalidade por dano.
        try:
            self.spin_combatant_ref_current.setValue(int(self._combatant_effective_ref_current(c)))
        except Exception:
            pass

    def _combatant_skill_for_weapon_class(self, c: Combatant, weapon_class: str) -> int:
        try:
            skill_name = weapon_skill_name_for_class(weapon_class)  # type: ignore[arg-type]
        except Exception:
            return 0
        mapping = {
            "Armas Curtas": "skill_handguns",
            "Fuzil": "skill_rifle",
            "Arqueirismo": "skill_archery",
            "Armas Pesadas": "skill_heavy",
            "Armas Brancas": "skill_melee",
            "Esgrima": "skill_fencing",
        }
        attr = mapping.get(str(skill_name))
        if attr and hasattr(c, attr):
            try:
                return int(getattr(c, attr))
            except Exception:
                pass
        return 0

    def _apply_selected_as_attacker(self) -> None:
        c = self._selected_combatant()
        if c is None:
            return
        effective_ref = int(self._combatant_effective_ref_current(c))
        self._spin_widget(self.spin_attacker_ref).setValue(effective_ref)

        # Seleciona arma (se houver) antes de calcular a perícia.
        if c.weapon_name:
            for i in range(self.combo_weapon.count()):
                data = self.combo_weapon.itemData(i)
                if isinstance(data, WeaponProfile) and data.name == c.weapon_name:
                    self.combo_weapon.setCurrentIndex(i)
                    break

        weapon_class = self._current_weapon_class()
        self._spin_widget(self.spin_attacker_skill).setValue(int(self._combatant_skill_for_weapon_class(c, weapon_class)))

        # Melee: se tem estilo de Arte Marcial, usa; senão, Briga.
        if hasattr(self, "combo_melee_attacker_style"):
            style = getattr(c, "martial_arts_style", None)
            self.combo_melee_attacker_style.setCurrentIndex(0)
            if style:
                for i in range(self.combo_melee_attacker_style.count()):
                    if self.combo_melee_attacker_style.itemData(i) == style:
                        self.combo_melee_attacker_style.setCurrentIndex(i)
                        break
            melee_skill = int(getattr(c, "martial_arts_skill", 0)) if style else int(getattr(c, "skill_brawling", 0))
            self._spin_widget(self.spin_melee_attacker_skill).setValue(melee_skill)
        if hasattr(self, "spin_melee_attacker_tco"):
            try:
                self._spin_widget(self.spin_melee_attacker_tco).setValue(int(getattr(c, "tco", 5) or 5))
            except Exception:
                pass
        self._update_to_hit_readouts()

    def _apply_selected_as_target(self) -> None:
        c = self._selected_combatant()
        if c is None:
            return
        self._active_target_combatant_index = self._selected_combatant_index
        # Campo existente: REF do alvo (movimento)
        effective_ref = int(self._combatant_effective_ref_current(c))
        self.spin_target_ref.setValue(effective_ref)

        # Preenche painel VÍTIMA (TCO/MTC/VIT/dano/armadura) a partir da pessoa.
        if hasattr(self, "spin_tco") and hasattr(self, "spin_vit") and hasattr(self, "spin_hp_dmg") and hasattr(self, "armor_spins"):
            try:
                self._spin_widget(self.spin_tco).setValue(int(getattr(c, "tco", 5) or 5))
            except Exception:
                pass
            try:
                # Regra: VIT = TCO
                self._spin_widget(self.spin_vit).setValue(int(getattr(c, "tco", 5) or 5))
                # MTC é auto-derivado do TCO pelo handler do painel Vítima.
            except Exception:
                pass
            try:
                self._spin_widget(self.spin_hp_dmg).setValue(int(getattr(c, "damage_accumulated", 0) or 0))
            except Exception:
                pass
            try:
                sp = c.normalized_sp(
                    locations=["Cabeça", "Torso", "Braço Direito", "Braço Esquerdo", "Perna Direita", "Perna Esquerda"],
                )
                for loc, spin in self.armor_spins.items():
                    spin.setValue(int(sp.get(loc, 0)))
            except Exception:
                pass

        # Também preenche defensor melee (útil pra continuar depois)
        if hasattr(self, "spin_melee_def_ref"):
            self._spin_widget(self.spin_melee_def_ref).setValue(effective_ref)
        if hasattr(self, "spin_melee_def_skill"):
            style = getattr(c, "martial_arts_style", None)
            if hasattr(self, "combo_melee_defender_style"):
                self.combo_melee_defender_style.setCurrentIndex(0)
                if style:
                    for i in range(self.combo_melee_defender_style.count()):
                        if self.combo_melee_defender_style.itemData(i) == style:
                            self.combo_melee_defender_style.setCurrentIndex(i)
                            break
            melee_skill = int(getattr(c, "martial_arts_skill", 0)) if style else int(getattr(c, "skill_brawling", 0))
            self._spin_widget(self.spin_melee_def_skill).setValue(melee_skill)
        self._update_to_hit_readouts()

    def _find_combatant_index_by_name(self, name: str) -> int | None:
        for index, combatant in enumerate(self._combatants):
            if combatant.name == name:
                return index
        return None

    def _replace_or_append_combatant(self, combatant: Combatant) -> int:
        existing_index = self._find_combatant_index_by_name(combatant.name)
        if existing_index is None:
            self._combatants.append(combatant)
            return len(self._combatants) - 1
        self._combatants[existing_index] = combatant
        return existing_index

    def _weapon_profile_by_name(self, name: str) -> WeaponProfile | None:
        for weapon in self._weapons:
            if weapon.name == name:
                return weapon
        return None

    def _weapon_index_by_name(self, name: str) -> int | None:
        for index, weapon in enumerate(self._weapons):
            if weapon.name == name:
                return index
        return None

    def _resolve_imported_weapon(self, weapon_name: str | None, weapon: WeaponProfile | None) -> WeaponProfile | None:
        if weapon is not None:
            existing_index = self._weapon_index_by_name(weapon.name)
            if existing_index is None:
                self._weapons.append(weapon)
                try:
                    save_weapons(self._weapon_store_path, self._weapons)
                except Exception:
                    pass
                return weapon
            self._weapons[existing_index] = weapon
            try:
                save_weapons(self._weapon_store_path, self._weapons)
            except Exception:
                pass
            return weapon
        if weapon_name:
            return self._weapon_profile_by_name(weapon_name)
        return None

    def _apply_scene_settings(self, scene_data: dict[str, object], attack_modifiers: dict[str, object]) -> None:
        if not scene_data and not attack_modifiers:
            return

        if "distance_m" in scene_data:
            try:
                self._spin_widget(self.spin_distance_m).setValue(int(scene_data["distance_m"]))
            except Exception:
                pass
        if "weapon_range_m" in scene_data:
            try:
                self._spin_widget(self.spin_weapon_range_m).setValue(int(scene_data["weapon_range_m"]))
            except Exception:
                pass
        if "attacker_ref" in scene_data:
            try:
                self._spin_widget(self.spin_attacker_ref).setValue(int(scene_data["attacker_ref"]))
            except Exception:
                pass
        if "attacker_skill" in scene_data:
            try:
                self._spin_widget(self.spin_attacker_skill).setValue(int(scene_data["attacker_skill"]))
            except Exception:
                pass
        if "target_ref" in scene_data:
            try:
                self.spin_target_ref.setValue(int(scene_data["target_ref"]))
            except Exception:
                pass
        if "cover_active" in scene_data:
            try:
                self.check_cover_active.setChecked(bool(scene_data["cover_active"]))
            except Exception:
                pass
        if "cover_sp" in scene_data:
            try:
                self._spin_widget(self.spin_cover_sp).setValue(int(scene_data["cover_sp"]))
            except Exception:
                pass
        if "cover_partial" in scene_data:
            try:
                self.check_cover_partial.setChecked(bool(scene_data["cover_partial"]))
            except Exception:
                pass
        if "called_shot" in scene_data:
            try:
                self._mod_checks["called_shot"].setChecked(bool(scene_data["called_shot"]))
            except Exception:
                pass
        if "aim_location" in scene_data and hasattr(self, "combo_aim_location"):
            try:
                aim_location = str(scene_data["aim_location"])
                for index in range(self.combo_aim_location.count()):
                    if self.combo_aim_location.itemData(index) == aim_location:
                        self.combo_aim_location.setCurrentIndex(index)
                        break
            except Exception:
                pass
        if "fire_mode" in scene_data:
            try:
                fire_mode = str(scene_data["fire_mode"])
                for index in range(self.combo_fire_mode.count()):
                    if self.combo_fire_mode.itemData(index) == fire_mode:
                        self.combo_fire_mode.setCurrentIndex(index)
                        break
            except Exception:
                pass

        for key, value in attack_modifiers.items():
            checkbox = self._mod_checks.get(str(key)) if hasattr(self, "_mod_checks") else None
            if checkbox is not None and hasattr(checkbox, "setChecked"):
                try:
                    checkbox.setChecked(bool(value))
                except Exception:
                    pass

        self._update_to_hit_readouts()

    def _import_scene_fixture(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Carregar ficha de cena",
            str(pathlib.Path.home()),
            "JSON (*.json)",
        )
        if not file_path:
            return

        try:
            raw = json.loads(pathlib.Path(file_path).read_text(encoding="utf-8"))
            imported = parse_scene_fixture_payload(raw)
        except Exception as exc:
            QMessageBox.critical(self, "JSON inválido", str(exc))
            return

        if imported.combatants:
            self._combatants = list(imported.combatants)
            self._save_combatants()
            self._refresh_combatant_list()

        imported_weapon = self._resolve_imported_weapon(imported.weapon_name, imported.weapon)
        if imported_weapon is not None:
            self._selected_weapon = imported_weapon
            self._refresh_weapon_combo(select_name=imported_weapon.name)

        attacker_index = None
        victim_index = None
        if imported.attacker is not None:
            attacker_index = self._replace_or_append_combatant(imported.attacker)
        if imported.victim is not None:
            victim_index = self._replace_or_append_combatant(imported.victim)

        if imported.attacker is not None or imported.victim is not None:
            self._save_combatants()

        if attacker_index is not None:
            self._selected_combatant_index = attacker_index
            self._combatant_selection_changed(attacker_index)
            self._apply_selected_as_attacker()

        if victim_index is not None:
            self._active_target_combatant_index = victim_index
            self._populate_victim_panel_from_combatant(self._combatants[victim_index])

        self._apply_scene_settings(imported.scene, imported.attack_modifiers)
        self._refresh_combatant_list()

    def _populate_victim_panel_from_combatant(self, c: Combatant) -> None:
        if not (hasattr(self, "spin_tco") and hasattr(self, "spin_hp_dmg") and hasattr(self, "armor_spins")):
            return
        try:
            self._spin_widget(self.spin_tco).setValue(int(getattr(c, "tco", 5) or 5))
        except Exception:
            pass
        try:
            self._spin_widget(self.spin_hp_dmg).setValue(int(getattr(c, "damage_accumulated", 0) or 0))
        except Exception:
            pass
        try:
            sp = c.normalized_sp(
                locations=["Cabeça", "Torso", "Braço Direito", "Braço Esquerdo", "Perna Direita", "Perna Esquerda"],
            )
            for loc, spin in self.armor_spins.items():
                spin.setValue(int(sp.get(loc, 0)))
        except Exception:
            pass

    def _sync_victim_panel_to_target_combatant(self) -> None:
        if self._active_target_combatant_index is None:
            return
        if not (0 <= self._active_target_combatant_index < len(self._combatants)):
            return
        c = self._combatants[self._active_target_combatant_index]
        if not (hasattr(self, "spin_tco") and hasattr(self, "spin_vit") and hasattr(self, "spin_hp_dmg") and hasattr(self, "armor_spins")):
            return

        try:
            c.tco = int(self._spin_value(self.spin_tco))
            c.mtc = int(c.effective_mtc())
        except Exception:
            pass

        # Regra: VIT = TCO
        c.vit = int(c.effective_vit())

        try:
            c.damage_accumulated = int(self._spin_value(self.spin_hp_dmg))
        except Exception:
            pass

        try:
            c.sp_by_location = {loc: int(spin.value()) for loc, spin in self.armor_spins.items()}
        except Exception:
            pass

        self._save_combatants()
        # Se a mesma pessoa estiver selecionada na CENA, reflete os valores.
        if self._selected_combatant_index == self._active_target_combatant_index:
            self._populate_combatant_form(c)

    def _refresh_weapon_combo(self, *, select_name: str | None = None):
        self.combo_weapon.blockSignals(True)
        self.combo_weapon.clear()
        self.combo_weapon.addItem("(Manual)", None)
        for w in sorted(self._weapons, key=lambda x: x.name.lower()):
            self.combo_weapon.addItem(w.name, w)

        if select_name:
            for i in range(self.combo_weapon.count()):
                if self.combo_weapon.itemText(i) == select_name:
                    self.combo_weapon.setCurrentIndex(i)
                    break
        else:
            self.combo_weapon.setCurrentIndex(0)
        self.combo_weapon.blockSignals(False)
        self._weapon_selection_changed()

    def _weapon_selection_changed(self):
        data = self.combo_weapon.currentData()
        if isinstance(data, WeaponProfile):
            self._selected_weapon = data
            try:
                skill = weapon_skill_name_for_class(data.weapon_class)
                self.lbl_weapon_info.setText(f"{data.weapon_class} | {skill} | ACC {data.accuracy:+d}")
            except Exception:
                self.lbl_weapon_info.setText(f"{data.weapon_class} | ACC {data.accuracy:+d}")

            # Alcance vem do perfil da arma (ainda pode ser ajustado manualmente no spin).
            try:
                self._spin_widget(self.spin_weapon_range_m).setValue(int(getattr(data, "weapon_range_m", 50)))
            except Exception:
                pass

            self._ensure_ammo_initialized_for_selected_weapon()
            # Full auto: limita tiros pela cadência da arma (se houver).
            max_bullets = max(1, int(data.cadence_full_auto) if data.cadence_full_auto > 0 else 200)
            max_bullets = min(max_bullets, self._current_ammo_remaining() or max_bullets)
            self.spin_full_auto_bullets.setRange(1, max_bullets)
            if self.spin_full_auto_bullets.value() > max_bullets:
                self.spin_full_auto_bullets.setValue(max_bullets)
            # Atualiza classe automaticamente pela arma
            for i in range(self.combo_weapon_class.count()):
                if self.combo_weapon_class.itemData(i) == data.weapon_class:
                    self.combo_weapon_class.setCurrentIndex(i)
                    break
            dmg = data.damage
            self._spin_widget(self.spin_dice_qty).setValue(dmg.dice_qty)
            self._spin_widget(self.spin_dice_sides).setValue(dmg.dice_sides)
            # Spin atual é “Modificador Dano (+)”; suporta só >=0.
            self._spin_widget(self.spin_dmg_mod).setValue(max(0, dmg.modifier))
        else:
            self._selected_weapon = None
            self.lbl_weapon_info.setText("(Manual)")
            self.spin_full_auto_bullets.setRange(1, 200)

        self._refresh_fire_modes()
        self._update_ammo_readout()

        self._update_to_hit_readouts()

    def _special_weapon_kind(self) -> str | None:
        """Retorna 'laser' | 'microwave' | None.

        Implementação mínima: inferimos pelo ammo_type para evitar quebrar saves.
        """

        if self._selected_weapon is None:
            return None
        ammo = str(self._selected_weapon.ammo_type or "").strip().lower()
        if "laser" in ammo:
            return "laser"
        if "micro" in ammo:
            return "microwave"
        return None

    def _snapshot_toggled(self, checked: bool = False):
        # Snapshot/Iaijutsu proíbe mira.
        self._spin_widget(self.spin_aim_bonus).setEnabled(not self.check_snapshot.isChecked())
        if self.check_snapshot.isChecked():
            self._spin_widget(self.spin_aim_bonus).setValue(0)
        self._update_to_hit_readouts()

    def _current_weapon_class(self) -> str:
        if self._selected_weapon is not None:
            return self._selected_weapon.weapon_class
        data = self.combo_weapon_class.currentData()
        return str(data) if data else "P"

    def _format_range_band(self, band: str | None) -> str:
        if band is None:
            return "fora do alcance"
        return {
            "point_blank": "Queima-roupa",
            "near": "Perto",
            "medium": "Médio",
            "long": "Longo",
            "extreme": "Extremo",
        }.get(band, str(band))

    def _update_to_hit_readouts(self):
        distance = float(self._spin_value(self.spin_distance_m))
        weapon_range = float(self._spin_value(self.spin_weapon_range_m))
        weapon_class = self._current_weapon_class()

        band = self.engine.range_band(distance_m=distance, weapon_range_m=weapon_range)
        self.lbl_range_band.setText(f"Faixa: {self._format_range_band(band)}")
        try:
            dv = self.engine.shooting_difficulty(
                weapon_class=weapon_class,  # type: ignore[arg-type]
                distance_m=distance,
                weapon_range_m=weapon_range,
            )
        except Exception:
            dv = None
        self.lbl_dv.setText(f"DV: {'-' if dv is None else dv}")

        inputs = AttackModifierInputs(
            target_immobile=self._mod_checks["target_immobile"].isChecked(),
            target_dodging=self._mod_checks["target_dodging"].isChecked(),
            target_moving=self._mod_checks["target_moving"].isChecked(),
            target_ref=int(self.spin_target_ref.value()),
            quick_draw=self._mod_checks["quick_draw"].isChecked(),
            ambush=self._mod_checks["ambush"].isChecked(),
            called_shot=self._mod_checks["called_shot"].isChecked(),
            ricochet_or_indirect=self._mod_checks["ricochet_or_indirect"].isChecked(),
            blinded_dust_light=self._mod_checks["blinded_dust_light"].isChecked(),
            target_silhouetted=self._mod_checks["target_silhouetted"].isChecked(),
            turning_to_face_target=self._mod_checks["turning_to_face_target"].isChecked(),
            dual_wield=self._mod_checks["dual_wield"].isChecked(),
            firing_while_running=self._mod_checks["firing_while_running"].isChecked(),
            hip_firing=self._mod_checks["hip_firing"].isChecked(),
            body_turret_mount=self._mod_checks["body_turret_mount"].isChecked(),
            vehicle_mount_no_turret=self._mod_checks["vehicle_mount_no_turret"].isChecked(),
            target_large=self._mod_checks["target_large"].isChecked(),
            target_small=self._mod_checks["target_small"].isChecked(),
            target_tiny=self._mod_checks["target_tiny"].isChecked(),
            laser_sight=self._mod_checks["laser_sight"].isChecked(),
            targeting_system=self._mod_checks["targeting_system"].isChecked(),
            smartgun=self._mod_checks["smartgun"].isChecked(),
            smartgoggles=self._mod_checks["smartgoggles"].isChecked(),
            telescopic_sight=self._mod_checks["telescopic_sight"].isChecked(),
        )

        weapon_accuracy = self._selected_weapon.accuracy if self._selected_weapon is not None else 0
        aim_bonus = 0 if self.check_snapshot.isChecked() else int(self._spin_value(self.spin_aim_bonus))
        snapshot_mod = -3 if self.check_snapshot.isChecked() else 0

        breakdown = self.engine.compute_attack_modifier(
            inputs,
            attack_type="ranged",
            range_band=band,
            weapon_accuracy=weapon_accuracy,
            aim_bonus=aim_bonus,
            snapshot_attack_modifier=snapshot_mod,
        )
        self.lbl_mod_total.setText(f"Mod total: {breakdown.total:+d}")

        mode = str(self.combo_fire_mode.currentData() or "single")
        self.spin_full_auto_bullets.setEnabled(mode in ("full_auto", "suppression"))
        self.spin_suppression_width_m.setEnabled(mode == "suppression")
        self.lbl_security_number.setEnabled(mode == "suppression")

        # Parte específica: se marcar, escolhe a localização e não rola local no dano.
        if hasattr(self, "combo_aim_location"):
            self.combo_aim_location.setEnabled(bool(self._mod_checks["called_shot"].isChecked()))

        if hasattr(self, "box_full_auto_targets"):
            self.box_full_auto_targets.setVisible(mode == "full_auto")

        if mode == "full_auto":
            self.lbl_bullets_label.setText("Tiros (Full Auto):")
        elif mode == "suppression":
            self.lbl_bullets_label.setText("Balas (Supressão):")
        else:
            self.lbl_bullets_label.setText("Tiros:")

        if mode == "suppression":
            bullets = int(self.spin_full_auto_bullets.value())
            width_m = float(self.spin_suppression_width_m.value())
            try:
                sec = self.engine.suppression_value(bullets_fired=bullets, zone_width_m=width_m)
                sec_text = f"{sec:.1f}" if abs(sec - round(sec)) > 1e-9 else f"{int(round(sec))}"
                self.lbl_security_number.setText(f"Segurança: {sec_text}")
            except Exception:
                self.lbl_security_number.setText("Segurança: -")
        else:
            self.lbl_security_number.setText("Segurança: -")

        # Armas especiais: UI e limites
        kind = self._special_weapon_kind()
        self.lbl_special.setText(
            "Especial: Laser" if kind == "laser" else ("Especial: Microondas" if kind == "microwave" else "Especial: -")
        )

        is_laser = kind == "laser"
        is_mw = kind == "microwave"
        self.lbl_laser_dice.setVisible(is_laser)
        self.spin_laser_shot_dice.setVisible(is_laser)
        self.check_mw_near_path.setVisible(is_mw)
        self.check_mw_armored.setVisible(is_mw)

        if is_laser:
            # Laser gasta 1..5 dados, limitado pelo que restar na bateria.
            remaining = self._current_ammo_remaining()
            remaining = 0 if remaining is None else int(remaining)
            max_dice = max(1, min(5, remaining if remaining > 0 else 1))
            self.spin_laser_shot_dice.setRange(1, max_dice)
            if self.spin_laser_shot_dice.value() > max_dice:
                self.spin_laser_shot_dice.setValue(max_dice)

        self._update_ammo_readout()

    def _called_shot_toggled(self, checked: bool) -> None:
        try:
            if hasattr(self, "combo_aim_location"):
                self.combo_aim_location.setEnabled(bool(checked))
        except Exception:
            pass
        self._update_to_hit_readouts()

    def _aimed_location(self) -> str:
        try:
            if hasattr(self, "combo_aim_location"):
                loc = self.combo_aim_location.currentData()
                if isinstance(loc, str) and loc:
                    return loc
        except Exception:
            pass
        return "Torso"

    def _refresh_full_auto_target_list(self) -> None:
        if not hasattr(self, "list_full_auto_targets"):
            return
        # Preserva seleção por índice.
        selected_idxs: set[int] = set()
        for item in self.list_full_auto_targets.selectedItems():
            try:
                idx = int(item.data(Qt.ItemDataRole.UserRole))
                selected_idxs.add(idx)
            except Exception:
                pass

        self.list_full_auto_targets.blockSignals(True)
        try:
            self.list_full_auto_targets.clear()
            for idx, c in enumerate(self._combatants):
                it = QListWidgetItem(c.name)
                it.setData(Qt.ItemDataRole.UserRole, idx)
                self.list_full_auto_targets.addItem(it)
                if idx in selected_idxs:
                    it.setSelected(True)
        finally:
            self.list_full_auto_targets.blockSignals(False)

    def _selected_full_auto_target_indices(self) -> list[int]:
        if not hasattr(self, "list_full_auto_targets"):
            return []
        out: list[int] = []
        for item in self.list_full_auto_targets.selectedItems():
            try:
                idx = int(item.data(Qt.ItemDataRole.UserRole))
            except Exception:
                continue
            if 0 <= idx < len(self._combatants) and idx not in out:
                out.append(idx)
        return out

    def _refresh_fire_modes(self) -> None:
        """Recarrega os modos conforme a arma selecionada.

        Regra: armas automáticas possuem 3 modos: Rajada de 3, Full Auto e Fogo Supressivo.
        Armas não automáticas ficam com Single e Rajada (3).
        """

        current = str(self.combo_fire_mode.currentData() or "")
        self.combo_fire_mode.blockSignals(True)
        self.combo_fire_mode.clear()

        kind = self._special_weapon_kind()

        # Armas especiais disparam como armas de longo alcance (modo único).
        if kind in ("laser", "microwave"):
            self.combo_fire_mode.addItem("Single", "single")
            automatic = False
        else:
            # Regra do usuário: Pistolas são semi (apenas 1 disparo).
            if str(self._current_weapon_class() or "") == "P":
                self.combo_fire_mode.addItem("Single", "single")
                automatic = False
            else:
                automatic = False
                if self._selected_weapon is not None:
                    automatic = int(self._selected_weapon.cadence_full_auto) > 0

                if automatic:
                    self.combo_fire_mode.addItem("Burst (3)", "burst")
                    self.combo_fire_mode.addItem("Full Auto", "full_auto")
                    self.combo_fire_mode.addItem("Fogo Supressivo", "suppression")
                else:
                    self.combo_fire_mode.addItem("Single", "single")
                    self.combo_fire_mode.addItem("Burst (3)", "burst")

        if current:
            for i in range(self.combo_fire_mode.count()):
                if self.combo_fire_mode.itemData(i) == current:
                    self.combo_fire_mode.setCurrentIndex(i)
                    break
            else:
                self.combo_fire_mode.setCurrentIndex(0)
        else:
            self.combo_fire_mode.setCurrentIndex(0)

        self.combo_fire_mode.blockSignals(False)

    def _ensure_ammo_initialized_for_selected_weapon(self) -> None:
        if self._selected_weapon is None:
            return
        cap = int(self._selected_weapon.magazine_capacity)
        if cap <= 0:
            return
        if self._selected_weapon.name not in self._ammo_remaining_by_weapon_name:
            self._ammo_remaining_by_weapon_name[self._selected_weapon.name] = cap

    def _current_ammo_remaining(self) -> int | None:
        if self._selected_weapon is None:
            return None
        cap = int(self._selected_weapon.magazine_capacity)
        if cap <= 0:
            return None
        return int(self._ammo_remaining_by_weapon_name.get(self._selected_weapon.name, cap))

    def _set_current_ammo_remaining(self, remaining: int) -> None:
        if self._selected_weapon is None:
            return
        cap = int(self._selected_weapon.magazine_capacity)
        if cap <= 0:
            return
        self._ammo_remaining_by_weapon_name[self._selected_weapon.name] = max(0, min(cap, int(remaining)))

    def _update_ammo_readout(self) -> None:
        if not hasattr(self, "lbl_ammo"):
            return
        if self._selected_weapon is None:
            self.lbl_ammo.setText("Munição: -")
            self.btn_reload.setEnabled(False)
            return
        cap = int(self._selected_weapon.magazine_capacity)
        if cap <= 0:
            self.lbl_ammo.setText("Munição: -")
            self.btn_reload.setEnabled(False)
            return
        self.btn_reload.setEnabled(True)
        remaining = self._current_ammo_remaining()
        remaining = cap if remaining is None else remaining
        spent = cap - remaining

        kind = self._special_weapon_kind()
        if kind == "laser":
            self.lbl_ammo.setText(f"Bateria (dados): {remaining}/{cap} (usados: {spent})")
        else:
            self.lbl_ammo.setText(f"Munição: {remaining}/{cap} (usadas: {spent})")

    def _reload_selected_weapon(self) -> None:
        if self._selected_weapon is None:
            return
        cap = int(self._selected_weapon.magazine_capacity)
        if cap <= 0:
            return
        self._set_current_ammo_remaining(cap)
        # Ajusta o máximo de full-auto pra não exceder o pente.
        max_bullets = max(1, int(self._selected_weapon.cadence_full_auto) if self._selected_weapon.cadence_full_auto > 0 else 200)
        max_bullets = min(max_bullets, cap)
        self.spin_full_auto_bullets.setRange(1, max_bullets)
        if self.spin_full_auto_bullets.value() > max_bullets:
            self.spin_full_auto_bullets.setValue(max_bullets)
        self._update_ammo_readout()

    def roll_to_hit(self):
        if self._pending_resolution_kind is not None:
            self.log("Resolva o ataque atual com FUCK IT OFF antes de rolar de novo.", color=COLORS["text-error"])
            return

        # 1) Coleta inputs
        distance = float(self._spin_value(self.spin_distance_m))
        weapon_range = float(self._spin_value(self.spin_weapon_range_m))
        weapon_class = self._current_weapon_class()
        band = self.engine.range_band(distance_m=distance, weapon_range_m=weapon_range)

        inputs = AttackModifierInputs(
            target_immobile=self._mod_checks["target_immobile"].isChecked(),
            target_dodging=self._mod_checks["target_dodging"].isChecked(),
            target_moving=self._mod_checks["target_moving"].isChecked(),
            target_ref=int(self.spin_target_ref.value()),
            quick_draw=self._mod_checks["quick_draw"].isChecked(),
            ambush=self._mod_checks["ambush"].isChecked(),
            called_shot=self._mod_checks["called_shot"].isChecked(),
            ricochet_or_indirect=self._mod_checks["ricochet_or_indirect"].isChecked(),
            blinded_dust_light=self._mod_checks["blinded_dust_light"].isChecked(),
            target_silhouetted=self._mod_checks["target_silhouetted"].isChecked(),
            turning_to_face_target=self._mod_checks["turning_to_face_target"].isChecked(),
            dual_wield=self._mod_checks["dual_wield"].isChecked(),
            firing_while_running=self._mod_checks["firing_while_running"].isChecked(),
            hip_firing=self._mod_checks["hip_firing"].isChecked(),
            body_turret_mount=self._mod_checks["body_turret_mount"].isChecked(),
            vehicle_mount_no_turret=self._mod_checks["vehicle_mount_no_turret"].isChecked(),
            target_large=self._mod_checks["target_large"].isChecked(),
            target_small=self._mod_checks["target_small"].isChecked(),
            target_tiny=self._mod_checks["target_tiny"].isChecked(),
            laser_sight=self._mod_checks["laser_sight"].isChecked(),
            targeting_system=self._mod_checks["targeting_system"].isChecked(),
            smartgun=self._mod_checks["smartgun"].isChecked(),
            smartgoggles=self._mod_checks["smartgoggles"].isChecked(),
            telescopic_sight=self._mod_checks["telescopic_sight"].isChecked(),
        )

        attacker_ref = int(self._spin_value(self.spin_attacker_ref))
        attacker_skill = int(self._spin_value(self.spin_attacker_skill))
        weapon_accuracy = self._selected_weapon.accuracy if self._selected_weapon is not None else 0
        aim_bonus = 0 if self.check_snapshot.isChecked() else int(self._spin_value(self.spin_aim_bonus))
        snapshot_mod = -3 if self.check_snapshot.isChecked() else 0

        mode = str(self.combo_fire_mode.currentData() or "single")

        kind = self._special_weapon_kind()

        # 1.5) NÃO consome munição aqui (pedido do usuário).
        # Apenas valida e guarda o número de tiros para gastar no "FUCK IT OFF".
        bullets_to_spend = 1
        if mode == "burst":
            bullets_to_spend = 3
        elif mode == "full_auto":
            bullets_to_spend = int(self.spin_full_auto_bullets.value())
        elif mode == "suppression":
            bullets_to_spend = int(self.spin_full_auto_bullets.value())

        if kind == "laser":
            bullets_to_spend = int(self.spin_laser_shot_dice.value())

        # Full Auto multi-alvos: CdT // nº_alvos (arredonda pra baixo)
        # e gasta apenas (balas_por_alvo * nº_alvos).
        self._pending_full_auto_multi = None
        if mode == "full_auto":
            targets = self._selected_full_auto_target_indices()
            if len(targets) >= 2:
                per_target = int(bullets_to_spend) // int(len(targets))
                if per_target <= 0:
                    self.log(
                        f"FULL AUTO MULTI: CdT={int(bullets_to_spend)} é menor que nº de alvos={len(targets)} (balas/alvo=0).",
                        color=COLORS["text-error"],
                    )
                    self._spin_widget(self.spin_hits).setValue(0)
                    return
                bullets_to_spend = int(per_target) * int(len(targets))
                self._pending_full_auto_multi = {
                    "targets": targets,
                    "bullets_per_target": int(per_target),
                    "hits_by_target": {},
                }

        if self._selected_weapon is not None and int(self._selected_weapon.magazine_capacity) > 0:
            self._ensure_ammo_initialized_for_selected_weapon()
            remaining = self._current_ammo_remaining() or 0
            if remaining < bullets_to_spend:
                self.log(
                    f"SEM MUNIÇÃO: precisa {bullets_to_spend}, restam {remaining}. Recarregue.",
                    color=COLORS["text-error"],
                )
                return
            self._pending_bullets_to_spend = int(bullets_to_spend)
        else:
            self._pending_bullets_to_spend = None

        # 2) Fogo Supressivo: resolve o teste do alvo que entra/cruza a zona.
        if mode == "suppression":
            bullets = int(self.spin_full_auto_bullets.value())
            width_m = float(self.spin_suppression_width_m.value())
            sec = self.engine.suppression_value(bullets_fired=bullets, zone_width_m=width_m)

            target_ref = int(self.spin_target_ref.value())
            athletics = int(self.spin_target_athletics.value())
            natural = int(self.engine.roll(1, 10))
            total_entry = natural + target_ref + athletics

            # Também controlamos o 1d6 para poder logar consistentemente.
            hits_roll = int(self.engine.roll(1, 6))
            entry = self.engine.resolve_suppression_entry(
                suppression_value=sec,
                ref=target_ref,
                athletics=athletics,
                roll_1d10=natural,
                hits_roll_1d6=hits_roll,
            )

            self.log("--- FOGO SUPRESSIVO ---", color=COLORS["neon-teal"])
            self.log(f"Balas={bullets} | Zona={width_m:.0f}m | Segurança={sec:.2f}")
            self.log(f"Teste: 1d10({natural}) + REF({target_ref}) + Atletismo({athletics}) = {total_entry} => {'PASSOU' if entry.avoided else 'FALHOU'}")

            if entry.avoided:
                self._spin_widget(self.spin_hits).setValue(0)
                self._set_pending_resolution(None)
                return

            hits_taken = int(entry.hits_taken)
            self.log(f"Acertos sofridos: {hits_taken} (1d6={hits_roll})", color=COLORS["neon-orange"])
            for i in range(1, hits_taken + 1):
                loc, roll_val = self.engine.get_location()
                self.log(f"- Hit #{i}: {loc} (1d10={roll_val})", color=COLORS["text-muted"])

            # Alimenta o simulador de dano existente (FUCK IT OFF!) com o nº de acertos.
            self._spin_widget(self.spin_hits).setValue(hits_taken)
            self._set_pending_resolution("ranged" if hits_taken > 0 else None)
            return

        # Ajusta dano automático de armas especiais antes do simulador (FUCK IT OFF!).
        if kind == "laser":
            self._spin_widget(self.spin_dice_qty).setValue(int(bullets_to_spend))
            self._spin_widget(self.spin_dice_sides).setValue(6)
            self._spin_widget(self.spin_dmg_mod).setValue(0)
        elif kind == "microwave":
            self._spin_widget(self.spin_dice_qty).setValue(1)
            self._spin_widget(self.spin_dice_sides).setValue(6)
            self._spin_widget(self.spin_dmg_mod).setValue(0)

        breakdown_parts: list[tuple[str, int]] = []
        breakdown_total = 0

        if mode == "burst":
            res, breakdown, band = self.engine.resolve_burst_fire_with_modifiers(
                weapon_class=weapon_class,  # type: ignore[arg-type]
                distance_m=distance,
                weapon_range_m=weapon_range,
                ref=attacker_ref,
                skill=attacker_skill,
                modifier_inputs=inputs,
                weapon_accuracy=weapon_accuracy,
                aim_bonus=aim_bonus,
                snapshot_attack_modifier=snapshot_mod,
            )
            hits = res.bullets_hit
            dv = res.difficulty
            total = res.total
            margin = res.margin
            critical = res.critical
            fumble = res.fumble
            mode_label = f"BURST (3) -> hits {hits}"
            breakdown_parts = list(breakdown.parts)
            breakdown_total = int(breakdown.total)
        elif mode == "full_auto":
            bullets = int(self.spin_full_auto_bullets.value())
            if self._pending_full_auto_multi is not None and int(self._pending_full_auto_multi.get("bullets_per_target", 0)) > 0:
                targets = list(self._pending_full_auto_multi.get("targets", []))
                per_target = int(self._pending_full_auto_multi.get("bullets_per_target", 0))
                hits_by_target: dict[int, int] = {}
                total_hits = 0
                dv = None
                total = 0
                margin = 0
                critical = False
                fumble = False
                last_breakdown = None

                self.log("--- FULL AUTO (MULTI-ALVOS) ---", color=COLORS["neon-teal"])
                self.log(f"Balas total={bullets} | Alvos={len(targets)} | Balas/alvo={per_target} (CdT//alvos)")

                for tgt_idx in targets:
                    if not (0 <= int(tgt_idx) < len(self._combatants)):
                        continue
                    tgt_name = str(self._combatants[int(tgt_idx)].name)
                    res_i, breakdown_i, band = self.engine.resolve_full_auto_with_modifiers(
                        weapon_class=weapon_class,  # type: ignore[arg-type]
                        distance_m=distance,
                        weapon_range_m=weapon_range,
                        ref=attacker_ref,
                        skill=attacker_skill,
                        bullets_fired=int(per_target),
                        modifier_inputs=inputs,
                        weapon_accuracy=weapon_accuracy,
                        aim_bonus=aim_bonus,
                        snapshot_attack_modifier=snapshot_mod,
                    )
                    hits_i = int(res_i.hits)
                    hits_by_target[int(tgt_idx)] = hits_i
                    total_hits += hits_i
                    dv = int(res_i.difficulty if res_i.difficulty is not None else 0)
                    total = int(res_i.total)
                    margin = int(res_i.margin)
                    critical = bool(res_i.critical)
                    fumble = bool(res_i.fumble)
                    last_breakdown = breakdown_i
                    self.log(f"{tgt_name}: total={total} vs DV={dv} => hits={hits_i}", color=COLORS["text-muted"])

                self._pending_full_auto_multi["hits_by_target"] = hits_by_target

                hits = int(total_hits)
                mode_label = f"FULL AUTO MULTI ({bullets} total) -> hits {hits}"
                if last_breakdown is not None:
                    breakdown_parts = list(last_breakdown.parts)
                    breakdown_total = int(last_breakdown.total)
            else:
                res, breakdown, band = self.engine.resolve_full_auto_with_modifiers(
                    weapon_class=weapon_class,  # type: ignore[arg-type]
                    distance_m=distance,
                    weapon_range_m=weapon_range,
                    ref=attacker_ref,
                    skill=attacker_skill,
                    bullets_fired=bullets,
                    modifier_inputs=inputs,
                    weapon_accuracy=weapon_accuracy,
                    aim_bonus=aim_bonus,
                    snapshot_attack_modifier=snapshot_mod,
                )
                hits = res.hits
                dv = res.difficulty
                total = res.total
                margin = res.margin
                critical = res.critical
                fumble = res.fumble
                mode_label = f"FULL AUTO ({bullets}) -> hits {hits}"
                breakdown_parts = list(breakdown.parts)
                breakdown_total = int(breakdown.total)
        else:
            res, breakdown, band = self.engine.resolve_ranged_attack_with_modifiers(
                weapon_class=weapon_class,  # type: ignore[arg-type]
                distance_m=distance,
                weapon_range_m=weapon_range,
                ref=attacker_ref,
                skill=attacker_skill,
                modifier_inputs=inputs,
                weapon_accuracy=weapon_accuracy,
                aim_bonus=aim_bonus,
                snapshot_attack_modifier=snapshot_mod,
            )
            hits = 1 if res.hit else 0
            dv = res.difficulty
            total = res.total
            margin = res.margin
            critical = res.critical
            fumble = res.fumble
            mode_label = "SINGLE"
            breakdown_parts = list(breakdown.parts)
            breakdown_total = int(breakdown.total)

        if hits <= 0:
            self._spin_widget(self.spin_hits).setValue(0)
            self._set_pending_resolution(None)
            self.log("Sem acertos. O FUCK IT OFF fica travado até sair um resultado válido.", color=COLORS["text-error"])
            return

        self._set_pending_resolution("ranged")

        # Microondas: efeitos colaterais em alvos a <=1m da trajetória (se ciberware exposto não blindado).
        if kind == "microwave" and self.check_mw_near_path.isChecked() and not self.check_mw_armored.isChecked():
            table_roll = int(self.engine.roll(1, 6))
            dur_roll = int(self.engine.roll(1, 6))
            limb_roll = int(self.engine.roll(1, 6))
            ten_total = int(self.engine.roll(10, 6))
            se = self.engine.resolve_microwave_side_effect(
                roll_1d6=table_roll,
                duration_roll_1d6=dur_roll,
                limb_roll_1d6=limb_roll,
                ten_d6_roll_total=ten_total,
            )
            self.log("--- MICROONDAS: EFEITOS COLATERAIS ---", color=COLORS["neon-pink"])
            self.log(f"Tabela 1d6: {se.roll_1d6} => {se.effect}")
            if se.ref_penalty:
                self.log(f"REF -{se.ref_penalty} (até reparar)", color=COLORS["neon-orange"])
            if se.duration_turns:
                extra = f" | Membro: {se.limb} (re-role se não tiver)" if se.limb else ""
                self.log(f"Duração: {se.duration_turns} turnos{extra}", color=COLORS["text-muted"])

        # 3) Log + preenche hits (0/1)
        self.log("--- TESTE DE ACERTO ---", color=COLORS["neon-teal"])
        self.log(f"Modo: {mode_label}")
        self.log(f"Classe={weapon_class} | Dist={distance:.0f}m | Alcance={weapon_range:.0f}m | Faixa={self._format_range_band(band)}")

        if breakdown_parts:
            self.log("Modificadores:", color=COLORS["text-muted"])
            for label, value in breakdown_parts:
                self.log(f"- {label}: {value:+d}", color=COLORS["text-muted"])
        self.log(f"TOTAL MOD: {breakdown_total:+d}", color=COLORS["neon-teal"])

        if dv is None:
            self.log("DV: impossível (fora da tabela/faixa)", color=COLORS["text-error"])
            self._spin_widget(self.spin_hits).setValue(0)
            return

        hit_flag = hits > 0
        outcome = "ACERTO" if hit_flag else "ERROU"
        color = COLORS["neon-orange"] if hit_flag else COLORS["text-error"]
        crit = " CRÍTICO" if critical else ""
        fum = " FUMBLE" if fumble else ""
        self.log(f"DV={dv} | Total={total} | Margem={margin:+d} => {outcome}{crit}{fum}", color=color)
        self._spin_widget(self.spin_hits).setValue(int(hits))

        if fumble:
            self._resolve_and_log_fumble()

    def _resolve_and_log_fumble(self):
        weapon: WeaponAttributes
        if self._selected_weapon is not None:
            weapon = self._selected_weapon.to_weapon_attributes()
        else:
            weapon = WeaponAttributes(automatic=False, reliability_threshold=0)

        fr = self.engine.resolve_fumble(weapon=weapon)
        self.log("--- TABELA DE FALHAS (FUMBLE) ---", color=COLORS["neon-red"])

        if fr.outcome == "no_malfunction":
            if fr.reliability_test_roll_1d10 is not None:
                self.log(
                    f"Confiabilidade: 1d10={fr.reliability_test_roll_1d10} vs TH={weapon.reliability_threshold} => SEM FALHA",
                    color=COLORS["text-muted"],
                )
            self.log("Sem mau funcionamento (passou na Confiabilidade).", color=COLORS["text-muted"])
            return

        self.log(f"Rolagem 1d10 (falha): {fr.roll_1d10}")

        outcome_map = {
            "no_malfunction": "Sem mau funcionamento.",
            "weapon_failure": "Arma falha.",
            "weapon_drop": "Arma cai.",
            "weapon_unloads": "A arma descarrega.",
            "weapon_jam": "A arma trava.",
            "self_injury": "Você se fere!",
            "friendly_fire": "Você atira em um companheiro!",
        }
        self.log(outcome_map.get(fr.outcome, f"Efeito: {fr.outcome}"), color=COLORS["neon-red"])

        if fr.reliability_test_roll_1d10 is not None:
            # engine: reliability_success=True significa que PASSOU (não deu mau funcionamento).
            flag = "SEM MAU FUNCIONAMENTO" if (fr.reliability_success is True) else "MAU FUNCIONAMENTO"
            self.log(
                f"Confiabilidade: 1d10={fr.reliability_test_roll_1d10} vs TH={weapon.reliability_threshold} => {flag}",
                color=COLORS["text-muted"],
            )

        if fr.location is not None:
            self.log(f"Local: {fr.location} (1d10={fr.location_roll_1d10})", color=COLORS["text-muted"])

        # Pedido do usuário: munição não é gasta/alterada no "ROLAR ACERTO".
        # Então, não aplicamos efeitos colaterais de munição aqui.

    def roll_melee(self):
        if self._pending_resolution_kind is not None:
            self.log("Resolva o ataque atual com FUCK IT OFF antes de rolar de novo.", color=COLORS["text-error"])
            return

        from fnff.core.engine import CombatantActionState

        attacker_ref = int(self._spin_value(self.spin_attacker_ref))
        attacker_skill = int(self._spin_value(self.spin_melee_attacker_skill))
        attacker_tco = int(self._spin_value(self.spin_melee_attacker_tco)) if hasattr(self, "spin_melee_attacker_tco") else 5
        defender_ref = int(self._spin_value(self.spin_melee_def_ref))
        defender_skill = int(self._spin_value(self.spin_melee_def_skill))
        maneuver = str(self.combo_melee_maneuver.currentData() or "punch")
        limb = str(self.combo_melee_limb.currentData() or "meat")
        cyberweapon = self.combo_melee_cyberweapon.currentData() if hasattr(self, "combo_melee_cyberweapon") else None

        defender_state = CombatantActionState(key="DEF")
        defender_state.dodge_active = self.check_melee_def_dodge.isChecked()
        defender_state.parry_active = self.check_melee_def_parry.isChecked()
        grappled = self.check_melee_grappled.isChecked()

        self.log("--- MELEE (TESTE OPOSTO) ---", color=COLORS["neon-teal"])

        # Bônus de Arte Marcial: aplica como ajuste ao valor de perícia, por ação.
        attacker_style = None
        defender_style = None
        if hasattr(self, "combo_melee_attacker_style"):
            attacker_style = self.combo_melee_attacker_style.currentData()
        if hasattr(self, "combo_melee_defender_style"):
            defender_style = self.combo_melee_defender_style.currentData()

        try:
            att_bonus = martial_arts_bonus(attacker_style, maneuver)  # type: ignore[arg-type]
        except Exception:
            att_bonus = 0
        if att_bonus:
            attacker_skill += int(att_bonus)
            self.log(f"Arte Marcial (Atacante): {attacker_style} => {att_bonus:+d}", color=COLORS["text-muted"])

        def_action = "dodge" if self.check_melee_def_dodge.isChecked() else ("block" if self.check_melee_def_parry.isChecked() else None)
        def_bonus = 0
        if def_action:
            try:
                def_bonus = martial_arts_bonus(defender_style, def_action)  # type: ignore[arg-type]
            except Exception:
                def_bonus = 0
        if def_bonus:
            defender_skill += int(def_bonus)
            self.log(f"Arte Marcial (Defensor): {defender_style} ({def_action}) => {def_bonus:+d}", color=COLORS["text-muted"])
        try:
            res = self.engine.resolve_melee_maneuver(
                maneuver=maneuver,  # type: ignore[arg-type]
                attacker_ref=attacker_ref,
                attacker_skill=attacker_skill,
                defender_ref=defender_ref,
                defender_defensive_skill=defender_skill,
                defender_state=defender_state,
                attacker_limb=limb,  # type: ignore[arg-type]
                attacker_tco=attacker_tco,
                cyberweapon_name=str(cyberweapon) if cyberweapon else None,
                grappled=grappled,
            )
        except Exception as e:
            self.log(f"Erro: {e}", color=COLORS["text-error"])
            return

        self.log(
            f"Atacante: 1d10={res.opposed.attacker_roll_1d10} => {res.opposed.attacker_total} | "
            f"Defensor: 1d10={res.opposed.defender_roll_1d10} => {res.opposed.defender_total} | "
            f"Margem: {res.opposed.margin:+d}",
            color=COLORS["text-muted"],
        )

        if not res.hit:
            self.log("Resultado: ERROU", color=COLORS["text-error"])
            return

        self._set_pending_resolution("melee")
        self.log("Resultado: ACERTO", color=COLORS["neon-orange"])
        if res.maneuver == "grapple":
            self.log("Imobilização: GRAPPLE estabelecido", color=COLORS["neon-yellow"])
            self.check_melee_grappled.setChecked(True)
            return

        if getattr(res, "damage_info", None) is not None:
            try:
                if res.damage_info.cyberweapon:
                    self.log(f"Ciberarma: {res.damage_info.cyberweapon}", color=COLORS["text-muted"])
                if int(res.damage_info.attacker_mtc) != 0:
                    self.log(
                        f"Mod de dano (TCO={res.damage_info.attacker_tco} -> MTC={res.damage_info.attacker_mtc:+d})",
                        color=COLORS["text-muted"],
                    )
                if bool(res.damage_info.ap_vs_sp_only):
                    self.log("AP vs SP: sim (na carne, dano normal)", color=COLORS["text-muted"])
                if bool(res.damage_info.ignore_armor):
                    self.log("Ignora armadura (dano direto na carne)", color=COLORS["text-muted"])
            except Exception:
                pass

        if res.damage > 0:
            self.log(f"Dano base: {res.damage}", color=COLORS["neon-yellow"])

            # Aplica dano na VÍTIMA (SP/ablação/BTM), reaproveitando a lógica do simulador.
            if hasattr(self, "spin_vit") and hasattr(self, "spin_hp_dmg") and hasattr(self, "armor_spins"):
                ignore_armor = bool(getattr(res.damage_info, "ignore_armor", False)) if getattr(res, "damage_info", None) else False
                ap_vs_sp_only = bool(getattr(res.damage_info, "ap_vs_sp_only", False)) if getattr(res, "damage_info", None) else False
                dot = getattr(res.damage_info, "dot", None) if getattr(res, "damage_info", None) else None

                vit_widget = self._spin_widget(self.spin_vit)
                btm_widget = self._spin_widget(self.spin_btm)
                current_total_damage = int(self._spin_value(self.spin_hp_dmg))
                target_bonus = 0
                target_stun_immune = False
                if self._active_target_combatant_index is not None and 0 <= self._active_target_combatant_index < len(self._combatants):
                    target_combatant = self._combatants[self._active_target_combatant_index]
                    target_bonus = int(getattr(target_combatant, "tco_bonus", 0) or 0)
                    target_stun_immune = bool(getattr(target_combatant, "stun_immune", False))
                effective_btm = self.engine.calculate_mtc_from_tco(int(vit_widget.value()) + int(target_bonus))

                def apply_final_damage(amount: int, *, label: str) -> bool:
                    nonlocal current_total_damage
                    if amount <= 0:
                        return False
                    current_total_damage += int(amount)
                    self._spin_widget(self.spin_hp_dmg).setValue(int(current_total_damage))

                    vit = vit_widget.value()
                    test_roll = self.engine.roll(1, 10)
                    effective_vit = self.engine.effective_resistance_vit(
                        vit,
                        total_damage=current_total_damage,
                        tco_bonus=target_bonus,
                    )
                    damage_penalty = self.engine.damage_penalty_from_total_damage(current_total_damage)
                    if damage_penalty:
                        self.log(
                            f"{label} | Penalidade por dano acumulado: -{damage_penalty} em REF e resistências",
                            color=COLORS["text-muted"],
                        )
                    if current_total_damage <= 12:
                        if self.engine.resolve_stun_check(vit, test_roll, total_damage=current_total_damage, tco_bonus=target_bonus, immune=target_stun_immune):
                            self.log(f"{label} | TESTE 1D10={test_roll} vs VIT={effective_vit}: ATORDOADO", color=COLORS["neon-yellow"])
                        else:
                            if target_stun_immune:
                                self.log(f"{label} | TESTE 1D10={test_roll} vs VIT={effective_vit}: IMUNE A ATORDOAMENTO/CHOQUE", color=COLORS["neon-yellow"])
                            else:
                                self.log(f"{label} | TESTE 1D10={test_roll} vs VIT={effective_vit}: OK", color=COLORS["text-muted"])
                        return False

                    mortal_level = self.engine.mortal_level_from_damage(current_total_damage)
                    mortal_level = 0 if mortal_level is None else mortal_level
                    target = self.engine.death_target_number(vit, mortal_level, total_damage=current_total_damage, tco_bonus=target_bonus)
                    outcome = self.engine.resolve_death_check(vit, mortal_level, test_roll, total_damage=current_total_damage, tco_bonus=target_bonus)
                    if outcome == "VIVO":
                        self.log(
                            f"{label} | TESTE MORTE 1D10={test_roll} < (VIT efetivo={effective_vit} - MORTAL={mortal_level})={target}: FORA DE COMBATE (VIVO)",
                            color=COLORS["neon-yellow"],
                        )
                        return True
                    self.log(
                        f"{label} | TESTE MORTE 1D10={test_roll} >= (VIT efetivo={effective_vit} - MORTAL={mortal_level})={target}: MORTO",
                        color=COLORS["neon-red"],
                    )
                    return True

                loc_name, _ = self.engine.get_location()
                self.log(f"Local: {loc_name}", color=COLORS["text-muted"])

                base_damage = int(res.damage)
                if ignore_armor:
                    penetrating = base_damage
                    self.log(f"Dano ignora armadura: {penetrating}", color=COLORS["neon-orange"])
                else:
                    sp_widget = self.armor_spins[loc_name]
                    current_sp = int(sp_widget.value())
                    effective_sp = (current_sp + 1) // 2 if ap_vs_sp_only else current_sp
                    sp_msg = f"(SP {current_sp} -> {effective_sp} AP)" if ap_vs_sp_only else f"(SP {current_sp})"
                    penetrating = base_damage - effective_sp
                    if penetrating > 0:
                        self.log(f"Armadura {sp_msg} PENETRADA! Sobra {penetrating}", color=COLORS["text-error"])
                        if current_sp > 0:
                            sp_widget.setValue(max(0, current_sp - 1))
                            self.log(f"Ablação em {loc_name}: SP {current_sp} -> {current_sp - 1}")
                    else:
                        self.log(f"Armadura {sp_msg} segurou.", color=COLORS["text-muted"])
                        penetrating = 0

                if penetrating > 0:
                    final_dmg = int(penetrating)
                    final_dmg -= int(btm_widget.value())
                    self.log(f"Redução BTM (-{btm_widget.value()}): {final_dmg}", color=COLORS["text-muted"])
                    if final_dmg <= 0:
                        final_dmg = 1
                        self.log("Dano mínimo (1).", color=COLORS["text-muted"])
                    if loc_name == "Cabeça":
                        final_dmg *= 2
                        self.log(f"HEADSHOT (x2): {final_dmg}", color=COLORS["neon-red"])

                    died_or_out = apply_final_damage(final_dmg, label=f"MELEE: DANO FINAL {final_dmg}")
                    self._sync_victim_panel_to_target_combatant()
                    if died_or_out:
                        self._clear_log_next_fire = True
                        self.reset_to_defaults()
                        return

                # Dano ao longo do tempo (ex.: lança-chamas)
                if dot is not None:
                    try:
                        self.log(f"DoT: {dot.dice_qty}D{dot.dice_sides}/{dot.divisor} por {dot.rounds} rodadas", color=COLORS["text-muted"])
                        for r in range(1, int(dot.rounds) + 1):
                            raw = int(self.engine.roll(int(dot.dice_qty), int(dot.dice_sides)))
                            dot_dmg = max(1, (raw + int(dot.divisor) - 1) // int(dot.divisor))
                            dot_final = int(dot_dmg) - int(btm_widget.value())
                            if dot_final <= 0:
                                dot_final = 1
                            died_or_out = apply_final_damage(dot_final, label=f"DoT R{r}: {dot_final}")
                            self._sync_victim_panel_to_target_combatant()
                            if died_or_out:
                                self._clear_log_next_fire = True
                                self.reset_to_defaults()
                                return
                    except Exception:
                        pass

        if res.maneuver == "throw":
            self.log("Efeito: DERRUBADO", color=COLORS["neon-yellow"])
            self.log("Atordoamento: teste com -2", color=COLORS["text-muted"])

    def open_weapon_editor(self):
        dialog = WeaponEditorDialog(self._weapon_store_path, self._weapons)
        if dialog.exec():
            # Sempre pega a lista atual do dialog (já persistida quando SALVAR/EXCLUIR)
            self._weapons = dialog.weapons()
            selected = dialog.selected_weapon()
            self._refresh_weapon_combo(select_name=selected.name if selected else None)

    def setup_target_panel(self) -> QWidget:
        group = QGroupBox("VÍTIMA")
        layout = QVBoxLayout()

        box_cover = QGroupBox("Cobertura")
        box_cover.setStyleSheet(f"""
            QGroupBox {{ 
                color: {COLORS['neon-teal']}; 
                border-color: {COLORS['border-teal']};
            }}
        """)
        layout_cover = QVBoxLayout()
        
        self.check_cover_active = QCheckBox("Alvo em Cobertura?")
        self.check_cover_active.toggled.connect(self.toggle_cover_inputs)
        
        self.spin_cover_sp = self.create_spin("SP da Cobertura:", 0, 100, 20)
        self.check_cover_partial = QCheckBox("Parcial (Só cobre Pernas)")
        
        layout_cover.addWidget(self.check_cover_active)
        layout_cover.addLayout(self.spin_cover_sp)
        layout_cover.addWidget(self.check_cover_partial)
        box_cover.setLayout(layout_cover)
        layout.addWidget(box_cover)
        
        layout.addSpacing(10)
        self.spin_tco = self.create_spin("TCO do Alvo:", 2, 20, 5)
        self.spin_vit = self.create_spin("VIT do Alvo:", 1, 20, 2)
        self.spin_btm = self.create_spin("MTC do Alvo (auto):", -2, 8, 0)
        self.spin_hp_dmg = self.create_spin("Dano acumulado:", 0, 1000, 0)
        layout.addLayout(self.spin_tco)
        layout.addLayout(self.spin_vit)
        layout.addLayout(self.spin_btm)
        layout.addLayout(self.spin_hp_dmg)

        # Trava de dano acumulado removida: não desabilita o botão.
        # Mantemos a atualização do botão para compatibilidade, mas ela não bloqueia mais.
        self._spin_widget(self.spin_hp_dmg).valueChanged.connect(self._update_attack_button_lock)

        # MTC é derivado de TCO pela tabela fornecida.
        tco_widget = self._spin_widget(self.spin_tco)
        vit_widget = self._spin_widget(self.spin_vit)
        mtc_widget = self._spin_widget(self.spin_btm)
        vit_widget.setEnabled(False)
        mtc_widget.setEnabled(False)

        def update_vit_mtc_from_tco():
            tco = tco_widget.value()
            try:
                vit_widget.blockSignals(True)
                vit_widget.setValue(int(tco))
            finally:
                vit_widget.blockSignals(False)
            mtc_widget.setValue(self.engine.calculate_mtc_from_tco(tco))

        tco_widget.valueChanged.connect(update_vit_mtc_from_tco)
        update_vit_mtc_from_tco()
        
        layout.addSpacing(10)
        armor_header = QHBoxLayout()
        armor_header.addWidget(QLabel("BLINDAGEM (SP ATUAL)"))
        
        btn_config_armor = QPushButton("CAMADAS")
        btn_config_armor.setStyleSheet(f"""
            QPushButton {{ 
                padding: 5px; 
                font-size: 10px;
                text-align: center;
                background-color: {COLORS['neon-red']};
                
            }}
        """)
        btn_config_armor.clicked.connect(self.open_armor_editor)
        armor_header.addWidget(btn_config_armor)
        
        layout.addLayout(armor_header)
        

        grid = QGridLayout()
        self.armor_spins = {} 
        
        labels_map = [
            ("Cabeça:", 0, 0, "Cabeça"),
            ("Torso:", 1, 0, "Torso"),
            ("Braço Dir:", 2, 0, "Braço Direito"),
            ("Braço Esq:", 3, 0, "Braço Esquerdo"),
            ("Perna Dir:", 4, 0, "Perna Direita"),
            ("Perna Esq:", 5, 0, "Perna Esquerda")
        ]
        
        for txt, r, c, key in labels_map:
            grid.addWidget(QLabel(txt), r, c)
            spin = QSpinBox()
            spin.setRange(0, 50)
            spin.setValue(0)
            grid.addWidget(spin, r, c+1)
            self.armor_spins[key] = spin
        
        layout.addLayout(grid)
        layout.addStretch()
        group.setLayout(layout)
        group.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)

        self.toggle_cover_inputs()

        self._update_attack_button_lock()

        return group

    def _update_attack_button_lock(self):
        pending = self._pending_resolution_kind is not None
        if hasattr(self, "btn_roll_to_hit"):
            self.btn_roll_to_hit.setEnabled(not pending)
        if hasattr(self, "btn_roll_melee"):
            self.btn_roll_melee.setEnabled(not pending)
        if hasattr(self, "btn_fire"):
            self.btn_fire.setEnabled(pending)

    def _set_pending_resolution(self, kind: str | None) -> None:
        self._pending_resolution_kind = kind
        self._update_attack_button_lock()

    def setup_log_panel(self) -> QWidget:
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.log_area = QTextEdit()
        self.log_area.setReadOnly(True)
        self.log_area.setFont(QFont("Consolas", 11))
        label = QLabel("Loteria de corpos")
        label.setStyleSheet(f"""
            color: {COLORS['neon-teal']}; 
        """)

        layout.addWidget(label)
        self.log_area.setStyleSheet(f"border: 1px solid {COLORS['border-primary']};")
        layout.addWidget(self.log_area, 1)

        container.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        return container

    def create_spin(self, text, min_val, max_val, def_val):
        layout = QHBoxLayout()
        label = QLabel(text)
        spin = QSpinBox()
        spin.setRange(min_val, max_val)
        spin.setValue(def_val)
        layout.addWidget(label)
        layout.addWidget(spin)
        return layout

    def _spin_value(self, spin_layout: QHBoxLayout) -> int:
        item = spin_layout.itemAt(1)
        if item is None:
            raise TypeError("Layout não contém item na posição esperada")
        widget = item.widget()
        if not isinstance(widget, QSpinBox):
            raise TypeError("Layout não contém QSpinBox na posição esperada")
        return widget.value()

    def _spin_widget(self, spin_layout: QHBoxLayout) -> QSpinBox:
        item = spin_layout.itemAt(1)
        if item is None:
            raise TypeError("Layout não contém item na posição esperada")
        widget = item.widget()
        if not isinstance(widget, QSpinBox):
            raise TypeError("Layout não contém QSpinBox na posição esperada")
        return widget

    def toggle_cover_inputs(self):
        enabled = self.check_cover_active.isChecked()
        self._spin_widget(self.spin_cover_sp).setEnabled(enabled)
        self.check_cover_partial.setEnabled(enabled)

    def reset_to_defaults(self):
        """Restaura valores padrão após morte, sem limpar o log.

        O log é limpo apenas ao iniciar um novo disparo (run_combat).
        """

        # Alvo
        self.check_cover_active.setChecked(False)
        self.check_cover_partial.setChecked(False)
        self._spin_widget(self.spin_cover_sp).setValue(0)
        self._spin_widget(self.spin_hp_dmg).setValue(0)
        # Regra: VIT = TCO
        self._spin_widget(self.spin_tco).setValue(2)

        for spin in self.armor_spins.values():
            spin.setValue(0)

        # Atirador
        self.check_ap.setChecked(False)
        self.check_pb.setChecked(False)
        self._spin_widget(self.spin_hits).setValue(0)
        self._spin_widget(self.spin_dice_qty).setValue(1)
        self._spin_widget(self.spin_dice_sides).setValue(6)
        self._spin_widget(self.spin_dmg_mod).setValue(0)

        self.toggle_cover_inputs()
        self._set_pending_resolution(None)
        self._update_attack_button_lock()


    def open_armor_editor(self):
        dialog = ArmorEditorDialog()
        if dialog.exec():
            new_values = dialog.get_calculated_armor()
            self.log(">>> REAJUSTANDO OS VALORES <<<", color=COLORS['neon-teal'])
            for loc, sp in new_values.items():
                if loc in self.armor_spins:
                    self.armor_spins[loc].setValue(sp)
                    self.log(f"{loc}: {sp} SP")
            self.log("---------------------------------------")
            # Persistir ablação/valores no alvo selecionado.
            self._sync_victim_panel_to_target_combatant()

    def run_combat(self):
        pending_kind = self._pending_resolution_kind
        if pending_kind is None:
            self.log("Rolar acerto ou melee antes do FUCK IT OFF.", color=COLORS['text-error'])
            return

        if pending_kind == "melee":
            self._set_pending_resolution(None)
            return

        # Pedido do usuário: log não reseta nunca, exceto no primeiro clique após uma morte.
        if self._clear_log_next_fire:
            self.log_area.clear()
            self._clear_log_next_fire = False
        self.log(">>> COMBATE INICIADO <<<\n", color=COLORS['neon-pink'])

        # Gasta munição apenas aqui (pedido do usuário).
        if self._selected_weapon is not None and int(self._selected_weapon.magazine_capacity) > 0:
            self._ensure_ammo_initialized_for_selected_weapon()
            bullets_to_spend = int(self._pending_bullets_to_spend) if self._pending_bullets_to_spend is not None else 1
            remaining = self._current_ammo_remaining() or 0
            if remaining < bullets_to_spend:
                self.log(
                    f"SEM MUNIÇÃO: precisa {bullets_to_spend}, restam {remaining}. Recarregue.",
                    color=COLORS["text-error"],
                )
                return
            self._set_current_ammo_remaining(remaining - bullets_to_spend)
            self._update_ammo_readout()
        self._pending_bullets_to_spend = None

        # Se o último roll foi Full Auto multi-alvos, aplica dano por alvo.
        plan = getattr(self, "_pending_full_auto_multi", None)
        if isinstance(plan, dict) and plan.get("hits_by_target"):
            dmg_dice = self._spin_value(self.spin_dice_qty)
            dmg_sides = self._spin_value(self.spin_dice_sides)
            dmg_mod = self._spin_value(self.spin_dmg_mod)

            is_ap = self.check_ap.isChecked()
            is_pb = self.check_pb.isChecked()

            has_cover = self.check_cover_active.isChecked()
            cover_sp_widget = self._spin_widget(self.spin_cover_sp)
            is_partial_cover = self.check_cover_partial.isChecked()

            called_shot_checkbox = self._mod_checks.get("called_shot") if hasattr(self, "_mod_checks") else None
            called_shot = bool(called_shot_checkbox.isChecked()) if called_shot_checkbox is not None else False
            forced_loc = self._aimed_location() if called_shot else None

            # Consome o plano agora.
            self._pending_full_auto_multi = None

            locations = ["Cabeça", "Torso", "Braço Direito", "Braço Esquerdo", "Perna Direita", "Perna Esquerda"]

            for tgt_idx in list(plan.get("targets", [])):
                if not (0 <= int(tgt_idx) < len(self._combatants)):
                    continue
                c = self._combatants[int(tgt_idx)]
                hits = int(plan.get("hits_by_target", {}).get(int(tgt_idx), 0))
                if hits <= 0:
                    self.log(f"--- {c.name}: 0 acertos ---", color=COLORS["text-muted"])
                    continue

                self.log(f"=== ALVO: {c.name} | ACERTOS: {hits} ===", color=COLORS["neon-teal"])

                sp_map = dict(c.normalized_sp(locations=locations))
                total_damage = int(getattr(c, "damage_accumulated", 0) or 0)
                vit = int(getattr(c, "tco", getattr(c, "vit", 5) or 5) or 5)
                target_bonus = int(getattr(c, "tco_bonus", 0) or 0)
                target_stun_immune = bool(getattr(c, "stun_immune", False))
                effective_btm = int(c.effective_mtc())
                limb_dmg_counter = {loc: 0 for loc in locations}

                for i in range(1, hits + 1):
                    self.log(f"--- TIRO #{i} ({c.name}) ---")

                    if is_pb:
                        raw_dmg = (dmg_dice * dmg_sides) + dmg_mod
                    else:
                        raw_dmg = self.engine.roll(dmg_dice, dmg_sides) + dmg_mod

                    if forced_loc is not None:
                        loc_name = str(forced_loc)
                        self.log(f"Acerto em: {loc_name} (MIRADO) (Dano Rolado: {raw_dmg})")
                    else:
                        loc_name, _ = self.engine.get_location()
                        self.log(f"Acerto em: {loc_name} (Dano Rolado: {raw_dmg})")

                    base_damage = int(raw_dmg)

                    if has_cover:
                        if not is_partial_cover or (is_partial_cover and "Perna" in loc_name):
                            current_cover_sp = int(cover_sp_widget.value())
                            if current_cover_sp <= 0:
                                self.log("Cobertura destruída!", color=COLORS["text-muted"])
                            else:
                                effective_cover_sp = (current_cover_sp + 1) // 2 if is_ap else current_cover_sp
                                cover_msg = f"(SP {current_cover_sp} -> {effective_cover_sp} AP)" if is_ap else f"(SP {current_cover_sp})"
                                dmg_after_cover = base_damage - effective_cover_sp
                                if dmg_after_cover > 0:
                                    self.log(f"Cobertura {cover_msg} PENETRADA! Passou {dmg_after_cover}.", color=COLORS["neon-orange"])
                                    cover_sp_widget.setValue(max(0, current_cover_sp - 1))
                                    base_damage = int(dmg_after_cover)
                                else:
                                    self.log("Cobertura segurou.", color=COLORS["text-muted"])
                                    base_damage = 0

                    if base_damage <= 0:
                        self.log("Nenhum dano chegou ao alvo.\n")
                        continue

                    current_sp = int(sp_map.get(loc_name, 0))
                    effective_sp = (current_sp + 1) // 2 if is_ap else current_sp
                    sp_msg = f"(SP {current_sp} -> {effective_sp} AP)" if is_ap else f"(SP {current_sp})"
                    penetrating = int(base_damage) - int(effective_sp)

                    blocked_by_sp = min(int(base_damage), int(effective_sp))
                    passed_sp = max(0, int(penetrating))
                    if blocked_by_sp > 0:
                        blocked_lvl = self.engine.format_wound_level(blocked_by_sp)
                        suffix = f" ({blocked_lvl})" if blocked_lvl else ""
                        self.log(f"SP barrou: {blocked_by_sp}{suffix}.", color=COLORS["text-muted"])
                    if passed_sp > 0:
                        passed_lvl = self.engine.format_wound_level(passed_sp)
                        suffix = f" ({passed_lvl})" if passed_lvl else ""
                        self.log(f"Passou do SP: {passed_sp}{suffix}.", color=COLORS["neon-orange"])

                    if penetrating <= 0:
                        self.log(f"Armadura {sp_msg} segurou.\n", color=COLORS["text-muted"])
                        continue

                    self.log(f"Armadura {sp_msg} PENETRADA! Sobra {penetrating}", color=COLORS["text-error"])
                    if current_sp > 0:
                        sp_map[loc_name] = max(0, int(current_sp) - 1)
                        self.log(f"Ablação em {loc_name}: SP {current_sp} -> {current_sp - 1}")

                    final_dmg = (int(penetrating) + 1) // 2 if is_ap else int(penetrating)
                    final_dmg -= int(effective_btm)
                    self.log(f"Redução BTM (-{effective_btm}): {final_dmg}")
                    if final_dmg <= 0:
                        final_dmg = 1
                        self.log("Dano mínimo (1).")
                    if loc_name == "Cabeça":
                        final_dmg *= 2
                        self.log(f"HEADSHOT (x2): {final_dmg}", color=COLORS["neon-red"])

                    total_damage += int(final_dmg)
                    limb_dmg_counter[loc_name] += int(final_dmg)
                    self.log(f"DANO FINAL: {final_dmg}\n")

                    test_roll = int(self.engine.roll(1, 10))
                    effective_vit = self.engine.effective_resistance_vit(
                        vit,
                        total_damage=total_damage,
                        tco_bonus=target_bonus,
                    )
                    damage_penalty = self.engine.damage_penalty_from_total_damage(total_damage)
                    if damage_penalty:
                        self.log(
                            f"Penalidade por dano acumulado: -{damage_penalty} em REF e resistências",
                            color=COLORS["text-muted"],
                        )
                    if total_damage <= 12:
                        if self.engine.resolve_stun_check(vit, test_roll, total_damage=total_damage, tco_bonus=target_bonus, immune=target_stun_immune):
                            self.log(f"TESTE 1D10={test_roll} vs VIT={effective_vit}: ATORDOADO", color=COLORS["neon-yellow"])
                        else:
                            if target_stun_immune:
                                self.log(f"TESTE 1D10={test_roll} vs VIT={effective_vit}: IMUNE A ATORDOAMENTO/CHOQUE", color=COLORS["neon-yellow"])
                            else:
                                self.log(f"TESTE 1D10={test_roll} vs VIT={effective_vit}: OK", color=COLORS["text-muted"])
                        continue

                    mortal_level = self.engine.mortal_level_from_damage(total_damage)
                    mortal_level = 0 if mortal_level is None else int(mortal_level)
                    target = self.engine.death_target_number(vit, mortal_level, total_damage=total_damage, tco_bonus=target_bonus)
                    outcome = self.engine.resolve_death_check(vit, mortal_level, test_roll, total_damage=total_damage, tco_bonus=target_bonus)
                    if outcome == "VIVO":
                        self.log(
                            f"TESTE MORTE 1D10={test_roll} < (VIT efetivo={effective_vit} - MORTAL={mortal_level})={target}: FORA DE COMBATE (VIVO)",
                            color=COLORS["neon-yellow"],
                        )
                    else:
                        self.log(
                            f"TESTE MORTE 1D10={test_roll} >= (VIT efetivo={effective_vit} - MORTAL={mortal_level})={target}: MORTO",
                            color=COLORS["neon-red"],
                        )
                    # Encerra disparos nesse alvo.
                    break

                # Persistir resultado no combatente.
                c.damage_accumulated = int(total_damage)
                c.sp_by_location = {loc: int(sp_map.get(loc, 0)) for loc in locations}

                # Mensagens de destruição de membros.
                for loc, dmg in limb_dmg_counter.items():
                    if loc not in ["Torso", "Cabeça"] and int(dmg) >= 8:
                        self.log(f"Vai precisar comprar um {loc} novo !", color=COLORS["neon-red"])
                        self.log(f"{loc} DESTRUÍDO", color=COLORS["neon-red"])
                if limb_dmg_counter.get("Cabeça", 0) >= 8:
                    self.log("SE FODEU CHOOM !", color=COLORS["neon-red"])

                status = self.engine.calculate_stun_mortal(int(total_damage))
                if status:
                    self.log(f"STATUS ({c.name}):\n{status}", color=COLORS["neon-yellow"])

            self._save_combatants()
            # Reflete no painel VÍTIMA se o alvo ativo foi afetado.
            try:
                if self._active_target_combatant_index is not None and self._active_target_combatant_index in list(plan.get("targets", [])):
                    self._populate_victim_panel_from_combatant(self._combatants[self._active_target_combatant_index])
            except Exception:
                pass
            self._set_pending_resolution(None)
            return
        
        hits = self._spin_value(self.spin_hits)
        dmg_dice = self._spin_value(self.spin_dice_qty)
        dmg_sides = self._spin_value(self.spin_dice_sides)
        dmg_mod = self._spin_value(self.spin_dmg_mod)
        
        is_ap = self.check_ap.isChecked()
        is_pb = self.check_pb.isChecked()

        if is_ap:
            self.log("AP ATIVO: contra SP (equiv. dano x2); na carne /2 (arred. pra cima)", color=COLORS['text-muted'])
        
        has_cover = self.check_cover_active.isChecked()
        cover_sp_widget = self._spin_widget(self.spin_cover_sp)
        is_partial_cover = self.check_cover_partial.isChecked()
        
        vit_widget = self._spin_widget(self.spin_vit)
        btm_widget = self._spin_widget(self.spin_btm)
        current_total_damage = self._spin_value(self.spin_hp_dmg)
        effective_btm = int(btm_widget.value())
        target_bonus = 0
        target_stun_immune = False
        if self._active_target_combatant_index is not None and 0 <= self._active_target_combatant_index < len(self._combatants):
            target_combatant = self._combatants[self._active_target_combatant_index]
            target_bonus = int(getattr(target_combatant, "tco_bonus", 0) or 0)
            target_stun_immune = bool(getattr(target_combatant, "stun_immune", False))
            effective_btm = int(target_combatant.effective_mtc())
        
        limb_dmg_counter = {k:0 for k in self.armor_spins.keys()}

        died = False
        
        for i in range(1, hits + 1):
            self.log(f"--- TIRO #{i} ---")
            
            if is_pb: raw_dmg = (dmg_dice * dmg_sides) + dmg_mod
            else: raw_dmg = self.engine.roll(dmg_dice, dmg_sides) + dmg_mod
            
            called_shot_checkbox = self._mod_checks.get("called_shot") if hasattr(self, "_mod_checks") else None
            if called_shot_checkbox is not None and called_shot_checkbox.isChecked():
                loc_name = self._aimed_location()
                self.log(f"Acerto em: {loc_name} (MIRADO) (Dano Rolado: {raw_dmg})")
            else:
                loc_name, _ = self.engine.get_location()
                self.log(f"Acerto em: {loc_name} (Dano Rolado: {raw_dmg})")

            base_damage = raw_dmg

            if has_cover:
                if not is_partial_cover or (is_partial_cover and "Perna" in loc_name):
                    current_cover_sp = cover_sp_widget.value()
                    if current_cover_sp <= 0:
                        self.log("Cobertura destruída!", color=COLORS['text-muted'])
                    else:
                        effective_cover_sp = (current_cover_sp + 1) // 2 if is_ap else current_cover_sp
                        cover_msg = f"(SP {current_cover_sp} -> {effective_cover_sp} AP)" if is_ap else f"(SP {current_cover_sp})"

                        dmg_after_cover = base_damage - effective_cover_sp
                        
                        if dmg_after_cover > 0:
                            self.log(f"Cobertura {cover_msg} PENETRADA! Passou {dmg_after_cover}.", color=COLORS['neon-orange'])
                            cover_sp_widget.setValue(max(0, current_cover_sp - 1))
                            base_damage = dmg_after_cover
                        else:
                            self.log("Cobertura segurou.", color=COLORS['text-muted'])
                            base_damage = 0

            if base_damage > 0:
                sp_widget = self.armor_spins[loc_name]
                current_sp = sp_widget.value()

                effective_sp = (current_sp + 1) // 2 if is_ap else current_sp
                sp_msg = f"(SP {current_sp} -> {effective_sp} AP)" if is_ap else f"(SP {current_sp})"
                penetrating = base_damage - effective_sp

                blocked_by_sp = min(base_damage, effective_sp)
                passed_sp = max(0, penetrating)
                if blocked_by_sp > 0:
                    blocked_lvl = self.engine.format_wound_level(blocked_by_sp)
                    suffix = f" ({blocked_lvl})" if blocked_lvl else ""
                    self.log(f"SP barrou: {blocked_by_sp}{suffix}.", color=COLORS['text-muted'])
                if passed_sp > 0:
                    passed_lvl = self.engine.format_wound_level(passed_sp)
                    suffix = f" ({passed_lvl})" if passed_lvl else ""
                    self.log(f"Passou do SP: {passed_sp}{suffix}.", color=COLORS['neon-orange'])
                
                if penetrating > 0:
                    self.log(f"Armadura {sp_msg} PENETRADA! Sobra {penetrating}", color=COLORS['text-error'])
                    if current_sp > 0:
                        sp_widget.setValue(max(0, current_sp - 1))
                        self.log(f"Ablação em {loc_name}: SP {current_sp} -> {current_sp - 1}")
                    
                    # AP: dano na carne é /2 com arredondamento pra cima.
                    final_dmg = (penetrating + 1) // 2 if is_ap else penetrating
                    final_dmg -= effective_btm
                    self.log(f"Redução BTM (-{effective_btm}): {final_dmg}")
                    
                    if final_dmg <= 0:
                        final_dmg = 1
                        self.log("Dano mínimo (1).")
                    
                    if loc_name == "Cabeça":
                        final_dmg *= 2
                        self.log(f"HEADSHOT (x2): {final_dmg}", color=COLORS['neon-red'])
                    
                    current_total_damage += final_dmg
                    limb_dmg_counter[loc_name] += final_dmg
                    self.log(f"DANO FINAL: {final_dmg}\n")

                    # Teste ao penetrar a armadura, conforme livro.
                    vit = vit_widget.value()
                    test_roll = self.engine.roll(1, 10)
                    effective_vit = self.engine.effective_resistance_vit(
                        vit,
                        total_damage=current_total_damage,
                        tco_bonus=target_bonus,
                    )
                    damage_penalty = self.engine.damage_penalty_from_total_damage(current_total_damage)
                    if damage_penalty:
                        self.log(
                            f"Penalidade por dano acumulado: -{damage_penalty} em REF e resistências",
                            color=COLORS['text-muted'],
                        )

                    if current_total_damage <= 12:
                        # Até Crítico 4 (12 ou menos): teste de atordoamento.
                        if self.engine.resolve_stun_check(vit, test_roll, total_damage=current_total_damage, tco_bonus=target_bonus, immune=target_stun_immune):
                            self.log(f"TESTE 1D10={test_roll} vs VIT={effective_vit}: ATORDOADO", color=COLORS['neon-yellow'])
                        else:
                            if target_stun_immune:
                                self.log(f"TESTE 1D10={test_roll} vs VIT={effective_vit}: IMUNE A ATORDOAMENTO/CHOQUE", color=COLORS['neon-yellow'])
                            else:
                                self.log(f"TESTE 1D10={test_roll} vs VIT={effective_vit}: OK", color=COLORS['text-muted'])
                    else:
                        # Mortal-0 ou mais (13+): teste contra morte.
                        mortal_level = self.engine.mortal_level_from_damage(current_total_damage)
                        mortal_level = 0 if mortal_level is None else mortal_level
                        target = self.engine.death_target_number(vit, mortal_level, total_damage=current_total_damage, tco_bonus=target_bonus)
                        outcome = self.engine.resolve_death_check(vit, mortal_level, test_roll, total_damage=current_total_damage, tco_bonus=target_bonus)
                        if outcome == "VIVO":
                            self.log(
                                f"TESTE MORTE 1D10={test_roll} < (VIT efetivo={effective_vit} - MORTAL={mortal_level})={target}: FORA DE COMBATE (VIVO)",
                                color=COLORS['neon-yellow'],
                            )
                        else:
                            self.log(
                                f"TESTE MORTE 1D10={test_roll} >= (VIT efetivo={effective_vit} - MORTAL={mortal_level})={target}: MORTO",
                                color=COLORS['neon-red'],
                            )
                            died = True

                        # Fora de combate/morte: encerra a simulação de disparos.
                        break
                else:
                    self.log(f"Armadura {sp_msg} segurou.\n", color=COLORS['text-muted'])
            else:
                self.log("Nenhum dano chegou ao alvo.\n")

        if died:
            # Persiste dano/ablação antes de resetar UI.
            self._spin_widget(self.spin_hp_dmg).setValue(current_total_damage)
            self._sync_victim_panel_to_target_combatant()
            # Pedido do usuário: se morrer, limpa tela e volta aos padrões.
            self._clear_log_next_fire = True
            self.reset_to_defaults()
            return

        self.log("=== RELATÓRIO DO INCIDENTE ===", color=COLORS['neon-teal'])
        self._spin_widget(self.spin_hp_dmg).setValue(current_total_damage)
        self.log(f"Dano Total: {current_total_damage}")

        # Persiste dano e ablação no alvo da CENA (se houver).
        self._sync_victim_panel_to_target_combatant()
        self._set_pending_resolution(None)
        
        for loc, dmg in limb_dmg_counter.items():
            if loc not in ["Torso", "Cabeça"] and dmg >= 8:
                     self.log(f"Vai precisar comprar um {loc} novo !", color=COLORS['neon-red'])
                     self.log(f"{loc} DESTRUÍDO", color=COLORS['neon-red'])
        if limb_dmg_counter["Cabeça"] >= 8:
            self.log("CABEÇA DESTRUÍDA", color=COLORS['neon-red'])
            
        status = self.engine.calculate_stun_mortal(current_total_damage)
        if status:
            self.log(f"STATUS:\n{status}", color=COLORS['neon-yellow'])

        self._set_pending_resolution(None)

    def log(self, text, color=None):
        if color is None:
            color = COLORS['neon-teal']
        self.log_area.append(f'<span style="color:{color}">{text}</span>')