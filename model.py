# model.py
import os
import uuid
import json
import markdown
import google.generativeai as genai
from PySide6.QtCore import QObject, Signal, Slot, QRunnable
from PySide6.QtWidgets import QFileDialog

from initialstory import CONST_INITIAL_STORY
from systemprompt import CONST_SYSTEM_PROMPT

class WorkerSignals(QObject):
    writing = Signal(str)
    finished = Signal()
    error = Signal(str)

class AIWorker(QRunnable):
    def __init__(self, model_ref, prompt):
        super().__init__()
        self.model = model_ref
        self.prompt = prompt
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        try:
            full_context = self.model.get_full_context()
            full_user_prompt = f"{full_context}\n\n---\n\nMy request is: {self.prompt}"
            
            chat = self.model.ai.start_chat()
            response_stream = chat.send_message(full_user_prompt, stream=True)
            
            new_story_content = ""
            for chunk in response_stream:
                if chunk.text:
                    new_story_content += chunk.text
            
            if new_story_content:
                self.signals.writing.emit(new_story_content)

        except Exception as e:
            self.signals.error.emit(str(e))
        finally:
            self.signals.finished.emit()

class ApplicationModel(QObject):
    tabs_changed = Signal(list)
    story_preview_updated = Signal(str)
    chat_updated = Signal(str)
    status_updated = Signal(str)
    error_occurred = Signal(str)
    preview_style_updated = Signal(str)

    def __init__(self):
        super().__init__()
        self.tabs_data = []
        self.chat_history = []
        self.preview_colors = {
            'quote': '#FFA500',   # orange
            'italic': '#F0F0F0',  # near-white
            'default': '#D3D3D3'  # lightgrey
        }
        
        genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
        self.ai = genai.GenerativeModel('gemini-1.5-flash', system_instruction=CONST_SYSTEM_PROMPT)

        self.current_style = 'Fusion'
        self.current_color_scheme = 'Auto'
        
    def load_initial_story(self):
        self.new_project()

    def get_tab_by_id(self, tab_id):
        return next((tab for tab in self.tabs_data if tab['id'] == tab_id), None)
    
    def get_tab_title(self, tab_id):
        tab = self.get_tab_by_id(tab_id)
        return tab['title'] if tab else "Unknown"

    def add_new_tab(self, title):
        new_tab = {"id": f"user_tab_{uuid.uuid4()}", "title": title, "content": f"# {title}\n\n", "is_deletable": True}
        self.tabs_data.append(new_tab)
        self.tabs_changed.emit(self.tabs_data)

    def delete_tab(self, tab_id):
        self.tabs_data = [tab for tab in self.tabs_data if tab['id'] != tab_id]
        self.tabs_changed.emit(self.tabs_data)

    def update_tab_content(self, tab_id, content):
        tab = self.get_tab_by_id(tab_id)
        if tab:
            tab['content'] = content
            if tab_id == "story_tab_01":
                self.story_preview_updated.emit(self.markdown_to_html(content))

    def get_full_context(self):
        return "\n\n".join([f"--- {tab['title']} ---\n{tab['content']}" for tab in self.tabs_data])

    def markdown_to_html(self, md_text):
        return markdown.markdown(md_text, extensions=['fenced_code', 'tables'])

    def create_worker(self, prompt):
        self.chat_history.append(("user", prompt))
        self.update_chat_view()
        self.status_updated.emit("Sending request to AI...")
        worker = AIWorker(self, prompt)
        worker.signals.writing.connect(self.handle_ai_writing)
        worker.signals.finished.connect(self.handle_ai_finished)
        worker.signals.error.connect(self.handle_ai_error)
        return worker

    @Slot(str)
    def handle_ai_writing(self, new_story_content):
        self.status_updated.emit("AI is writing...")
        story_tab = self.get_tab_by_id("story_tab_01")
        if story_tab:
            story_tab['content'] = new_story_content # Replace content with the full response
            self.tabs_changed.emit(self.tabs_data)
            self.story_preview_updated.emit(self.markdown_to_html(story_tab['content']))

    @Slot()
    def handle_ai_finished(self):
        self.status_updated.emit("Ready")
        self.chat_history.append(("assistant", "I have updated the story."))
        self.update_chat_view()

    @Slot(str)
    def handle_ai_error(self, error_message):
        self.status_updated.emit("Error")
        self.error_occurred.emit(f"An error occurred: {error_message}")
        self.chat_history.append(("error", f"Error: {error_message}"))
        self.update_chat_view()
    
    def update_chat_view(self):
        html = "".join([f'<p style="text-align: right; margin: 5px; padding: 8px; background-color: #e1f5fe; border-radius: 8px;"><b>You:</b> {msg}</p>' if role == "user"
                        else f'<p style="text-align: left; margin: 5px; padding: 8px; background-color: #f1f8e9; border-radius: 8px;"><b>AI:</b> {msg}</p>' if role == "assistant"
                        else f'<p style="text-align: left; margin: 5px; padding: 8px; background-color: #ffcdd2; border-radius: 8px; color: #c62828;"><b>System:</b> {msg}</p>'
                        for role, msg in self.chat_history])
        self.chat_updated.emit(html)

    @Slot(str)
    def export_tab_by_id(self, tab_id):
        tab_data = self.get_tab_by_id(tab_id)
        if not tab_data: return
        file_path, _ = QFileDialog.getSaveFileName(None, f"Export {tab_data['title']}", "", "Markdown Files (*.md);;All Files (*)")
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(tab_data['content'])
                self.status_updated.emit(f"Exported to {file_path}")
            except Exception as e:
                self.error_occurred.emit(f"Could not export file: {e}")
                
    def get_license_text(self):
        return """
        <p><b>Tandem Narrative Writer</b></p>
        <p>A TINS-based collaborative writing application.</p>
        <p><b>License: MIT</b></p>
        <p>Copyright (c) 2025</p>
        <p>Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software").</p>
        """

    # --- Project Management Methods ---
    def new_project(self):
        self.tabs_data = [{"id": "story_tab_01", "title": "Story", "content": CONST_INITIAL_STORY, "is_deletable": False}]
        self.chat_history = []
        self.tabs_changed.emit(self.tabs_data)
        self.update_chat_view()
        self.status_updated.emit("New project created.")

    def save_project(self, file_path):
        try:
            project_state = {
                "version": "1.1",
                "project_data": {
                    "tabs": self.tabs_data
                }
            }
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(project_state, f, indent=2)
            self.status_updated.emit(f"Project saved to {file_path}")
        except Exception as e:
            self.error_occurred.emit(f"Failed to save project: {e}")

    def load_project(self, file_path):
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                project_state = json.load(f)
            
            # Basic validation
            if "project_data" in project_state and "tabs" in project_state["project_data"]:
                self.tabs_data = project_state["project_data"]["tabs"]
                self.chat_history = [] # Reset chat on load
                self.tabs_changed.emit(self.tabs_data)
                self.update_chat_view()
                self.status_updated.emit(f"Project loaded from {file_path}")
            else:
                raise ValueError("Invalid project file format.")
        except Exception as e:
            self.error_occurred.emit(f"Failed to load project: {e}")
    
    # --- View Customization Methods ---
    def update_preview_colors(self, new_colors):
        self.preview_colors.update(new_colors)
        css = f"""
        body {{ color: {self.preview_colors['default']}; }}
        q, blockquote {{ color: {self.preview_colors['quote']}; }}
        em {{ color: {self.preview_colors['italic']}; }}
        """
        self.preview_style_updated.emit(css)