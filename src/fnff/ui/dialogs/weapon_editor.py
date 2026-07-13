import json
import pathlib

from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from fnff.core.engine import (
    WeaponProfile,
    parse_damage_notation,
    weapon_class_from_type_code,
)
from fnff.core.json_fixtures import (
    validate_weapon_store_payload,
    weapon_profile_from_dict,
    weapon_profile_to_dict,
)
from fnff.styles.palette import COLORS


def _weapon_to_dict(w: WeaponProfile) -> dict:
    return weapon_profile_to_dict(w)


def _dict_to_weapon(d: dict) -> WeaponProfile:
    return weapon_profile_from_dict(d)


class WeaponEditorDialog(QDialog):
    def __init__(self, store_path: pathlib.Path, weapons: list[WeaponProfile]):
        super().__init__()
        self.setWindowTitle("Arsenal (Armas)")
        self.resize(820, 520)
        self._store_path = store_path
        self._weapons: list[WeaponProfile] = list(weapons)
        self._selected: WeaponProfile | None = None

        self.setStyleSheet(self._stylesheet())

        root = QHBoxLayout()
        self.setLayout(root)

        # Lista
        left = QVBoxLayout()
        root.addLayout(left, 1)

        self.list_weapons = QListWidget()
        self.list_weapons.currentRowChanged.connect(self._load_selected_into_form)
        left.addWidget(QLabel("Armas cadastradas"))
        left.addWidget(self.list_weapons, 1)

        btn_row = QHBoxLayout()
        self.btn_new = QPushButton("NOVA")
        self.btn_new.clicked.connect(self._new_weapon)
        self.btn_delete = QPushButton("EXCLUIR")
        self.btn_delete.clicked.connect(self._delete_weapon)
        btn_row.addWidget(self.btn_new)
        btn_row.addWidget(self.btn_delete)
        left.addLayout(btn_row)

        # Form
        right = QVBoxLayout()
        root.addLayout(right, 2)

        right.addWidget(QLabel("Editar arma"))
        form = QGridLayout()
        right.addLayout(form)

        r = 0
        form.addWidget(QLabel("Nome"), r, 0)
        self.in_name = QLineEdit()
        form.addWidget(self.in_name, r, 1)
        r += 1

        form.addWidget(QLabel("Tipo"), r, 0)
        self.in_type = QComboBox()
        self.in_type.addItem("P / Pistol (Pistola)", "P")
        self.in_type.addItem("SM / SMG (Submetralhadora / Submachinegun)", "SMG")
        self.in_type.addItem("ESP / SHT (Espingarda / Shotgun)", "SG")
        self.in_type.addItem("FUZ / RIF (Fuzil de assalto / Assault Rifle)", "FUZ")
        self.in_type.addItem("ArPe / HVY (Armas pesadas / Heavy Weapons)", "ArPes")
        self.in_type.addItem("ArBra (Armas Brancas)", "ArBra")
        self.in_type.addItem("ArExo (Armas Exóticas)", "ArExo")
        form.addWidget(self.in_type, r, 1)
        r += 1

        form.addWidget(QLabel("Precisão (-3..+3)"), r, 0)
        self.in_accuracy = QSpinBox()
        self.in_accuracy.setRange(-3, 3)
        self.in_accuracy.setValue(0)
        form.addWidget(self.in_accuracy, r, 1)
        r += 1

        form.addWidget(QLabel("Ocultamento"), r, 0)
        self.in_concealment = QComboBox()
        self.in_concealment.addItem("B / P (Bolso / Pocket)", "B")
        self.in_concealment.addItem("J (Jaqueta / Jacket)", "J")
        self.in_concealment.addItem("S / L (Sobretudo / Long Coat)", "S")
        self.in_concealment.addItem("N / N (Não pode / Can't be)", "N")
        form.addWidget(self.in_concealment, r, 1)
        r += 1

        form.addWidget(QLabel("Disponibilidade"), r, 0)
        self.in_availability = QComboBox()
        self.in_availability.addItem("E (Excelente / Excellent)", "E")
        self.in_availability.addItem("C (Comum / Common)", "C")
        self.in_availability.addItem("F (Fraca / Poor)", "F")
        self.in_availability.addItem("R (Rara / Rare)", "R")
        form.addWidget(self.in_availability, r, 1)
        r += 1

        form.addWidget(QLabel("Dano (XdY+Z)"), r, 0)
        self.in_damage = QLineEdit()
        self.in_damage.setPlaceholderText("Ex: 2D6+3")
        form.addWidget(self.in_damage, r, 1)
        r += 1

        form.addWidget(QLabel("Tipo de munição"), r, 0)
        self.in_ammo = QLineEdit()
        self.in_ammo.setPlaceholderText("Ex: 10mm")
        form.addWidget(self.in_ammo, r, 1)
        r += 1

        form.addWidget(QLabel("Alcance (m)"), r, 0)
        self.in_range = QSpinBox()
        self.in_range.setRange(1, 2000)
        self.in_range.setValue(50)
        form.addWidget(self.in_range, r, 1)
        r += 1

        form.addWidget(QLabel("Pente (disparos)"), r, 0)
        self.in_mag = QSpinBox()
        self.in_mag.setRange(0, 500)
        self.in_mag.setValue(0)
        form.addWidget(self.in_mag, r, 1)
        r += 1

        form.addWidget(QLabel("Cadência (auto/turno)"), r, 0)
        self.in_rof = QSpinBox()
        self.in_rof.setRange(0, 200)
        self.in_rof.setValue(0)
        form.addWidget(self.in_rof, r, 1)
        r += 1

        form.addWidget(QLabel("Confiabilidade"), r, 0)
        self.in_rel = QComboBox()
        self.in_rel.addItem("MC (Muito Confiável / Very Reliable)", "MC")
        self.in_rel.addItem("C (Confiável / Standard)", "C")
        self.in_rel.addItem("PC (Pouco Confiável / Unreliable)", "PC")
        form.addWidget(self.in_rel, r, 1)
        r += 1

        # Botões
        btns = QHBoxLayout()
        self.btn_save = QPushButton("SALVAR")
        self.btn_save.clicked.connect(self._save_weapon)
        self.btn_use = QPushButton("USAR")
        self.btn_use.clicked.connect(self._use_selected)
        self.btn_cancel = QPushButton("CANCELAR")
        self.btn_cancel.clicked.connect(self.reject)
        btns.addWidget(self.btn_save)
        btns.addWidget(self.btn_use)
        btns.addWidget(self.btn_cancel)
        right.addLayout(btns)

        self._refresh_list(select_index=0 if self._weapons else -1)

    def _stylesheet(self) -> str:
        return f"""
            QDialog {{
                background-color: {COLORS['bg']};
                color: {COLORS['text-primary']};
                font-family: Consolas;
            }}
            QLabel {{
                color: {COLORS['text-primary']};
            }}
            QLineEdit, QSpinBox, QComboBox, QListWidget {{
                background-color: {COLORS['bg-dark']};
                color: {COLORS['text-primary']};
                border: 1px solid {COLORS['border-primary']};
                padding: 4px;
            }}
            QPushButton {{
                background-color: {COLORS['neon-red']};
                border: 1px solid {COLORS['neon-red']};
                color: {COLORS['bg']};
                padding: 8px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {COLORS['neon-pink']};
                border: 1px solid {COLORS['neon-pink']};
            }}
        """

    def weapons(self) -> list[WeaponProfile]:
        return list(self._weapons)

    def selected_weapon(self) -> WeaponProfile | None:
        return self._selected

    def _refresh_list(self, *, select_index: int) -> None:
        self.list_weapons.clear()
        for w in self._weapons:
            self.list_weapons.addItem(w.name)
        if 0 <= select_index < len(self._weapons):
            self.list_weapons.setCurrentRow(select_index)

    def _new_weapon(self) -> None:
        self.list_weapons.setCurrentRow(-1)
        self.in_name.setText("")
        self.in_type.setCurrentIndex(0)
        self.in_accuracy.setValue(0)
        self.in_concealment.setCurrentIndex(1)
        self.in_availability.setCurrentIndex(1)
        self.in_damage.setText("1D6")
        self.in_ammo.setText("")
        self.in_range.setValue(50)
        self.in_mag.setValue(0)
        self.in_rof.setValue(0)
        self.in_rel.setCurrentIndex(1)

    def _delete_weapon(self) -> None:
        idx = self.list_weapons.currentRow()
        if idx < 0 or idx >= len(self._weapons):
            return
        del self._weapons[idx]
        self._persist()
        self._refresh_list(select_index=min(idx, len(self._weapons) - 1))

    def _load_selected_into_form(self, idx: int) -> None:
        if idx < 0 or idx >= len(self._weapons):
            return
        w = self._weapons[idx]
        self.in_name.setText(w.name)
        self._set_combo_by_data(self.in_type, w.type_code)
        self.in_accuracy.setValue(w.accuracy)
        self._set_combo_by_data(self.in_concealment, w.concealment)
        self._set_combo_by_data(self.in_availability, w.availability)
        dmg = w.damage
        mod = f"+{dmg.modifier}" if dmg.modifier > 0 else (f"{dmg.modifier}" if dmg.modifier < 0 else "")
        self.in_damage.setText(f"{dmg.dice_qty}D{dmg.dice_sides}{mod}")
        self.in_ammo.setText(w.ammo_type)
        self.in_range.setValue(int(getattr(w, "weapon_range_m", 50)))
        self.in_mag.setValue(w.magazine_capacity)
        self.in_rof.setValue(w.cadence_full_auto)
        self._set_combo_by_data(self.in_rel, w.reliability)

    def _set_combo_by_data(self, combo: QComboBox, data: str) -> None:
        for i in range(combo.count()):
            if combo.itemData(i) == data:
                combo.setCurrentIndex(i)
                return

    def _read_form(self) -> WeaponProfile:
        name = self.in_name.text().strip()
        if not name:
            raise ValueError("Nome é obrigatório")
        type_code = self.in_type.currentData()
        accuracy = int(self.in_accuracy.value())
        concealment = self.in_concealment.currentData()
        availability = self.in_availability.currentData()
        damage = parse_damage_notation(self.in_damage.text())
        ammo = self.in_ammo.text().strip()
        weapon_range_m = int(self.in_range.value())
        mag = int(self.in_mag.value())
        rof = int(self.in_rof.value())
        rel = self.in_rel.currentData()
        return WeaponProfile(
            name=name,
            type_code=type_code,
            weapon_class=weapon_class_from_type_code(type_code),
            accuracy=accuracy,
            concealment=concealment,
            availability=availability,
            damage=damage,
            ammo_type=ammo,
            weapon_range_m=weapon_range_m,
            magazine_capacity=mag,
            cadence_full_auto=rof,
            reliability=rel,
        )

    def _save_weapon(self) -> None:
        try:
            w = self._read_form()
        except Exception as e:
            QMessageBox.critical(self, "Erro", str(e))
            return

        idx = self.list_weapons.currentRow()
        if idx < 0 or idx >= len(self._weapons):
            # Novo
            self._weapons.append(w)
            idx = len(self._weapons) - 1
        else:
            self._weapons[idx] = w

        # Ordena por nome pra facilitar achar
        self._weapons.sort(key=lambda x: x.name.lower())
        self._persist()
        # Re-seleciona pelo nome
        for i, ww in enumerate(self._weapons):
            if ww.name == w.name:
                self._refresh_list(select_index=i)
                break

    def _use_selected(self) -> None:
        idx = self.list_weapons.currentRow()
        if idx < 0 or idx >= len(self._weapons):
            QMessageBox.information(self, "Arma", "Selecione uma arma na lista")
            return
        self._selected = self._weapons[idx]
        self.accept()

    def _persist(self) -> None:
        self._store_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "weapons": [_weapon_to_dict(w) for w in self._weapons],
        }
        errors = validate_weapon_store_payload(payload)
        if errors:
            raise ValueError("; ".join(errors))
        self._store_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def load_weapons(store_path: pathlib.Path) -> list[WeaponProfile]:
    if not store_path.exists():
        return []
    try:
        data = json.loads(store_path.read_text(encoding="utf-8"))
    except Exception:
        return []

    if validate_weapon_store_payload(data):
        weapons_raw = data.get("weapons", []) if isinstance(data, dict) else []
    else:
        weapons_raw = data.get("weapons", []) if isinstance(data, dict) else []

    weapons = []
    for w in weapons_raw:
        try:
            weapons.append(_dict_to_weapon(w))
        except Exception:
            continue
    return weapons


def save_weapons(store_path: pathlib.Path, weapons: list[WeaponProfile]) -> None:
    store_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "weapons": [_weapon_to_dict(w) for w in weapons],
    }
    errors = validate_weapon_store_payload(payload)
    if errors:
        raise ValueError("; ".join(errors))
    store_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
