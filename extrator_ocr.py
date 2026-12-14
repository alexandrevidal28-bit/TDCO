import os
import io
import shutil
from datetime import datetime
import tkinter as tk
from tkinter import filedialog

import fitz  # PyMuPDF
import pytesseract
from PIL import Image

caminhos_possiveis = [
    r"C:\Users\p139830\AppData\Local\Tesseract-OCR\tesseract.exe",
    shutil.which("tesseract"),
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
]
for caminho in caminhos_possiveis:
    if caminho and os.path.exists(caminho):
        pytesseract.pytesseract.tesseract_cmd = caminho
        break

EXTENSOES_IMAGEM = (".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp")


def selecionar_pasta():
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    return filedialog.askdirectory(title="Selecione a pasta com os documentos do Empenho")


def extrair_e_salvar_txt(pasta_raiz):
    arquivos = []
    for raiz, _, nomes in os.walk(pasta_raiz):
        for nome in nomes:
            if nome.lower().endswith(".pdf") or nome.lower().endswith(EXTENSOES_IMAGEM):
                caminho_completo = os.path.join(raiz, nome)
                relativo = os.path.relpath(caminho_completo, pasta_raiz)
                arquivos.append((relativo, caminho_completo))
    arquivos.sort(key=lambda x: x[0].lower())

    if not arquivos:
        print("Nenhum arquivo PDF ou imagem encontrado na pasta selecionada.")
        return

    agora = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    nome_pasta = os.path.basename(os.path.normpath(pasta_raiz))

    cabecalho = "\n".join([
        "=" * 80,
        "RELATÓRIO DE OCR - CONSOLIDAÇÃO DE DOCUMENTOS",
        "=" * 80,
        f"Pasta de Entrada: {pasta_raiz}",
        f"Total de Arquivos: {len(arquivos)}",
        f"Data/Hora: {agora}",
        "Idioma: Português (por)",
        "=" * 80,
        "\n",
    ])
    blocos = [cabecalho]

    for idx, (nome_exibicao, caminho) in enumerate(arquivos, start=1):
        print(f"[{idx}/{len(arquivos)}] Processando: {nome_exibicao}...")
        data_arq = datetime.fromtimestamp(os.path.getmtime(caminho)).strftime("%d/%m/%Y %H:%M:%S")

        if caminho.lower().endswith(".pdf"):
            doc = fitz.open(caminho)
            total_pags = len(doc)
            blocos.append(
                f"\n{'=' * 80}\n"
                f"ARQUIVO: {nome_exibicao}\n"
                f"Data do Arquivo: {data_arq}\n"
                f"Total de Páginas: {total_pags}\n"
                f"{'=' * 80}\n\n"
            )
            for i, pagina in enumerate(doc, start=1):
                texto = pagina.get_text("text").strip()
                if len(texto) < 30:
                    pix = pagina.get_pixmap(dpi=250)
                    img = Image.open(io.BytesIO(pix.tobytes("png")))
                    texto = pytesseract.image_to_string(img, lang="por").strip()
                    img.close()
                    pix = None
                blocos.append(f"--- Página {i} ---\n{texto}\n\n")
            doc.close()
        else:
            blocos.append(
                f"\n{'=' * 80}\n"
                f"ARQUIVO: {nome_exibicao}\n"
                f"Data do Arquivo: {data_arq}\n"
                f"Total de Páginas: 1\n"
                f"{'=' * 80}\n\n"
            )
            with Image.open(caminho) as img:
                texto = pytesseract.image_to_string(img, lang="por").strip()
            blocos.append(f"--- Página 1 ---\n{texto}\n\n")

    nome_saida = f"relatorio_ocr_consolidado - {nome_pasta}.txt"
    caminho_saida = os.path.join(pasta_raiz, nome_saida)

    with open(caminho_saida, "w", encoding="utf-8") as f:
        f.write("".join(blocos))

    print("\n" + "=" * 80)
    print(f"ARQUIVO TXT GERADO COM SUCESSO EM:\n{caminho_saida}")
    print("=" * 80)


def main():
    pasta = selecionar_pasta()
    if not pasta:
        print("Operação cancelada.")
        return
    extrair_e_salvar_txt(pasta)


if __name__ == "__main__":
    main()