import os
import io
import shutil
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox
import concurrent.futures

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


def selecionar_pastas_e_arquivos():
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    itens_selecionados = []

    while True:
        escolha = messagebox.askyesnocancel(
            "Seleção de Entrada - OCR",
            f"Itens na fila até agora: {len(itens_selecionados)}\n\n"
            "• Clique em SIM para selecionar uma PASTA (com subpastas/arquivos)\n"
            "• Clique em NÃO para selecionar ARQUIVOS AVULSOS (PDF/Imagens)\n"
            "• Clique em CANCELAR para encerrar a seleção e iniciar o OCR"
        )

        if escolha is True:  # Selecionar Pasta
            pasta = filedialog.askdirectory(title="Selecione uma pasta de Empenho")
            if pasta and pasta not in itens_selecionados:
                itens_selecionados.append(pasta)
        elif escolha is False:  # Selecionar Arquivos Avulsos
            arquivos = filedialog.askopenfilenames(
                title="Selecione os arquivos PDF ou Imagens",
                filetypes=[
                    ("Documentos e Imagens", "*.pdf *.png *.jpg *.jpeg *.bmp *.tiff *.webp"),
                    ("Todos os arquivos", "*.*"),
                ],
            )
            for arq in arquivos:
                if arq not in itens_selecionados:
                    itens_selecionados.append(arq)
        else:  # Cancelar -> sai do loop de seleção
            break

        if itens_selecionados:
            continuar = messagebox.askyesno(
                "Adicionar mais?",
                f"Total selecionado: {len(itens_selecionados)} item(ns).\n\n"
                "Deseja adicionar outra pasta ou mais arquivos?"
            )
            if not continuar:
                break

    root.destroy()
    return itens_selecionados


def coletar_arquivos(itens_selecionados):
    arquivos = []
    pastas_base = []

    for item in itens_selecionados:
        if os.path.isdir(item):
            pastas_base.append(item)
            for raiz, _, nomes in os.walk(item):
                for nome in nomes:
                    if nome.lower().endswith(".pdf") or nome.lower().endswith(EXTENSOES_IMAGEM):
                        caminho_completo = os.path.join(raiz, nome)
                        # Mantém o nome da pasta selecionada + subcaminho relativo
                        nome_pasta_pai = os.path.basename(os.path.normpath(item))
                        relativo = os.path.join(nome_pasta_pai, os.path.relpath(caminho_completo, item))
                        arquivos.append((relativo, caminho_completo))
        elif os.path.isfile(item):
            if item.lower().endswith(".pdf") or item.lower().endswith(EXTENSOES_IMAGEM):
                arquivos.append((os.path.basename(item), item))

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
                    pix = pagina.get_pixmap(dpi=250)
                    img = Image.open(io.BytesIO(pix.tobytes("png")))
                    texto = pytesseract.image_to_string(img, lang="por").strip()
                    img.close()
                    pix = None
                bloco_partes.append(f"--- Página {i} ---\n{texto}\n\n")
            doc.close()
        except Exception as e:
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
            bloco_partes.append(f"\n[ERRO ao processar imagem {nome_exibicao}: {e}]\n\n")

    return idx, "".join(bloco_partes)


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
    max_workers = min(4, os.cpu_count() or 2)

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(processar_arquivo_item, t): t[0] for t in tarefas}
        for future in concurrent.futures.as_completed(futures):
            idx, bloco_texto = future.result()
            resultados[idx - 1] = bloco_texto

    blocos = [cabecalho] + resultados

    nome_saida = f"relatorio_ocr_consolidado - {nome_relatorio}.txt"
    caminho_saida = os.path.join(pasta_destino, nome_saida)

    with open(caminho_saida, "w", encoding="utf-8") as f:
        f.write("".join(blocos))

    print(f"\n[OK] Arquivo gerado: {caminho_saida}")


def main():
    itens = selecionar_pastas_e_arquivos()
    if not itens:
        print("Operação cancelada. Nenhum item selecionado.")
        return

    pastas = [i for i in itens if os.path.isdir(i)]
    arquivos_avulsos = [i for i in itens if os.path.isfile(i)]

    # Se selecionou mais de uma pasta, pergunta se gera um TXT por pasta ou tudo junto
    gerar_separado = False
    if len(pastas) > 1 and not arquivos_avulsos:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        gerar_separado = messagebox.askyesno(
            "Modo de Saída",
            f"Você selecionou {len(pastas)} pastas.\n\n"
            "• Clique em SIM para gerar um TXT separado dentro de CADA pasta\n"
            "• Clique em NÃO para juntar todas as pastas em um ÚNICO TXT"
        )
        root.destroy()

    if gerar_separado:
        for pasta in pastas:
            nome_pasta = os.path.basename(os.path.normpath(pasta))
            print(f"\n>>> Iniciando pasta: {nome_pasta}")
            arqs, _ = coletar_arquivos([pasta])
            processar_lote(arqs, pasta, nome_pasta)
    else:
        arquivos, pastas_base = coletar_arquivos(itens)
        if not arquivos:
            print("Nenhum arquivo PDF ou imagem válido encontrado.")
            return

        # Define onde salvar o TXT consolidado único
        if len(pastas_base) == 1 and not arquivos_avulsos:
            pasta_destino = pastas_base[0]
            nome_relatorio = os.path.basename(os.path.normpath(pasta_destino))
        else:
            primeiro_item = itens[0]
            pasta_destino = primeiro_item if os.path.isdir(primeiro_item) else os.path.dirname(primeiro_item)
            nome_relatorio = f"lote_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        processar_lote(arquivos, pasta_destino, nome_relatorio)

    print("\n" + "=" * 80)
    print("PROCESSAMENTO CONCLUÍDO!")
    print("=" * 80)


if __name__ == "__main__":
    main()