from PyQt6.QtWidgets import QDialog, QVBoxLayout, QGridLayout, QGroupBox, QLabel, QSpinBox, QPushButton, QWidget, QSizePolicy
from PyQt6.QtCore import Qt
from fnff.core.engine import FNFFEngine
from fnff.styles.palette import COLORS

class ArmorEditorDialog(QDialog):
    def __init__(self, parent_data=None):
        super().__init__()
        self.setWindowTitle("Oficina de Armaduras (Stacking Rules)")
        self.resize(600, 500)
        self.engine = FNFFEngine()
        self.result_data = {}
        self.setStyleSheet(self.get_stylesheet())
        

        layout = QVBoxLayout()
        self.setLayout(layout)
        
        grid = QGridLayout()
        self.inputs = {}
        
        locations = ["Cabeça", "Torso", "Braço Direito", "Braço Esquerdo", "Perna Direita", "Perna Esquerda"]
        
        for i, loc in enumerate(locations):
            group = QGroupBox(loc)
            vbox = QVBoxLayout()
            
            layer_spins = []
            layers = ["Interna", "Média", "Externa"]
            for l in layers:
                row = QVBoxLayout()
                row.addWidget(QLabel(f"Camada {l}:"))
                spin = QSpinBox()
                spin.setRange(0, 50)
                spin.setSuffix(" SP")
                row.addWidget(spin)
                vbox.addLayout(row)
                layer_spins.append(spin)
                
            lbl_total = QLabel("Total: 0 SP")
            lbl_total.setStyleSheet(f"color: {COLORS['text-primary']}; font-weight: bold;")
            vbox.addWidget(lbl_total)
            
            updater = self.make_updater(layer_spins, lbl_total)
            for s in layer_spins:
                s.valueChanged.connect(updater)
            
            self.inputs[loc] = {"spins": layer_spins, "label": lbl_total}
            
            group.setLayout(vbox)
            grid.addWidget(group, i // 2, i % 2)
            
        layout.addLayout(grid)
        
        btn_save = QPushButton("ESCREVE ISSO AÍ !")
        btn_save.clicked.connect(self.accept)
        layout.addWidget(btn_save)

    def get_stylesheet(self):
        return f"""
            QDialog {{ 
                background-color: {COLORS['bg']}; 
                color: {COLORS['text-primary']}; 
                font-family: Consolas; 
            }}
            QGroupBox {{ 
                border: 1px solid {COLORS['border-teal']}; 
                font-weight: bold; 
                margin-top: 10px;
                color: {COLORS['text-primary']};
            }}
            QGroupBox::title {{ 
                subcontrol-origin: margin; 
                top: -5px; 
                left: 10px; 
                color: {COLORS['neon-teal']}; 
            }}
            QLabel {{ 
                color: {COLORS['text-primary']}; 
            }}
            QSpinBox {{ 
                background-color: {COLORS['bg-dark']}; 
                color: {COLORS['text-primary']}; 
                border: 1px solid {COLORS['border-primary']};
                padding: 3px; 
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
                color: {COLORS['bg']}; 
                border: 1px solid {COLORS['neon-pink']};
            }}

            @scanline-light {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 rgb(255, 255, 255),
                    stop:0.5 rgb(255, 255, 255),
                    stop:1 rgb(255, 255, 255);
            }}
        """

    def make_updater(self, spins, label):
        return lambda: self.update_local_total(spins, label)

    def update_local_total(self, spins, label):
        values = [s.value() for s in spins]
        total = self.engine.calculate_stacked_sp(values)
        label.setText(f"Total: {total} SP")

    def get_calculated_armor(self):
        final_map = {}
        for loc, data in self.inputs.items():
            values = [s.value() for s in data["spins"]]
            final_map[loc] = self.engine.calculate_stacked_sp(values)
        return final_map