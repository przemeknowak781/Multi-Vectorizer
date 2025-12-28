AI Implementation Guide: Semantic Icon Designer Module
Cel: Rozszerzenie aplikacji o zakładkę "AI Assist" – interfejs czatu pozwalający na generowanie i modyfikowanie ikon przy użyciu języka naturalnego oraz modelu multimodalnego StarVector.

Kontekst: Aplikacja obecnie posiada pipeline proceduralny (VTracer/Potrace). Nowy moduł ma działać jako "Kreatywny Asystent", który rozumie semantykę (np. "zrób ikonę kota w stylu flat") i generuje czysty kod SVG, zamiast tylko trasować piksele.

1. Wymagany Stack Technologiczny (Additions)
Agent musi dodać następujące biblioteki do requirements.txt:

transformers>=4.36.0 (Obsługa modelu StarVector)

accelerate (Obsługa GPU/CPU offload)

bitsandbytes (Dla kwantyzacji 8-bit/4-bit, aby model 8B zmieścił się w VRAM)

cairosvg (Do renderowania podglądu SVG w oknie czatu)

pillow (Przetwarzanie obrazów wejściowych)

2. Architektura Komponentu: StarVectorChat
Należy stworzyć nową klasę/moduł ai_engine.py, który będzie zarządzał modelem.

A. Ładowanie Modelu (Lazy Loading Pattern)
Model jest duży (StarVector-8B). Nie ładuj go przy starcie aplikacji. Załaduj go dopiero, gdy użytkownik otworzy zakładkę "AI Assist" lub wyśle pierwsze zapytanie.

Python
# Pseudo-kod dla Agenta
from transformers import AutoModelForCausalLM, AutoTokenizer

class StarVectorWrapper:
    def __init__(self):
        self.model = None
        self.tokenizer = None

    def load_model(self):
        if self.model is None:
            # Użyj wersji 1B dla szybkiego testowania lub 8B dla jakości
            model_id = "starvector/starvector-8b-im2svg" 
            self.tokenizer = AutoTokenizer.from_pretrained(model_id)
            self.model = AutoModelForCausalLM.from_pretrained(
                model_id, 
                device_map="auto", 
                load_in_4bit=True # Wymaga bitsandbytes, kluczowe dla konsumenckich GPU
            )
B. Logika Inferencji (Text-to-SVG & Image-to-SVG)
Komponent musi obsługiwać dwa tryby w jednym oknie czatu:

Text Prompt: Użytkownik pisze "Generate a circular home icon".

Action: Model generuje kod SVG od zera na podstawie tekstu.

Image Prompt: Użytkownik wysyła szkic/obrazek.

Action: Model generuje kod SVG, który semantycznie odpowiada obrazkowi (nie trasuje piksel po pikselu, ale "przerysowuje" go używając prymitywów <circle>, <rect>).

C. Prompt Engineering (System Prompt)
StarVector jest modelem kodowym. Agent musi opakować zapytanie użytkownika w odpowiedni format:

Python
def generate_svg(prompt, image=None):
    if image:
        # Tryb Image-to-SVG (Visual Prompting)
        inputs = processor(images=image, text=prompt, return_tensors="pt")
    else:
        # Tryb Text-to-SVG
        # StarVector działa najlepiej z prostymi instrukcjami
        formatted_prompt = f"<svg-start> {prompt} <svg-content>"
        inputs = tokenizer(formatted_prompt, return_tensors="pt")
    
    # Generowanie tokenów...
    # Dekodowanie wyjścia do stringa SVG...
3. Integracja z GUI (Gradio ChatInterface)
Należy dodać nową zakładkę w app.py wykorzystując gr.ChatInterface dla nowoczesnego UX.

Wytyczne dla UI:
Rendering: Chatbot nie może zwracać "ściany tekstu" XML.

Funkcja obsługująca czat musi wykryć kod SVG w odpowiedzi modelu.

Kod SVG należy zapisać do pliku tymczasowego .svg.

Należy wygenerować podgląd .png używając cairosvg.

Chatbot powinien zwrócić tuplę: (text_summary, file_path).

Multimodalność: Włącz multimodal=True w ChatInterface, aby pozwolić użytkownikowi wrzucać obrazki referencyjne.

Snippet Implementacyjny (Gradio):
Python
import gradio as gr

def chat_response(message, history):
    # message['text'] -> prompt
    # message['files'] -> lista obrazków (jeśli wgrano)
    
    svg_code = ai_engine.generate(message['text'], message['files'])
    
    # Zapisz SVG
    filename = f"generated_{timestamp}.svg"
    with open(filename, "w") as f:
        f.write(svg_code)
        
    return f"Oto Twoja ikona. Możesz ją pobrać poniżej lub edytować dalej.", filename

# W głównym bloku Blocks:
with gr.Tab("✨ AI Assist (StarVector)"):
    gr.ChatInterface(
        fn=chat_response,
        multimodal=True,
        title="Generuj ikony z opisu lub szkicu",
        description="Wpisz np. 'minimalist fox logo' lub wgraj szkic."
    )
4. Zadania "ToDo" dla Agenta
[ ] Dependency Check: Sprawdź czy nvcc (CUDA) jest dostępne. Jeśli nie, wyświetl ostrzeżenie, że StarVector będzie działał bardzo wolno na CPU i zasugeruj tryb proceduralny (VTracer).

Output Parsing: StarVector czasem "gada" kodem. Napisz funkcję regex, która wyciągnie czysty blok <svg>...</svg> z odpowiedzi modelu, odrzucając zbędny tekst.

Error Handling: Jeśli model wygeneruje niepoprawny XML, spróbuj go naprawić automatycznie (np. domknąć tagi) lub poinformuj użytkownika.

Integration: Dodaj przycisk "Send to Editor" w oknie czatu, który przeniesie wygenerowany SVG do głównego podglądu aplikacji (tam gdzie są suwaki VTracer/Potrace), aby użytkownik mógł np. użyć SVGO do optymalizacji.