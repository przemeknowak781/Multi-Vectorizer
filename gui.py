import customtkinter as ctk
from tkinter import filedialog, messagebox
import threading
import os
from pathlib import Path
from icongenerator.orchestrator import Orchestrator

# Configuration
ctk.set_appearance_mode("Dark")  # Modes: "System" (standard), "Dark", "Light"
ctk.set_default_color_theme("blue")  # Themes: "blue" (standard), "green", "dark-blue"

class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Icon Generator - Ultra High Fidelity")
        self.geometry("700x500")
        
        # Grid layout
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=0)
        
        # --- Variables ---
        self.input_path = ctk.StringVar()
        self.output_path = ctk.StringVar()
        self.fidelity_var = ctk.StringVar(value="High")
        self.mode_var = ctk.StringVar(value="Icon")
        self.status_var = ctk.StringVar(value="Ready")
        
        # --- UI Build ---
        self._build_ui()
        
    def _build_ui(self):
        # Header
        self.header_frame = ctk.CTkFrame(self)
        self.header_frame.grid(row=0, column=0, columnspan=3, padx=20, pady=(20, 10), sticky="ew")
        
        self.label_header = ctk.CTkLabel(
            self.header_frame, 
            text="Icon Vectorizer AI", 
            font=ctk.CTkFont(size=24, weight="bold")
        )
        self.label_header.pack(pady=10)

        # Input Section
        self.label_input = ctk.CTkLabel(self, text="Input Image:", anchor="w")
        self.label_input.grid(row=1, column=0, padx=20, pady=(10, 0), sticky="w")
        
        self.entry_input = ctk.CTkEntry(self, textvariable=self.input_path, placeholder_text="Select input image...")
        self.entry_input.grid(row=2, column=0, columnspan=2, padx=20, pady=(5, 10), sticky="ew")
        
        self.btn_input = ctk.CTkButton(self, text="Browse", width=100, command=self.select_input)
        self.btn_input.grid(row=2, column=2, padx=20, pady=(5, 10))

        # Output Section
        self.label_output = ctk.CTkLabel(self, text="Output SVG:", anchor="w")
        self.label_output.grid(row=3, column=0, padx=20, pady=(10, 0), sticky="w")
        
        self.entry_output = ctk.CTkEntry(self, textvariable=self.output_path, placeholder_text="Select output location...")
        self.entry_output.grid(row=4, column=0, columnspan=2, padx=20, pady=(5, 10), sticky="ew")
        
        self.btn_output = ctk.CTkButton(self, text="Browse", width=100, command=self.select_output)
        self.btn_output.grid(row=4, column=2, padx=20, pady=(5, 10))
        
        # Settings Section (Frame)
        self.settings_frame = ctk.CTkFrame(self)
        self.settings_frame.grid(row=5, column=0, columnspan=3, padx=20, pady=20, sticky="ew")
        
        # Fidelity
        self.label_fidelity = ctk.CTkLabel(self.settings_frame, text="Fidelity:")
        self.label_fidelity.grid(row=0, column=0, padx=20, pady=20)
        
        self.option_fidelity = ctk.CTkOptionMenu(
            self.settings_frame, 
            values=["Low", "High", "Ultra"],
            variable=self.fidelity_var
        )
        self.option_fidelity.grid(row=0, column=1, padx=20, pady=20)
        
        # Mode
        self.label_mode = ctk.CTkLabel(self.settings_frame, text="Mode:")
        self.label_mode.grid(row=0, column=2, padx=20, pady=20)
        
        self.option_mode = ctk.CTkOptionMenu(
            self.settings_frame, 
            values=["Icon", "Logo", "Illustration"],
            variable=self.mode_var
        )
        self.option_mode.grid(row=0, column=3, padx=20, pady=20)
        
        # Action Section
        self.btn_process = ctk.CTkButton(
            self, 
            text="Generate SVG", 
            font=ctk.CTkFont(size=16, weight="bold"),
            height=50,
            fg_color="#2CC985",
            hover_color="#229966",
            command=self.start_processing_thread
        )
        self.btn_process.grid(row=6, column=0, columnspan=3, padx=20, pady=10, sticky="ew")
        
        # Status
        self.label_status = ctk.CTkLabel(self, textvariable=self.status_var, text_color="gray")
        self.label_status.grid(row=7, column=0, columnspan=3, padx=20, pady=10)

    def select_input(self):
        file_path = filedialog.askopenfilename(
            title="Select Input Image",
            filetypes=[("Images", "*.png;*.jpg;*.jpeg;*.bmp;*.webp")]
        )
        if file_path:
            self.input_path.set(file_path)
            # Auto-suggest output name
            p = Path(file_path)
            output_name = p.with_suffix(".svg")
            self.output_path.set(str(output_name))

    def select_output(self):
        file_path = filedialog.asksaveasfilename(
            title="Save SVG As",
            defaultextension=".svg",
            filetypes=[("SVG", "*.svg")]
        )
        if file_path:
            self.output_path.set(file_path)

    def start_processing_thread(self):
        input_p = self.input_path.get()
        output_p = self.output_path.get()
        
        if not input_p or not os.path.exists(input_p):
            messagebox.showerror("Error", "Please select a valid input file.")
            return
            
        if not output_p:
            messagebox.showerror("Error", "Please select an output location.")
            return

        self.btn_process.configure(state="disabled", text="Processing...")
        self.status_var.set("Initializing engines...")
        
        # Run in thread to not freeze GUI
        threading.Thread(target=self.run_process, args=(input_p, output_p), daemon=True).start()

    def run_process(self, input_p, output_p):
        try:
            self.status_var.set("Loading and Analyzing...")
            orch = Orchestrator()
            
            # Hooking into print could be nice, but for now we just run it
            # To show real progress we'd need callbacks in Orchestrator, 
            # but we'll simulate steps or just wait.
            
            self.status_var.set("Processing... (This may take a moment)")
            
            orch.process(
                input_p, 
                output_p, 
                fidelity=self.fidelity_var.get(),
                mode=self.mode_var.get()
            )
            
            self.after(0, self.on_success, output_p)
            
        except Exception as e:
            self.after(0, self.on_error, str(e))

    def on_success(self, output_p):
        self.status_var.set(f"Completed! Saved to {Path(output_p).name}")
        self.btn_process.configure(state="normal", text="Generate SVG")
        messagebox.showinfo("Success", f"SVG generated successfully!\n\nSaved at:\n{output_p}")

    def on_error(self, error_msg):
        self.status_var.set("Error occurred.")
        self.btn_process.configure(state="normal", text="Generate SVG")
        messagebox.showerror("Processing Failed", f"An error occurred:\n{error_msg}")

if __name__ == "__main__":
    app = App()
    app.mainloop()
