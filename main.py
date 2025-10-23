# main.py
import sys
import os
import uuid
import functools
from dotenv import load_dotenv

from PySide6.QtCore import (Qt, Slot, QThreadPool)
from PySide6.QtGui import (QAction, QActionGroup, QColor, QFont)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QTextBrowser, QSplitter, QTabWidget, QPushButton,
    QMessageBox, QInputDialog, QCheckBox, QMenuBar, QStackedWidget,
    QLabel, QLineEdit, QStyleFactory, QDialog, QColorDialog, QDialogButtonBox,
    QFileDialog, QScrollBar
)

from model import ApplicationModel
from initialstory import CONST_INITIAL_STORY

class ColorConfigDialog(QDialog):
    def __init__(self, current_colors, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Configure Preview Colors")
        self.new_colors = current_colors.copy()

        layout = QVBoxLayout(self)
        form_layout = QHBoxLayout()

        self.color_buttons = {}
        for name, key in [("Quotes", "quote"), ("Italics", "italic"), ("Default Text", "default")]:
            btn = QPushButton(name)
            btn.setStyleSheet(f"background-color: {self.new_colors[key]}")
            btn.clicked.connect(functools.partial(self.pick_color, key, btn))
            form_layout.addWidget(btn)
            self.color_buttons[key] = btn
        
        layout.addLayout(form_layout)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def pick_color(self, key, btn):
        color = QColorDialog.getColor(QColor(self.new_colors[key]), self)
        if color.isValid():
            self.new_colors[key] = color.name()
            btn.setStyleSheet(f"background-color: {self.new_colors[key]}")

    def get_colors(self):
        return self.new_colors

class ContextTab(QWidget):
    def __init__(self, tab_id, title, is_deletable, model, parent=None):
        super().__init__(parent)
        self.tab_id = tab_id
        self.model = model
        layout = QVBoxLayout(self); layout.setContentsMargins(5, 5, 5, 5); layout.setSpacing(5)
        toolbar_layout = QHBoxLayout()
        self.wrap_checkbox = QCheckBox("Text Wrap"); self.render_checkbox = QCheckBox("Render Markdown")
        toolbar_layout.addWidget(self.wrap_checkbox); toolbar_layout.addWidget(self.render_checkbox); toolbar_layout.addStretch()
        if is_deletable:
            delete_button = QPushButton("Delete Tab"); delete_button.clicked.connect(self.delete_tab)
            toolbar_layout.addWidget(delete_button)
        layout.addLayout(toolbar_layout)
        self.stack = QStackedWidget()
        self.editor = QTextEdit(); self.editor.setAcceptRichText(False)
        self.renderer = QTextBrowser()
        self.stack.addWidget(self.editor); self.stack.addWidget(self.renderer)
        layout.addWidget(self.stack)
        self.wrap_checkbox.toggled.connect(self.toggle_wrap); self.render_checkbox.toggled.connect(self.toggle_render)
        self.editor.textChanged.connect(self.on_text_changed)
        self.wrap_checkbox.setChecked(True)

    def set_content(self, content):
        is_blocked = self.editor.blockSignals(True); self.editor.setPlainText(content); self.editor.blockSignals(is_blocked)
        self.update_renderer()
    def on_text_changed(self): self.model.update_tab_content(self.tab_id, self.editor.toPlainText())
    def toggle_wrap(self, checked): self.editor.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth if checked else QTextEdit.LineWrapMode.NoWrap)
    def toggle_render(self, checked): self.stack.setCurrentWidget(self.renderer if checked else self.editor)
    def update_renderer(self): self.renderer.setHtml(self.model.markdown_to_html(self.editor.toPlainText()))
    def delete_tab(self):
        if QMessageBox.question(self, "Confirm Deletion", f"Delete '{self.model.get_tab_title(self.tab_id)}'?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.model.delete_tab(self.tab_id)

class MainWindow(QMainWindow):
    def __init__(self, app_instance):
        super().__init__()
        self.app = app_instance; self.setWindowTitle("Tandem Narrative Writer"); self.setGeometry(100, 100, 1400, 900)
        self.model = ApplicationModel(); self.thread_pool = QThreadPool()
        self._is_scrolling = False; self.story_scrollbars = []
        self._setup_ui(); self._connect_signals()
        self.model.load_initial_story(); self.model.update_preview_colors({}); self.update_story_preview(self.model.markdown_to_html(CONST_INITIAL_STORY))

    def _setup_ui(self):
        self.create_menu(); central_widget = QWidget(); self.setCentralWidget(central_widget); main_layout = QHBoxLayout(central_widget)
        splitter = QSplitter(Qt.Orientation.Horizontal); main_layout.addWidget(splitter)
        editor_panel = QWidget(); editor_layout = QVBoxLayout(editor_panel); editor_layout.setContentsMargins(0,0,0,0)
        self.main_tab_widget = QTabWidget(); self.main_tab_widget.setTabsClosable(False)
        self.gemini_tab = QWidget(); gemini_layout = QVBoxLayout(self.gemini_tab); self.chat_log = QTextBrowser(); gemini_layout.addWidget(self.chat_log)
        input_layout = QHBoxLayout(); self.chat_input = QLineEdit(); self.chat_input.setPlaceholderText("Type your request..."); self.send_button = QPushButton("Send")
        input_layout.addWidget(self.chat_input); input_layout.addWidget(self.send_button); gemini_layout.addLayout(input_layout)
        self.main_tab_widget.addTab(self.gemini_tab, "Gemini")
        self.add_tab_button = QPushButton("+"); self.add_tab_button.setFixedSize(28, 28); self.main_tab_widget.setCornerWidget(self.add_tab_button, Qt.Corner.TopRightCorner)
        editor_layout.addWidget(self.main_tab_widget); splitter.addWidget(editor_panel)
        preview_panel = QWidget(); preview_layout = QVBoxLayout(preview_panel); preview_layout.addWidget(QLabel("Live Story Preview"))
        self.story_preview = QTextBrowser(); preview_layout.addWidget(self.story_preview); splitter.addWidget(preview_panel)
        splitter.setSizes([700, 700]); self.status_label = QLabel("Ready"); self.statusBar().addWidget(self.status_label)

    def create_menu(self):
        menu = self.menuBar()
        # File Menu
        file_menu = menu.addMenu("&File")
        new_action = QAction("New Project", self)
        new_action.setShortcut("Ctrl+N")
        new_action.triggered.connect(self.new_project)
        file_menu.addAction(new_action)

        load_action = QAction("Load Project...", self)
        load_action.setShortcut("Ctrl+O")
        load_action.triggered.connect(self.load_project)
        file_menu.addAction(load_action)

        save_action = QAction("Save Project...", self)
        save_action.setShortcut("Ctrl+S")
        save_action.triggered.connect(self.save_project)
        file_menu.addAction(save_action)

        file_menu.addSeparator()

        export_action = QAction("Export Active Tab as Markdown...", self)
        export_action.setShortcut("Ctrl+E")
        export_action.triggered.connect(self.export_active_tab)
        file_menu.addAction(export_action)

        file_menu.addSeparator()

        quit_action = QAction("Quit", self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        # View Menu
        view_menu = menu.addMenu("&View")
        font_menu = view_menu.addMenu("Font Size")

        inc_action = QAction("Increase", self)
        inc_action.setShortcut("Ctrl++")
        inc_action.triggered.connect(self.increase_font)
        font_menu.addAction(inc_action)

        dec_action = QAction("Decrease", self)
        dec_action.setShortcut("Ctrl+-")
        dec_action.triggered.connect(self.decrease_font)
        font_menu.addAction(dec_action)

        reset_action = QAction("Reset", self)
        reset_action.setShortcut("Ctrl+0")
        reset_action.triggered.connect(self.reset_font)
        font_menu.addAction(reset_action)

        config_colors_action = QAction("Configure Preview Colors...", self)
        config_colors_action.triggered.connect(self.configure_colors)
        view_menu.addAction(config_colors_action)

        theme_menu = view_menu.addMenu("Theme")
        style_menu = theme_menu.addMenu("Style")
        style_group = QActionGroup(self)
        for name in ['Fusion', 'windows11', 'windowsvista', 'Windows']:
            if name in QStyleFactory.keys():
                action = QAction(name, self, checkable=True)
                action.setChecked(name == self.model.current_style)
                action.triggered.connect(lambda c, s=name: self.set_style(s) if c else None)
                style_group.addAction(action)
                style_menu.addAction(action)

        color_menu = theme_menu.addMenu("Color Scheme")
        color_group = QActionGroup(self)
        for name in ['Auto', 'Light', 'Dark']:
            action = QAction(name, self, checkable=True)
            action.setChecked(name == self.model.current_color_scheme)
            action.triggered.connect(lambda c, s=name: self.set_color_scheme(s) if c else None)
            color_group.addAction(action)
            color_menu.addAction(action)

        # Help Menu
        help_menu = menu.addMenu("&Help")
        about_action = QAction("About", self)
        about_action.triggered.connect(self.show_about_dialog)
        help_menu.addAction(about_action)

    def _connect_signals(self):
        self.model.tabs_changed.connect(self.rebuild_tabs); self.model.story_preview_updated.connect(self.update_story_preview); self.model.chat_updated.connect(self.update_chat_log)
        self.model.status_updated.connect(self.update_status); self.model.error_occurred.connect(self.show_error_message); self.model.preview_style_updated.connect(self.apply_preview_style)
        self.add_tab_button.clicked.connect(self.add_new_tab); self.send_button.clicked.connect(self.send_message); self.chat_input.returnPressed.connect(self.send_message)
        self.app.styleHints().colorSchemeChanged.connect(self.system_color_scheme_changed)

    # --- Menu Action Handlers ---
    def new_project(self):
        if QMessageBox.question(self, "New Project", "Discard current changes?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes: self.model.new_project()
    def load_project(self):
        if QMessageBox.question(self, "Load Project", "Discard current changes?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            path, _ = QFileDialog.getOpenFileName(self, "Load Project", "", "JSON Files (*.json)");
            if path: self.model.load_project(path)
    def save_project(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save Project", "", "JSON Files (*.json)");
        if path: self.model.save_project(path)
    def export_active_tab(self):
        widget = self.main_tab_widget.currentWidget()
        if isinstance(widget, ContextTab): self.model.export_tab_by_id(widget.tab_id)
        else: self.model.error_occurred.emit("Cannot export the Gemini chat tab.")
    def increase_font(self): self._change_font_size(1)
    def decrease_font(self): self._change_font_size(-1)
    def reset_font(self): font = QFont(); self.app.setFont(font)
    def _change_font_size(self, delta): font = self.app.font(); font.setPointSize(font.pointSize() + delta); self.app.setFont(font)
    def configure_colors(self):
        dialog = ColorConfigDialog(self.model.preview_colors, self)
        if dialog.exec(): self.model.update_preview_colors(dialog.get_colors())
    def set_style(self, name): self.app.setStyle(name); self.model.current_style = name
    def set_color_scheme(self, name):
        self.model.current_color_scheme = name
        scheme = Qt.ColorScheme.Unknown if name == 'Auto' else Qt.ColorScheme.Light if name == 'Light' else Qt.ColorScheme.Dark
        self.app.styleHints().setColorScheme(scheme)
    @Slot()
    def system_color_scheme_changed(self):
        if self.model.current_color_scheme == 'Auto': self.app.setPalette(self.app.style().standardPalette())
    def show_about_dialog(self): QMessageBox.about(self, "About", self.model.get_license_text())
    
    # --- Core Logic Handlers ---
    @Slot()
    def send_message(self):
        prompt = self.chat_input.text().strip()
        if not prompt: return
        self.chat_input.clear(); self.thread_pool.start(self.model.create_worker(prompt))
    @Slot(list)
    def rebuild_tabs(self, tabs_data):
        self.disconnect_scroll_sync()
        current_id = getattr(self.main_tab_widget.currentWidget(), 'tab_id', None)
        self.main_tab_widget.blockSignals(True)
        while self.main_tab_widget.count() > 1: self.main_tab_widget.removeTab(1)
        self.main_tab_widget.blockSignals(False)
        new_index = 1
        for i, data in enumerate(tabs_data):
            tab = ContextTab(data['id'], data['title'], data['is_deletable'], self.model)
            tab.set_content(data['content'])
            idx = self.main_tab_widget.addTab(tab, data['title'])
            if data['id'] == current_id: new_index = idx
            if data['id'] == 'story_tab_01':
                self.story_scrollbars = [tab.editor.verticalScrollBar(), tab.renderer.verticalScrollBar(), self.story_preview.verticalScrollBar()]
                self.connect_scroll_sync()
        self.main_tab_widget.setCurrentIndex(new_index)
        self.model.update_preview_colors({}) # Re-apply styles
    @Slot()
    def add_new_tab(self):
        title, ok = QInputDialog.getText(self, "New Context Tab", "Enter a title:")
        if ok and title: self.model.add_new_tab(title)

    # --- UI Update Slots ---
    @Slot(str)
    def update_story_preview(self, html): self.story_preview.setHtml(html)
    @Slot(str)
    def update_chat_log(self, html): self.chat_log.setHtml(html); self.chat_log.verticalScrollBar().setValue(self.chat_log.verticalScrollBar().maximum())
    @Slot(str)
    def update_status(self, msg): self.status_label.setText(msg)
    @Slot(str)
    def show_error_message(self, msg): QMessageBox.critical(self, "Error", msg)
    @Slot(str)
    def apply_preview_style(self, css):
        for sb in self.story_scrollbars[1:]:
            parent = sb.parent()
            if isinstance(parent, (QTextBrowser, QTextEdit)):
                parent.document().setDefaultStyleSheet(css)

    # --- Scroll Synchronization Logic ---
    def connect_scroll_sync(self):
        for sb in self.story_scrollbars: sb.valueChanged.connect(self.sync_scrollbars)
    def disconnect_scroll_sync(self):
        for sb in self.story_scrollbars: sb.valueChanged.disconnect(self.sync_scrollbars)
        self.story_scrollbars = []
    @Slot(int)
    def sync_scrollbars(self, value):
        if self._is_scrolling:
            return
        self._is_scrolling = True
        sender = self.sender()
        # Only proceed if sender is a QScrollBar (has maximum() / setValue() methods)
        if isinstance(sender, QScrollBar):
            max_val = sender.maximum()
            ratio = value / max_val if max_val > 0 else 0
            for sb in self.story_scrollbars:
                if sb is not sender:
                    sb.setValue(int(ratio * sb.maximum()))
        self._is_scrolling = False

    def closeEvent(self, event): self.thread_pool.waitForDone(); event.accept()

if __name__ == '__main__':
    load_dotenv()
    if not os.getenv("GEMINI_API_KEY"): print("ERROR: GEMINI_API_KEY not found in .env file."); sys.exit(1)
    app = QApplication(sys.argv); app.setStyle("Fusion"); app.styleHints().setColorScheme(Qt.ColorScheme.Unknown)
    window = MainWindow(app); window.show(); sys.exit(app.exec())