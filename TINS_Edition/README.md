# TINS Tandem Narrative Writer (PySide6 Edition)

## Description

This is a desktop-based, collaborative writing application that pairs a human writer with an AI partner powered by the Google Gemini API. The application is designed to facilitate writing in a unique, structured format called the "Tandem Narrative Style," which weaves together a protagonist's direct narrative with a commentator's analytical insights into a single, cohesive story.

The application provides a real-time, split-screen interface featuring an interactive chat and a direct markdown editor on one side, and a live-rendered preview of the formatted story on the other. It now includes a full menu bar for saving files and customizing the theme, as well as a flexible system for adding multiple, user-defined context blocks (e.g., Characters, World, Lore) that provide deeper context to the AI for more tailored story generation.

## Functionality

### Core Features

*   **AI Co-authoring:** The AI acts as a writing partner, taking user requests to edit, continue, or analyze the story based on the rules of the Tandem Narrative Style.
*   **Dynamic Context Management:** Users can create, title, and delete multiple text blocks (e.g., for Characters, Lore, Voice Style) to send to the AI along with the main story, providing rich, structured context.
*   **Split-Screen Interface:** A `QSplitter` provides a resizable, side-by-side view with interactive controls on the left and the rendered story output on the right.
*   **Live Markdown Preview:** The main story is rendered in real-time in a `QTextBrowser`, providing immediate visual feedback.
*   **Save to Markdown:** Users can save the current story content to a local Markdown (`.md`) file.
*   **Customizable UI Theme:** The application theme can be switched via the View menu, supporting different styles and color schemes.
*   **AI Thought Streaming:** The application displays the AI's "thinking" process in real-time before it generates the final story.
*   **Session Management:** Users can reset the entire session, clearing the chat history and all story/context content.

### User Interface

The main window should feature a `QMenuBar` at the top and a central `QSplitter` dividing the interface into a left sidebar and a right main content area.

```mermaid
graph TD
    subgraph Main Window
        A[QMenuBar] --> B[Central Widget: QSplitter]
    end

    A --> F_Menu[File Menu]
    A --> V_Menu[View Menu]
    A --> H_Menu[Help Menu]

    F_Menu --> SaveAs[Save As... Action]
    V_Menu --> Theme[Theme Sub-Menu]
    Theme --> Style["Style: Fusion (Checkable)"]
    Theme --> Color["Color Scheme: Auto (Checkable)"]
    H_Menu --> About[About Action]

    B --> C["Sidebar Panel (Left)"]
    B --> D["Main Content Panel (Right)"]

    C --> E[Tab Widget: QTabWidget]
    E --> F[Gemini Chat Tab]
    E --> G[Context & Story Tab]

    F --> ChatScroll[Chat History: QScrollArea]
    F --> Thinking[Thinking Indicator: QLabel]
    F --> InputArea[Input Area: QHBoxLayout]
    InputArea --> MsgInput[Message Input: QLineEdit]
    InputArea --> SendBtn[Send Button: QPushButton]

    G --> ContextScroll[Context Area: QScrollArea]
    ContextScroll --> StoryBlock["Story Block (Title: 'Story', Content: QTextEdit)"]
    ContextScroll --> UserBlock1["User Block 1 (Title: QLineEdit, Delete Btn, Content: QTextEdit)"]
    ContextScroll --> AddBlockBtn["[+ Add Context Block] Button"]

    D --> Preview[Preview Area: QTextBrowser]
    D --> Toolbar[Toolbar: QToolBar]
```

**UI Element Details:**
*   **`QMenuBar`:**
    *   **File Menu:** Contains a "Save As..." action.
    *   **View Menu:** Contains a "Theme" sub-menu with checkable actions for Style ('Fusion') and Color Scheme ('Auto').
    *   **Help Menu:** Contains an "About" action.
*   **Sidebar Panel (Left):**
    *   A `QTabWidget` with two tabs: "Gemini" and "Context & Story".
    *   **Gemini Tab:** Contains a `QScrollArea` for chat history, an input `QLineEdit`, and a "Send" `QPushButton`.
    *   **Context & Story Tab:**
        *   Contains a `QScrollArea` to hold a vertical layout of all context blocks.
        *   The first block is the main **Story** block, with a fixed title and no delete button.
        *   Below the Story block, user-added context blocks are displayed. Each block is a widget containing:
            1.  A `QLineEdit` for the user-defined title (e.g., "Characters").
            2.  A `QTextEdit` for the content.
            3.  A "Delete" `QPushButton`.
        *   At the bottom of the scroll area, an "**+ Add Context Block**" `QPushButton` is always visible.
*   **Main Content Panel (Right):**
    *   A `QTextBrowser` to display the HTML-rendered version of the **Story** block's content only.
    *   A `QToolBar` at the bottom for color customization, preview refresh, and session reset.

### Behavior Specifications

*   **Saving:** Clicking `File > Save As...` opens a `QFileDialog`, allowing the user to save the content of the main 'Story' text editor as a `.md` file.
*   **Theme Change:** Selecting an option in `View > Theme` immediately applies the style or color scheme to the application.
*   **About Dialog:** Clicking `Help > About` opens a `QMessageBox` displaying the full text of the MIT License.
*   **Context Block Management:**
    *   Clicking "**+ Add Context Block**" adds a new, untitled block widget to the bottom of the list in the "Context & Story" tab.
    *   Clicking the "Delete" button on a block shows a confirmation dialog before removing it.
*   **AI Interaction:** When the "Send" button is clicked, the application must compile the content from **all** context blocks (Story, Characters, Lore, etc.), each prefixed with its title, and send this entire body of text to the LLM along with the user's immediate prompt.

## Technical Implementation

### Architecture

The application must be structured into two primary files:

*   **`main.py` (View/Controller):**
    *   Responsible for creating and managing all PySide6 UI components, including the `QMenuBar`, `QFileDialog`, and dynamic context block widgets.
    *   Handles all user interactions and events via signals and slots.
    *   Instantiates the `model.py` logic controller.
    *   Calls methods in the model to perform business logic.
    *   Updates the UI based on signals emitted from the model.
*   **`model.py` (Model):**
    *   Contains all non-GUI application logic.
    *   Manages the Gemini AI chat session.
    *   **Manages application state, including a list of context blocks.**
    *   Handles the construction of the full LLM prompt by concatenating the titles and content of all context blocks.
    *   Communicates with the Gemini API in a `QThread` to prevent freezing the GUI.
    *   Uses `PySide6.QtCore.Signal` to emit data back to `main.py`.

### Data Structures

*   **Context State:** The application state for all editable text must be managed as a `list` of `dict` objects. Each dictionary represents one context block.
    ```python
    [
      {
        "title": "Story", # Fixed title for the primary block
        "content": "The corner of her mouth...",
        "is_deletable": False
      },
      {
        "title": "Characters", # User-defined title
        "content": "- **Protagonist:** Cautious, analytical...\n- **Antagonist:** Unpredictable, masterful...",
        "is_deletable": True
      },
      # ... more user-added blocks
    ]
    ```

### Dependencies

*   `PySide6>=6.9.1`
*   `google-generativeai`
*   `Markdown`
*   `Pygments`
*   `python-dotenv`

### Key Processes

**AI Interaction Flow:**
1.  The `send_message` slot in `main.py` is triggered.
2.  It retrieves the current state (the list of all context blocks) and the user's prompt.
3.  It calls a method in `model.py`, e.g., `generate_story_update(context_blocks, prompt)`.
4.  The method in `model.py` starts a `QThread` worker.
5.  The worker runs the AI logic:
    *   It constructs a single, coherent prompt by iterating through the `context_blocks` list. For each block, it formats the text like: `--- {block['title']} ---\n{block['content']}\n\n`.
    *   It sends this large context string, along with the user's specific request, to the Gemini API.
    *   It streams the response, emitting signals for "thoughts" and the final, updated "Story" block content.

### Style Guide

*   The application must default to the **'Fusion'** style.
*   The color scheme must default to **'Auto'** to respect system settings.

### Error Handling

*   API and file-saving errors must be caught and displayed to the user in a `QMessageBox`.
*   The application state must gracefully return to `IDLE` after an error.

<!-- TINS Specification v1.0 -->
<!-- ZS:PLATFORM:DESKTOP -->
<!-- ZS:LANGUAGE:PYTHON -->