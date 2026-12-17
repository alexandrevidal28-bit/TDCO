import os
import io
import shutil
import zipfile
import tarfile
import tempfile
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
EXTENSOES_COMPACTADAS = (".zip", ".tar", ".gz", ".tgz")

temp_dirs_ativas = []


def limpar_temps():
    global temp_dirs_ativas
    for td in temp_dirs_ativas:
        try:
            td.cleanup()
        except Exception:
            pass
    temp_dirs_ativas = []


def coletar_arquivos_de_pasta(pasta_raiz):
    arquivos = []
    
    def varrer(diretorio):
        try:
            itens = os.listdir(diretorio)
        except Exception:
            return
            
        for nome in sorted(itens, key=lambda s: s.lower()):
            caminho_completo = os.path.join(diretorio, nome)
            
            if os.path.isdir(caminho_completo):
                varrer(caminho_completo)
            elif os.path.isfile(caminho_completo):
                ext = nome.lower()
                if ext.endswith(".pdf") or ext.endswith(EXTENSOES_IMAGEM):
                    relativo = os.path.relpath(caminho_completo, pasta_raiz)
                    arquivos.append((relativo, caminho_completo))
                elif ext.endswith(EXTENSOES_COMPACTADAS):
                    temp_dir = tempfile.TemporaryDirectory()
                    temp_dirs_ativas.append(temp_dir)
                    try:
                        if ext.endswith(".zip"):
                            with zipfile.ZipFile(caminho_completo, 'r') as zf:
                                zf.extractall(temp_dir.name)
                        elif ext.endswith((".tar", ".gz", ".tgz")):
                            with tarfile.open(caminho_completo, 'r:*') as tf:
                                tf.extractall(temp_dir.name)
                        
                        nome_arq_base = os.path.relpath(caminho_completo, pasta_raiz)
                        for r_t, _, n_ts in os.walk(temp_dir.name):
                            for n_t in n_ts:
                                if n_t.lower().endswith(".pdf") or n_t.lower().endswith(EXTENSOES_IMAGEM):
                                    c_t = os.path.join(r_t, n_t)
                                    rel_t = os.path.relpath(c_t, temp_dir.name)
                                    nome_exib = f"{nome_arq_base} -> {rel_t}"
                                    arquivos.append((nome_exib, c_t))
                    except Exception as e:
                        print(f"Erro ao processar arquivo compactado {caminho_completo}: {e}")

    varrer(pasta_raiz)
    return arquivos


def selecionar_pasta():
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    return filedialog.askdirectory(title="Selecione a pasta com os documentos do Empenho")


def extrair_e_salvar_txt(pasta_raiz):
    global temp_dirs_ativas
    temp_dirs_ativas = []
    try:
        arquivos = coletar_arquivos_de_pasta(pasta_raiz)
        arquivos.sort(key=lambda x: x[0].lower())

        if not arquivos:
            print("Nenhum arquivo PDF, imagem ou arquivo compactado válido encontrado na pasta selecionada.")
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
        arquivos_com_falha = []

        for idx, (nome_exibicao, caminho) in enumerate(arquivos, start=1):
            print(f"[{idx}/{len(arquivos)}] Processando: {nome_exibicao}...")
            try:
                data_arq = datetime.fromtimestamp(os.path.getmtime(caminho)).strftime("%d/%m/%Y %H:%M:%S")
            except Exception:
                data_arq = "Desconhecida"

            if caminho.lower().endswith(".pdf"):
                try:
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
                            try:
                                pix = pagina.get_pixmap(dpi=250)
                                img = Image.open(io.BytesIO(pix.tobytes("png")))
                                texto = pytesseract.image_to_string(img, lang="por").strip()
                                img.close()
                                pix = None
                            except Exception as e_ocr:
                                texto = f"[ERRO NO OCR DA PÁGINA {i}: {e_ocr}]"
                        blocos.append(f"--- Página {i} ---\n{texto}\n\n")
                    doc.close()
                except Exception as e:
                    erro_msg = f"Erro ao abrir/processar PDF: {e}"
                    arquivos_com_falha.append((nome_exibicao, erro_msg))
                    blocos.append(f"\n[ERRO ao processar PDF {nome_exibicao}: {e}]\n\n")
            else:
                blocos.append(
                    f"\n{'=' * 80}\n"
                    f"ARQUIVO: {nome_exibicao}\n"
                    f"Data do Arquivo: {data_arq}\n"
                    f"Total de Páginas: 1\n"
                    f"{'=' * 80}\n\n"
                )
                try:
                    with Image.open(caminho) as img:
                        texto = pytesseract.image_to_string(img, lang="por").strip()
                    blocos.append(f"--- Página 1 ---\n{texto}\n\n")
                except Exception as e:
                    erro_msg = f"Erro ao processar imagem: {e}"
                    arquivos_com_falha.append((nome_exibicao, erro_msg))
                    blocos.append(f"\n[ERRO ao processar imagem {nome_exibicao}: {e}]\n\n")

        secao_falhas = [
            "\n" + "=" * 80,
            "ARQUIVOS COM FALHA OU NÃO LIDOS PELO OCR (PARA ANÁLISE MANUAL)",
            "=" * 80
        ]
        if arquivos_com_falha:
            for nome_arq, err in arquivos_com_falha:
                secao_falhas.append(f"- {nome_arq} -> Motivo: {err}")
        else:
            secao_falhas.append("Nenhum arquivo apresentou falha durante o processamento.")
        secao_falhas.append("=" * 80 + "\n\n")
        blocos.append("\n".join(secao_falhas))

        nome_saida = f"relatorio_ocr_consolidado - {nome_pasta}.txt"
        caminho_saida = os.path.join(pasta_raiz, nome_saida)

        with open(caminho_saida, "w", encoding="utf-8") as f:
            f.write("".join(blocos))

        print("\n" + "=" * 80)
        print(f"ARQUIVO TXT GERADO COM SUCESSO EM:\n{caminho_saida}")
        print("=" * 80)
    finally:
        limpar_temps()


def main():
    pasta = selecionar_pasta()
    if not pasta:
        print("Operação cancelada.")
        return
    extrair_e_salvar_txt(pasta)


if __name__ == "__main__":
    main()