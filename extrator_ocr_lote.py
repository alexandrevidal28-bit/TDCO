import os
import io
import shutil
import zipfile
import tarfile
import tempfile
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox
import concurrent.futures
import threading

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


class AppOCR:
    def __init__(self, root):
        self.root = root
        self.root.title("Extrator OCR em Lote")
        self.root.geometry("550x240")
        self.root.resizable(False, False)

        self.pasta_selecionada = tk.StringVar()

        tk.Label(root, text="Extrator OCR de Documentos e Imagens", font=("Arial", 12, "bold")).pack(pady=15)

        frame_pasta = tk.Frame(root)
        frame_pasta.pack(fill=tk.X, padx=20, pady=5)

        tk.Label(frame_pasta, text="Pasta Selecionada:", anchor="w").pack(side=tk.TOP, anchor="w", pady=2)
        
        self.entry_pasta = tk.Entry(frame_pasta, textvariable=self.pasta_selecionada, width=52, state="readonly")
        self.entry_pasta.pack(side=tk.LEFT, padx=(0, 10), ipady=3)

        tk.Button(frame_pasta, text="Procurar...", command=self.escolher_pasta, width=12).pack(side=tk.LEFT)

        self.btn_executar = tk.Button(root, text="Executar OCR", command=self.iniciar_processamento, bg="#4CAF50", fg="white", font=("Arial", 10, "bold"), width=20, height=2)
        self.btn_executar.pack(pady=20)

        self.lbl_status = tk.Label(root, text="Pronto", fg="gray")
        self.lbl_status.pack(pady=2)

    def escolher_pasta(self):
        pasta = filedialog.askdirectory(title="Selecione a pasta com os documentos")
        if pasta:
            self.pasta_selecionada.set(pasta)

    def iniciar_processamento(self):
        pasta = self.pasta_selecionada.get()
        if not pasta:
            messagebox.showwarning("Aviso", "Por favor, selecione uma pasta primeiro.")
            return

        self.btn_executar.config(state=tk.DISABLED)
        self.lbl_status.config(text="Processando OCR... Aguarde.", fg="blue")

        threading.Thread(target=self.processar_thread, args=(pasta,), daemon=True).start()

    def processar_thread(self, pasta):
        try:
            nome_pasta = os.path.basename(os.path.normpath(pasta))
            arqs, _ = coletar_arquivos([pasta])
            if not arqs:
                self.root.after(0, lambda: messagebox.showinfo("Aviso", "Nenhum arquivo PDF, imagem ou compactado válido encontrado na pasta."))
                self.root.after(0, lambda: self.reset_ui())
                return

            processar_lote(arqs, pasta, nome_pasta)
            self.root.after(0, lambda: messagebox.showinfo("Sucesso", f"Processamento concluído!\nRelatório gerado na pasta selecionada."))
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Erro", f"Ocorreu um erro durante o processamento:\n{e}"))
        finally:
            limpar_temps()
            self.root.after(0, lambda: self.reset_ui())

    def reset_ui(self):
        self.btn_executar.config(state=tk.NORMAL)
        self.lbl_status.config(text="Pronto", fg="gray")


def coletar_arquivos(itens_selecionados):
    global temp_dirs_ativas
    temp_dirs_ativas = []
    arquivos = []
    pastas_base = []

    for item in itens_selecionados:
        if os.path.isdir(item):
            pastas_base.append(item)
            arqs_pasta = coletar_arquivos_de_pasta(item)
            arquivos.extend(arqs_pasta)
        elif os.path.isfile(item):
            ext = item.lower()
            if ext.endswith(".pdf") or ext.endswith(EXTENSOES_IMAGEM):
                arquivos.append((os.path.basename(item), item))
            elif ext.endswith(EXTENSOES_COMPACTADAS):
                temp_dir = tempfile.TemporaryDirectory()
                temp_dirs_ativas.append(temp_dir)
                try:
                    if ext.endswith(".zip"):
                        with zipfile.ZipFile(item, 'r') as zf:
                            zf.extractall(temp_dir.name)
                    elif ext.endswith((".tar", ".gz", ".tgz")):
                        with tarfile.open(item, 'r:*') as tf:
                            tf.extractall(temp_dir.name)
                    
                    nome_arq_base = os.path.basename(item)
                    for r_t, _, n_ts in os.walk(temp_dir.name):
                        for n_t in n_ts:
                            if n_t.lower().endswith(".pdf") or n_t.lower().endswith(EXTENSOES_IMAGEM):
                                c_t = os.path.join(r_t, n_t)
                                rel_t = os.path.relpath(c_t, temp_dir.name)
                                nome_exib = f"{nome_arq_base} -> {rel_t}"
                                arquivos.append((nome_exib, c_t))
                except Exception as e:
                    print(f"Erro ao processar arquivo compactado {item}: {e}")

    # Remove duplicados mantendo a ordem e ordena pelo nome de exibição
    vistos = set()
    arquivos_unicos = []
    for rel, comp in arquivos:
        if comp not in vistos:
            vistos.add(comp)
            arquivos_unicos.append((rel, comp))

    arquivos_unicos.sort(key=lambda x: x[0].lower())
    return arquivos_unicos, pastas_base


def processar_arquivo_item(args):
    idx, total, nome_exibicao, caminho = args
    print(f"[{idx}/{total}] Processando: {nome_exibicao}...")
    try:
        data_arq = datetime.fromtimestamp(os.path.getmtime(caminho)).strftime("%d/%m/%Y %H:%M:%S")
    except Exception:
        data_arq = "Desconhecida"

    bloco_partes = []
    falha = None
    if caminho.lower().endswith(".pdf"):
        try:
            doc = fitz.open(caminho)
            total_pags = len(doc)
            bloco_partes.append(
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
                bloco_partes.append(f"--- Página {i} ---\n{texto}\n\n")
            doc.close()
        except Exception as e:
            erro_msg = f"Erro ao abrir/processar PDF: {e}"
            falha = (nome_exibicao, erro_msg)
            bloco_partes.append(f"\n[ERRO ao processar PDF {nome_exibicao}: {e}]\n\n")
    else:
        bloco_partes.append(
            f"\n{'=' * 80}\n"
            f"ARQUIVO: {nome_exibicao}\n"
            f"Data do Arquivo: {data_arq}\n"
            f"Total de Páginas: 1\n"
            f"{'=' * 80}\n\n"
        )
        try:
            with Image.open(caminho) as img:
                texto = pytesseract.image_to_string(img, lang="por").strip()
            bloco_partes.append(f"--- Página 1 ---\n{texto}\n\n")
        except Exception as e:
            erro_msg = f"Erro ao processar imagem: {e}"
            falha = (nome_exibicao, erro_msg)
            bloco_partes.append(f"\n[ERRO ao processar imagem {nome_exibicao}: {e}]\n\n")

    return idx, "".join(bloco_partes), falha


def processar_lote(arquivos, pasta_destino, nome_relatorio):
    if not arquivos:
        print(f"Nenhum arquivo PDF ou imagem encontrado para: {nome_relatorio}")
        return

    agora = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

    cabecalho = "\n".join([
        "=" * 80,
        "RELATÓRIO DE OCR - CONSOLIDAÇÃO DE DOCUMENTOS",
        "=" * 80,
        f"Identificação do Lote: {nome_relatorio}",
        f"Total de Arquivos: {len(arquivos)}",
        f"Data/Hora: {agora}",
        "Idioma: Português (por)",
        "=" * 80,
        "\n",
    ])

    total_arqs = len(arquivos)
    tarefas = [(idx, total_arqs, nome_exibicao, caminho) for idx, (nome_exibicao, caminho) in enumerate(arquivos, start=1)]

    resultados = [None] * total_arqs
    arquivos_com_falha = []
    max_workers = min(4, os.cpu_count() or 2)

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(processar_arquivo_item, t): t[0] for t in tarefas}
        for future in concurrent.futures.as_completed(futures):
            idx, bloco_texto, falha = future.result()
            resultados[idx - 1] = bloco_texto
            if falha:
                arquivos_com_falha.append(falha)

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

    blocos = [cabecalho] + resultados + ["\n".join(secao_falhas)]

    nome_saida = f"relatorio_ocr_consolidado - {nome_relatorio}.txt"
    caminho_saida = os.path.join(pasta_destino, nome_saida)

    with open(caminho_saida, "w", encoding="utf-8") as f:
        f.write("".join(blocos))

    print(f"\n[OK] Arquivo gerado: {caminho_saida}")


def main():
    root = tk.Tk()
    app = AppOCR(root)
    root.mainloop()


if __name__ == "__main__":
    main()